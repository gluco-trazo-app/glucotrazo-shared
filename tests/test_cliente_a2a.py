"""Tests del cliente A2A: éxito, 401, reintentos y errores de red."""

from __future__ import annotations

import httpx
import pytest

from glucotrazo_shared.a2a.cliente import ClienteA2A
from tests.conftest import (
    TOKEN,
    TOKEN_AJENO,
    TransporteContador,
    solicitud_para,
)


async def test_caso_feliz(app) -> None:
    transporte = TransporteContador(httpx.ASGITransport(app=app))
    cliente = ClienteA2A("http://test", TOKEN, transporte=transporte)
    try:
        respuesta = await cliente.llamar("orquestador.procesar_mensaje", solicitud_para())
    finally:
        await cliente.cerrar()
    assert respuesta.ok is True
    assert respuesta.data is not None
    assert respuesta.data["texto"] == "Mensaje recibido."


async def test_propaga_x_trace_id(app) -> None:
    transporte = TransporteContador(httpx.ASGITransport(app=app))
    cliente = ClienteA2A("http://test", TOKEN, transporte=transporte)
    try:
        await cliente.llamar(
            "orquestador.procesar_mensaje", solicitud_para(trace_id="trace-propaga")
        )
    finally:
        await cliente.cerrar()
    posts = [r for r in transporte.requests if r.method == "POST"]
    assert len(posts) == 1
    assert posts[0].headers["x-trace-id"] == "trace-propaga"
    assert posts[0].headers["authorization"] == f"Bearer {TOKEN}"


async def test_401_no_reintenta_y_devuelve_no_autorizado(app) -> None:
    transporte = TransporteContador(httpx.ASGITransport(app=app))
    cliente = ClienteA2A("http://test", TOKEN_AJENO, transporte=transporte, reintentos=2)
    try:
        respuesta = await cliente.llamar("orquestador.procesar_mensaje", solicitud_para())
    finally:
        await cliente.cerrar()
    assert respuesta.ok is False
    assert respuesta.error is not None
    assert respuesta.error.codigo == "NO_AUTORIZADO"
    assert respuesta.error.mensaje.startswith("orquestador: ")
    posts = [r for r in transporte.requests if r.method == "POST"]
    assert len(posts) == 1


async def test_servidor_caido_reintenta_y_devuelve_dependencia_caida() -> None:
    llamadas: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(request)
        raise httpx.ConnectError("conexión rechazada", request=request)

    cliente = ClienteA2A(
        "http://test", TOKEN, transporte=httpx.MockTransport(handler), reintentos=1
    )
    try:
        respuesta = await cliente.llamar("orquestador.procesar_mensaje", solicitud_para())
    finally:
        await cliente.cerrar()
    assert respuesta.ok is False
    assert respuesta.error is not None
    assert respuesta.error.codigo == "DEPENDENCIA_CAIDA"
    assert respuesta.error.mensaje.startswith("orquestador: ")
    assert len(llamadas) == 2


async def test_timeout_devuelve_timeout_tras_reintento() -> None:
    llamadas: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(request)
        raise httpx.ReadTimeout("timeout de prueba", request=request)

    cliente = ClienteA2A(
        "http://test", TOKEN, transporte=httpx.MockTransport(handler), reintentos=1
    )
    try:
        respuesta = await cliente.llamar("orquestador.procesar_mensaje", solicitud_para())
    finally:
        await cliente.cerrar()
    assert respuesta.ok is False
    assert respuesta.error is not None
    assert respuesta.error.codigo == "TIMEOUT"
    assert len(llamadas) == 2


async def test_5xx_reintenta(app) -> None:
    llamadas: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(request)
        return httpx.Response(503, json={"error": "no disponible"}, request=request)

    cliente = ClienteA2A(
        "http://test", TOKEN, transporte=httpx.MockTransport(handler), reintentos=1
    )
    try:
        respuesta = await cliente.llamar("orquestador.procesar_mensaje", solicitud_para())
    finally:
        await cliente.cerrar()
    assert respuesta.ok is False
    assert respuesta.error is not None
    assert respuesta.error.codigo == "DEPENDENCIA_CAIDA"
    assert len(llamadas) == 2


async def test_422_no_reintenta(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        card = (await http.get("/.well-known/agent-card.json")).json()

    llamadas: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(request)
        if request.method == "GET":
            return httpx.Response(200, json=card, request=request)
        return httpx.Response(422, json={"error": "entidad no procesable"}, request=request)

    cliente = ClienteA2A(
        "http://test", TOKEN, transporte=httpx.MockTransport(handler), reintentos=2
    )
    try:
        respuesta = await cliente.llamar("orquestador.procesar_mensaje", solicitud_para())
    finally:
        await cliente.cerrar()
    assert respuesta.ok is False
    assert respuesta.error is not None
    assert respuesta.error.codigo == "ENTRADA_INVALIDA"
    posts = [r for r in llamadas if r.method == "POST"]
    assert len(posts) == 1


async def test_skill_desconocida_desde_el_cliente(app) -> None:
    cliente = ClienteA2A(
        "http://test", TOKEN, transporte=httpx.ASGITransport(app=app)
    )
    try:
        respuesta = await cliente.llamar(
            "orquestador.no_existe",
            solicitud_para(skill="orquestador.no_existe", input_data={}),
        )
    finally:
        await cliente.cerrar()
    assert respuesta.ok is False
    assert respuesta.error is not None
    assert respuesta.error.codigo == "SKILL_DESCONOCIDA"


async def test_llamar_sync_dentro_de_un_loop_falla(app) -> None:
    cliente = ClienteA2A("http://test", TOKEN, transporte=httpx.ASGITransport(app=app))
    try:
        with pytest.raises(RuntimeError):
            cliente.llamar_sync("orquestador.procesar_mensaje", solicitud_para())
    finally:
        await cliente.cerrar()
