"""Cliente A2A de GlucoTrazo.

Envuelve el cliente del SDK, exige Bearer, propaga ``X-Trace-Id`` y nunca
propaga excepciones de red: siempre devuelve una ``RespuestaA2A``.
"""

from __future__ import annotations

import asyncio
import os
import time
import uuid
from typing import Any

import httpx
from a2a.client import (
    A2ACardResolver,
    A2AClientHTTPError,
    A2AClientTimeoutError,
    ClientCallContext,
    ClientCallInterceptor,
    ClientConfig,
    ClientFactory,
)
from a2a.types import DataPart, Message, Part, Role, Task, TransportProtocol
from pydantic import ValidationError

from glucotrazo_shared.contracts.a2a import RespuestaA2A, SolicitudA2A
from glucotrazo_shared.contracts.modelos import CodigoError
from glucotrazo_shared.logs import log


class _FalloA2A(Exception):
    def __init__(self, codigo: CodigoError, motivo: str, *, reintentable: bool) -> None:
        super().__init__(motivo)
        self.codigo = codigo
        self.motivo = motivo
        self.reintentable = reintentable


class _InterceptorTrazas(ClientCallInterceptor):
    """Agrega ``X-Trace-Id`` a cada llamada del SDK."""

    async def intercept(
        self,
        method_name: str,
        request_payload: dict[str, Any],
        http_kwargs: dict[str, Any],
        agent_card: Any,
        context: ClientCallContext | None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        trace_id = context.state.get("trace_id") if context else None
        if trace_id:
            headers = dict(http_kwargs.get("headers") or {})
            headers["X-Trace-Id"] = str(trace_id)
            http_kwargs["headers"] = headers
        return request_payload, http_kwargs


def _timeout_por_defecto() -> float:
    crudo = os.getenv("A2A_TIMEOUT_S", "30").strip()
    try:
        valor = float(crudo)
    except ValueError:
        return 30.0
    return valor if valor > 0 else 30.0


_TIMEOUT_DEFECTO = _timeout_por_defecto()


def _partes_de(evento: Any) -> list[Part]:
    if isinstance(evento, Message):
        return list(evento.parts)
    if isinstance(evento, tuple):
        tarea = evento[0]
        if isinstance(tarea, Task):
            partes: list[Part] = []
            for artefacto in tarea.artifacts or []:
                partes.extend(artefacto.parts)
            if partes:
                return partes
            for mensaje in reversed(tarea.history or []):
                if mensaje.role == Role.agent:
                    return list(mensaje.parts)
    return []


class ClienteA2A:
    """Cliente HTTP A2A con Bearer, caché de Agent Card y reintento acotado."""

    def __init__(
        self,
        url: str,
        token: str,
        *,
        timeout_s: float = _TIMEOUT_DEFECTO,
        reintentos: int = 1,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.url = url.rstrip("/")
        self.token = token
        self.timeout_s = timeout_s
        self.reintentos = max(0, reintentos)
        self._card: Any | None = None
        self._http = httpx.AsyncClient(
            base_url=self.url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
            timeout=self.timeout_s,
            transport=transporte,
        )
        self._interceptor = _InterceptorTrazas()

    async def __aenter__(self) -> ClienteA2A:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.cerrar()

    async def cerrar(self) -> None:
        await self._http.aclose()

    async def _obtener_card(self) -> Any:
        if self._card is None:
            resolvedor = A2ACardResolver(self._http, base_url=self.url)
            self._card = await resolvedor.get_agent_card()
        return self._card

    def _cliente_sdk(self, card: Any) -> Any:
        config = ClientConfig(
            streaming=False,
            httpx_client=self._http,
            supported_transports=[TransportProtocol.jsonrpc],
            use_client_preference=True,
        )
        return ClientFactory(config).create(card, interceptors=[self._interceptor])

    async def _intentar(self, skill: str, solicitud: SolicitudA2A) -> RespuestaA2A:
        try:
            card = await self._obtener_card()
        except A2AClientHTTPError as exc:
            if isinstance(exc.__cause__, (httpx.TimeoutException, A2AClientTimeoutError)):
                raise _FalloA2A(
                    "TIMEOUT",
                    f"timeout al obtener la Agent Card ({self.timeout_s:g}s)",
                    reintentable=True,
                ) from exc
            if exc.status_code in (401, 403):
                raise _FalloA2A(
                    "NO_AUTORIZADO", f"no autorizado (HTTP {exc.status_code})", reintentable=False
                ) from exc
            if exc.status_code >= 500:
                raise _FalloA2A(
                    "DEPENDENCIA_CAIDA", f"error HTTP {exc.status_code}", reintentable=True
                ) from exc
            raise _FalloA2A(
                "DEPENDENCIA_CAIDA", f"error HTTP {exc.status_code}", reintentable=False
            ) from exc
        except (httpx.TimeoutException, A2AClientTimeoutError) as exc:
            raise _FalloA2A(
                "TIMEOUT", f"timeout al obtener la Agent Card ({self.timeout_s:g}s)",
                reintentable=True,
            ) from exc
        except (httpx.HTTPError, OSError) as exc:
            raise _FalloA2A(
                "DEPENDENCIA_CAIDA", "no se pudo obtener la Agent Card", reintentable=True
            ) from exc

        mensaje = Message(
            message_id=str(uuid.uuid4()),
            role=Role.user,
            parts=[
                Part(root=DataPart(data=solicitud.model_dump(mode="json"))),
            ],
        )
        cliente = self._cliente_sdk(card)
        contexto = ClientCallContext(state={"trace_id": solicitud.trace_id})

        try:
            evento: Any | None = None
            async for recibido in cliente.send_message(mensaje, context=contexto):
                evento = recibido
        except A2AClientHTTPError as exc:
            if exc.status_code in (401, 403):
                raise _FalloA2A(
                    "NO_AUTORIZADO", f"no autorizado (HTTP {exc.status_code})", reintentable=False
                ) from exc
            if exc.status_code in (400, 404, 405, 406, 409, 415, 422):
                raise _FalloA2A(
                    "ENTRADA_INVALIDA", f"solicitud rechazada (HTTP {exc.status_code})",
                    reintentable=False,
                ) from exc
            if exc.status_code >= 500:
                raise _FalloA2A(
                    "DEPENDENCIA_CAIDA", f"error HTTP {exc.status_code}", reintentable=True
                ) from exc
            raise _FalloA2A(
                "DEPENDENCIA_CAIDA", f"error HTTP {exc.status_code}", reintentable=False
            ) from exc
        except (httpx.TimeoutException, A2AClientTimeoutError) as exc:
            raise _FalloA2A(
                "TIMEOUT", f"timeout de {self.timeout_s:g}s al llamar la skill {skill}",
                reintentable=True,
            ) from exc
        except (httpx.HTTPError, OSError) as exc:
            raise _FalloA2A(
                "DEPENDENCIA_CAIDA", "no se pudo conectar con el agente", reintentable=True
            ) from exc

        if evento is None:
            raise _FalloA2A(
                "SALIDA_INVALIDA", "el agente no devolvió mensaje", reintentable=False
            )
        data = None
        for parte in _partes_de(evento):
            if isinstance(parte.root, DataPart):
                data = parte.root.data
                break
        if data is None:
            raise _FalloA2A(
                "SALIDA_INVALIDA", "la respuesta no incluye DataPart", reintentable=False
            )
        try:
            return RespuestaA2A.model_validate(data)
        except ValidationError as exc:
            raise _FalloA2A(
                "SALIDA_INVALIDA", f"RespuestaA2A inválida: {exc.error_count()} error(es)",
                reintentable=False,
            ) from exc

    async def llamar(self, skill: str, solicitud: SolicitudA2A) -> RespuestaA2A:
        """Llama a ``skill`` y devuelve siempre una ``RespuestaA2A``.

        Reintenta solo ante errores de red o HTTP 5xx (hasta ``reintentos``
        veces). Nunca reintenta 401, 403 o 422.
        """
        inicio = time.perf_counter()
        servicio = skill.split(".", 1)[0] if "." in skill else "a2a"
        respuesta: RespuestaA2A | None = None
        intentos = 0

        for intento in range(self.reintentos + 1):
            intentos = intento + 1
            try:
                respuesta = await self._intentar(skill, solicitud)
                break
            except _FalloA2A as exc:
                if exc.reintentable and intento < self.reintentos:
                    await asyncio.sleep(0.25 * (intento + 1))
                    continue
                respuesta = RespuestaA2A.fallo(exc.codigo, f"{servicio}: {exc.motivo}")
                break
            except Exception as exc:  # noqa: BLE001 - nunca se propaga al llamador
                log(
                    "cliente_a2a_error",
                    trace_id=solicitud.trace_id,
                    nivel="ERROR",
                    servicio=servicio,
                    skill=skill,
                    error=type(exc).__name__,
                )
                respuesta = RespuestaA2A.fallo(
                    "INTERNO", f"{servicio}: error inesperado ({type(exc).__name__})"
                )
                break

        assert respuesta is not None
        log(
            "llamada_a2a",
            trace_id=solicitud.trace_id,
            duracion_ms=round((time.perf_counter() - inicio) * 1000, 2),
            skill=skill,
            ok=respuesta.ok,
            codigo=None if respuesta.ok else respuesta.error.codigo if respuesta.error else None,
            intentos=intentos,
        )
        return respuesta

    def llamar_sync(self, skill: str, solicitud: SolicitudA2A) -> RespuestaA2A:
        """Versión síncrona de :meth:`llamar` para scripts simples."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.llamar(skill, solicitud))
        raise RuntimeError("llamar_sync no puede usarse dentro de un event loop activo")
