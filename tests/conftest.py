"""Fixtures compartidas por los tests."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pytest

from glucotrazo_shared.a2a.servidor import crear_servidor_a2a
from glucotrazo_shared.contracts.a2a import SolicitudA2A
from glucotrazo_shared.contracts.modelos import EntradaMensaje, RespuestaUsuario
from glucotrazo_shared.contracts.skills import SKILLS

TOKEN = "token-secreto"
TOKEN_AJENO = "token-ajeno"
ZONA = ZoneInfo("America/Santiago")


def entrada_valida(
    texto: str = "once: pan y medio con palta y un trozo de torta",
    *,
    trace_id: str = "trace-123",
    usuario_id: str = "usr_001",
) -> EntradaMensaje:
    return EntradaMensaje(
        trace_id=trace_id,
        usuario_id=usuario_id,
        texto=texto,
        origen="texto",
        fecha_hora=datetime(2026, 11, 28, 18, 30, tzinfo=ZONA),
    )


def solicitud_para(
    skill: str = "orquestador.procesar_mensaje",
    *,
    trace_id: str = "trace-123",
    input_data: dict[str, Any] | None = None,
) -> SolicitudA2A:
    return SolicitudA2A(
        skill=skill,
        usuario_id="usr_001",
        trace_id=trace_id,
        input=input_data
        if input_data is not None
        else entrada_valida(trace_id=trace_id).model_dump(mode="json"),
    )


def payload_jsonrpc(solicitud: SolicitudA2A) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "message/send",
        "params": {
            "message": {
                "kind": "message",
                "messageId": str(uuid.uuid4()),
                "role": "user",
                "parts": [{"kind": "data", "data": solicitud.model_dump(mode="json")}],
            }
        },
    }


def data_de_respuesta(cuerpo: dict[str, Any]) -> dict[str, Any]:
    return cuerpo["result"]["parts"][0]["data"]


class GrafoFijo:
    """Grafo de prueba configurable."""

    def __init__(
        self,
        salida: Any | None = None,
        *,
        error: Any | None = None,
        excepcion: Exception | None = None,
    ) -> None:
        self.salida = salida or RespuestaUsuario(texto="Mensaje recibido.", tipo="respuesta")
        self.error = error
        self.excepcion = excepcion
        self.llamadas: list[dict[str, Any]] = []

    async def ainvoke(self, estado: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.llamadas.append(estado)
        if self.excepcion is not None:
            raise self.excepcion
        if self.error is not None:
            return {"error": self.error}
        return {"salida": self.salida}


class TransporteContador(httpx.AsyncBaseTransport):
    """Envuelve un transporte y registra las requests."""

    def __init__(self, interno: httpx.AsyncBaseTransport) -> None:
        self.interno = interno
        self.requests: list[httpx.Request] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return await self.interno.handle_async_request(request)


@pytest.fixture
def grafo() -> GrafoFijo:
    return GrafoFijo()


@pytest.fixture
def app(grafo: GrafoFijo):
    return crear_servidor_a2a(
        "orquestador",
        SKILLS["orquestador"],
        grafo,
        [TOKEN],
        descripcion="Orquestador de prueba",
        url_publica="http://test",
    )


@pytest.fixture
def transporte(app) -> TransporteContador:
    return TransporteContador(httpx.ASGITransport(app=app))
