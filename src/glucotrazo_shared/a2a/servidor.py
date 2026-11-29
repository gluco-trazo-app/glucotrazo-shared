"""Servidor A2A reutilizable para los agentes de GlucoTrazo.

Todo el contacto con ``a2a-sdk`` vive en este paquete. El servidor:

- publica la Agent Card en la ruta estándar del SDK sin exigir token;
- expone ``GET /health`` sin exigir token;
- exige ``Authorization: Bearer`` válido en todo lo demás;
- valida ``SolicitudA2A``, la entrada de la skill y su salida;
- ejecuta el grafo LangGraph y devuelve una ``RespuestaA2A`` en una DataPart.
"""

from __future__ import annotations

import os
import time
from collections.abc import Mapping
from typing import Any, Protocol

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.apps import A2AStarletteApplication
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
    DataPart,
    HTTPAuthSecurityScheme,
    Part,
    SecurityScheme,
)
from a2a.utils import (
    AGENT_CARD_WELL_KNOWN_PATH,
    PREV_AGENT_CARD_WELL_KNOWN_PATH,
    new_agent_parts_message,
)
from pydantic import BaseModel, TypeAdapter, ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse

from glucotrazo_shared.contracts.a2a import RespuestaA2A, SolicitudA2A
from glucotrazo_shared.contracts.modelos import CodigoError, ErrorInfo
from glucotrazo_shared.logs import configurar_logs, log
from glucotrazo_shared.seguridad import verificar_token

MODO_JSON = "application/json"
RUTAS_PUBLICAS = frozenset({"/health", AGENT_CARD_WELL_KNOWN_PATH, PREV_AGENT_CARD_WELL_KNOWN_PATH})


class GrafoLangGraph(Protocol):
    """Interfaz mínima del grafo compilado de LangGraph.

    Estado de entrada::

        {"skill": str, "entrada": BaseModel, "usuario_id": str, "trace_id": str}

    Estado de salida: ``{"salida": BaseModel | dict}`` o
    ``{"error": ErrorInfo | dict}``.
    """

    async def ainvoke(self, entrada: dict[str, Any], *args: Any, **kwargs: Any) -> Any: ...


class _ErrorContrato(Exception):
    def __init__(self, codigo: CodigoError, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


def _resumen_validacion(exc: ValidationError) -> str:
    partes: list[str] = []
    for error in exc.errors(include_input=False, include_url=False):
        ubicacion = ".".join(str(parte) for parte in error.get("loc", ()))
        prefijo = f"{ubicacion}: " if ubicacion else ""
        partes.append(f"{prefijo}{error.get('msg', 'valor inválido')}")
    return "; ".join(partes[:8]) or "datos inválidos"


def _validar_con(tipo: Any, data: Any) -> BaseModel:
    resultado = TypeAdapter(tipo).validate_python(data)
    if not isinstance(resultado, BaseModel):
        raise ValueError("se esperaba un modelo Pydantic")
    return resultado


class ExecutorA2A(AgentExecutor):
    """Implementación de ``AgentExecutor`` que delega en un grafo LangGraph."""

    def __init__(
        self,
        *,
        servicio: str,
        skills: Mapping[str, tuple[type, Any]],
        grafo: GrafoLangGraph,
    ) -> None:
        self._servicio = servicio
        self._skills = dict(skills)
        self._grafo = grafo

    def _leer_solicitud(self, context: RequestContext) -> SolicitudA2A:
        mensaje = context.message
        if mensaje is None:
            raise _ErrorContrato("ENTRADA_INVALIDA", "La solicitud no incluye mensaje.")
        data_parts = [
            parte.root
            for parte in mensaje.parts
            if isinstance(parte, Part) and isinstance(parte.root, DataPart)
        ]
        if len(data_parts) != 1:
            raise _ErrorContrato(
                "ENTRADA_INVALIDA",
                "Se esperaba exactamente una DataPart con la SolicitudA2A.",
            )
        try:
            return SolicitudA2A.model_validate(data_parts[0].data)
        except ValidationError as exc:
            raise _ErrorContrato(
                "ENTRADA_INVALIDA", f"SolicitudA2A inválida: {_resumen_validacion(exc)}"
            ) from exc

    async def _procesar(self, solicitud: SolicitudA2A) -> RespuestaA2A:
        if solicitud.skill not in self._skills:
            raise _ErrorContrato(
                "SKILL_DESCONOCIDA",
                f"La skill {solicitud.skill!r} no está publicada por el servicio "
                f"{self._servicio!r}.",
            )
        modelo_in, modelo_out = self._skills[solicitud.skill]
        try:
            entrada = _validar_con(modelo_in, solicitud.input)
        except (ValidationError, ValueError) as exc:
            detalle = _resumen_validacion(exc) if isinstance(exc, ValidationError) else str(exc)
            raise _ErrorContrato(
                "ENTRADA_INVALIDA",
                f"Entrada inválida para {solicitud.skill}: {detalle}",
            ) from exc

        estado = await self._grafo.ainvoke(
            {
                "skill": solicitud.skill,
                "entrada": entrada,
                "usuario_id": solicitud.usuario_id,
                "trace_id": solicitud.trace_id,
            }
        )
        if not isinstance(estado, Mapping):
            raise _ErrorContrato(
                "SALIDA_INVALIDA", "El grafo devolvió un estado que no es un diccionario."
            )

        error_grafo = estado.get("error")
        if error_grafo is not None:
            try:
                if isinstance(error_grafo, ErrorInfo):
                    error = error_grafo
                else:
                    error = ErrorInfo.model_validate(error_grafo)
            except ValidationError as exc:
                raise _ErrorContrato(
                    "INTERNO",
                    f"El grafo devolvió un error inválido: {_resumen_validacion(exc)}",
                ) from exc
            return RespuestaA2A.fallo(error.codigo, error.mensaje)

        salida = estado.get("salida")
        if salida is None:
            raise _ErrorContrato(
                "SALIDA_INVALIDA", "El grafo no devolvió ni 'salida' ni 'error'."
            )
        try:
            salida_valida = _validar_con(modelo_out, salida)
        except (ValidationError, ValueError) as exc:
            detalle = _resumen_validacion(exc) if isinstance(exc, ValidationError) else str(exc)
            raise _ErrorContrato(
                "SALIDA_INVALIDA",
                f"Salida inválida para {solicitud.skill}: {detalle}",
            ) from exc
        return RespuestaA2A.exito(salida_valida)

    async def _responder(
        self,
        context: RequestContext,
        event_queue: EventQueue,
        respuesta: RespuestaA2A,
    ) -> None:
        parte = Part(root=DataPart(data=respuesta.model_dump(mode="json")))
        mensaje = new_agent_parts_message(
            [parte], context_id=context.context_id, task_id=context.task_id
        )
        await event_queue.enqueue_event(mensaje)

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        inicio = time.perf_counter()

        try:
            solicitud = self._leer_solicitud(context)
        except _ErrorContrato as exc:
            log("a2a_recibido", trace_id=None, servicio=self._servicio)
            respuesta = RespuestaA2A.fallo(exc.codigo, exc.mensaje)
            await self._responder(context, event_queue, respuesta)
            log(
                "a2a_respondido",
                trace_id=None,
                duracion_ms=round((time.perf_counter() - inicio) * 1000, 2),
                servicio=self._servicio,
                ok=False,
                codigo=exc.codigo,
            )
            return

        log(
            "a2a_recibido",
            trace_id=solicitud.trace_id,
            servicio=self._servicio,
            skill=solicitud.skill,
        )
        try:
            respuesta = await self._procesar(solicitud)
        except _ErrorContrato as exc:
            respuesta = RespuestaA2A.fallo(exc.codigo, exc.mensaje)
        except Exception as exc:  # noqa: BLE001 - el cliente nunca ve el stacktrace
            import traceback

            log(
                "a2a_error_interno",
                trace_id=solicitud.trace_id,
                nivel="ERROR",
                servicio=self._servicio,
                skill=solicitud.skill,
                error=type(exc).__name__,
                stacktrace=traceback.format_exc(),
            )
            respuesta = RespuestaA2A.fallo(
                "INTERNO", "Error interno del agente. Revisa los logs del servicio."
            )

        await self._responder(context, event_queue, respuesta)
        log(
            "a2a_respondido",
            trace_id=solicitud.trace_id,
            duracion_ms=round((time.perf_counter() - inicio) * 1000, 2),
            servicio=self._servicio,
            skill=solicitud.skill,
            ok=respuesta.ok,
            codigo=None if respuesta.ok else respuesta.error.codigo if respuesta.error else None,
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        log(
            "a2a_cancelado",
            trace_id=None,
            nivel="WARNING",
            servicio=self._servicio,
            task_id=context.task_id,
        )


class MiddlewareBearer:
    """Middleware ASGI que exige Bearer salvo en rutas públicas."""

    def __init__(self, app: Any, tokens_permitidos: list[str]) -> None:
        self.app = app
        self.tokens_permitidos = [token for token in tokens_permitidos if token]

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        ruta = scope.get("path", "")
        if ruta in RUTAS_PUBLICAS or ruta.startswith("/.well-known/"):
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        autorizacion = headers.get(b"authorization", b"").decode("latin-1")
        if verificar_token(autorizacion, self.tokens_permitidos):
            await self.app(scope, receive, send)
            return
        log("a2a_no_autorizado", nivel="WARNING", ruta=ruta)
        respuesta = JSONResponse(
            status_code=401,
            content={
                "error": {
                    "codigo": "NO_AUTORIZADO",
                    "mensaje": "Token Bearer ausente o inválido.",
                }
            },
            headers={"WWW-Authenticate": "Bearer"},
        )
        await respuesta(scope, receive, send)


def _resolver_url(url_publica: str | None) -> str:
    url = (url_publica or os.getenv("AGENT_URL", "")).strip()
    if not url:
        raise ValueError(
            "Falta la URL pública del agente: pasa url_publica o define AGENT_URL."
        )
    return url.rstrip("/")


def _crear_agent_card(
    nombre: str,
    skills: Mapping[str, tuple[type, Any]],
    *,
    descripcion: str,
    version: str,
    url: str,
) -> AgentCard:
    return AgentCard(
        name=nombre,
        description=descripcion or f"Agente {nombre} de GlucoTrazo.",
        version=version,
        url=url,
        capabilities=AgentCapabilities(streaming=False),
        default_input_modes=[MODO_JSON],
        default_output_modes=[MODO_JSON],
        skills=[
            AgentSkill(
                id=skill_id,
                name=skill_id,
                description=f"Skill {skill_id} del agente {nombre}.",
                tags=["glucotrazo", nombre],
                input_modes=[MODO_JSON],
                output_modes=[MODO_JSON],
            )
            for skill_id in skills
        ],
        security_schemes={
            "bearer": SecurityScheme(
                root=HTTPAuthSecurityScheme(
                    scheme="bearer",
                    description="Token Bearer compartido entre los servicios de GlucoTrazo.",
                )
            )
        },
        security=[{"bearer": []}],
    )


def crear_servidor_a2a(
    nombre: str,
    skills: dict,
    grafo_langgraph: GrafoLangGraph,
    tokens_permitidos: list[str],
    *,
    descripcion: str = "",
    version: str = "0.1.0",
    url_publica: str | None = None,
) -> Starlette:
    """Crea la app ASGI (Starlette) de un agente A2A de GlucoTrazo.

    Args:
        nombre: nombre del servicio (``orquestador``, ``comidas``, ...).
        skills: ``{skill_id: (ModeloIn, ModeloOut)}``; normalmente una entrada
            de ``glucotrazo_shared.contracts.skills.SKILLS``.
        grafo_langgraph: grafo compilado con ``ainvoke`` (ver ``GrafoLangGraph``).
        tokens_permitidos: tokens Bearer aceptados; los vacíos se ignoran.
        descripcion: descripción publicada en la Agent Card.
        version: versión publicada en la Agent Card.
        url_publica: URL pública; si falta se usa ``AGENT_URL``.
    """
    tokens = [token.strip() for token in tokens_permitidos if token.strip()]
    if not tokens:
        raise ValueError(
            "Debes configurar al menos un token Bearer no vacío en tokens_permitidos."
        )

    configurar_logs(nombre, os.getenv("LOG_LEVEL", "INFO"))
    url = _resolver_url(url_publica)
    agent_card = _crear_agent_card(
        nombre,
        skills,
        descripcion=descripcion,
        version=version,
        url=url,
    )
    executor = ExecutorA2A(servicio=nombre, skills=skills, grafo=grafo_langgraph)
    handler = DefaultRequestHandler(executor, InMemoryTaskStore())
    app = A2AStarletteApplication(agent_card, handler).build()

    async def health(request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "servicio": nombre})

    app.add_route("/health", health, methods=["GET"])
    app.add_middleware(MiddlewareBearer, tokens_permitidos=tokens)
    log("servidor_a2a_creado", servicio=nombre, skills=len(skills))
    return app
