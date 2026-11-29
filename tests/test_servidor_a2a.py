"""Tests del servidor A2A: Bearer, Agent Card, /health y validaciones."""

from __future__ import annotations

import httpx
import pytest

from glucotrazo_shared.a2a.servidor import crear_servidor_a2a
from glucotrazo_shared.contracts.modelos import ErrorInfo
from glucotrazo_shared.contracts.skills import SKILLS
from glucotrazo_shared.testing.falsos import crear_agente_falso
from tests.conftest import (
    TOKEN,
    TOKEN_AJENO,
    GrafoFijo,
    data_de_respuesta,
    payload_jsonrpc,
    solicitud_para,
)


async def _post(app, solicitud, token: str | None = TOKEN) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as cliente:
        return await cliente.post("/", json=payload_jsonrpc(solicitud), headers=headers)


async def test_token_correcto_ejecuta_grafo(app, grafo: GrafoFijo) -> None:
    respuesta = await _post(app, solicitud_para())
    assert respuesta.status_code == 200
    data = data_de_respuesta(respuesta.json())
    assert data["ok"] is True
    assert data["data"]["texto"] == "Mensaje recibido."
    assert len(grafo.llamadas) == 1
    estado = grafo.llamadas[0]
    assert estado["skill"] == "orquestador.procesar_mensaje"
    assert estado["usuario_id"] == "usr_001"
    assert estado["trace_id"] == "trace-123"
    assert estado["entrada"].texto.startswith("once:")


async def test_sin_token_responde_401_y_no_ejecuta(app, grafo: GrafoFijo) -> None:
    respuesta = await _post(app, solicitud_para(), token=None)
    assert respuesta.status_code == 401
    assert respuesta.headers["www-authenticate"] == "Bearer"
    assert grafo.llamadas == []


async def test_token_ajeno_responde_401_y_no_ejecuta(app, grafo: GrafoFijo) -> None:
    respuesta = await _post(app, solicitud_para(), token=TOKEN_AJENO)
    assert respuesta.status_code == 401
    assert grafo.llamadas == []


async def test_skill_desconocida(app) -> None:
    respuesta = await _post(
        app, solicitud_para(skill="orquestador.no_existe", input_data={})
    )
    assert respuesta.status_code == 200
    data = data_de_respuesta(respuesta.json())
    assert data["ok"] is False
    assert data["error"]["codigo"] == "SKILL_DESCONOCIDA"


async def test_entrada_invalida(app, grafo: GrafoFijo) -> None:
    respuesta = await _post(
        app, solicitud_para(input_data={"texto": "falta todo lo demás"})
    )
    data = data_de_respuesta(respuesta.json())
    assert data["ok"] is False
    assert data["error"]["codigo"] == "ENTRADA_INVALIDA"
    assert grafo.llamadas == []


async def test_agent_card_publica_sin_token_con_bearer(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as cliente:
        respuesta = await cliente.get("/.well-known/agent-card.json")
    assert respuesta.status_code == 200
    card = respuesta.json()
    assert card["name"] == "orquestador"
    assert card["capabilities"]["streaming"] is False
    assert card["securitySchemes"]["bearer"]["scheme"] == "bearer"
    assert card["securitySchemes"]["bearer"]["type"] == "http"
    assert card["security"] == [{"bearer": []}]
    assert [skill["id"] for skill in card["skills"]] == ["orquestador.procesar_mensaje"]
    assert card["skills"][0]["inputModes"] == ["application/json"]
    assert card["skills"][0]["outputModes"] == ["application/json"]


async def test_health_publico(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as cliente:
        respuesta = await cliente.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"status": "ok", "servicio": "orquestador"}


async def test_ruta_desconocida_sin_token_tambien_es_401(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as cliente:
        respuesta = await cliente.get("/otra")
    assert respuesta.status_code == 401


async def test_error_del_grafo_se_propaga() -> None:
    grafo = GrafoFijo(error=ErrorInfo(codigo="DEPENDENCIA_CAIDA", mensaje="API caída"))
    app = crear_servidor_a2a(
        "orquestador", SKILLS["orquestador"], grafo, [TOKEN], url_publica="http://test"
    )
    respuesta = await _post(app, solicitud_para())
    data = data_de_respuesta(respuesta.json())
    assert data["ok"] is False
    assert data["error"]["codigo"] == "DEPENDENCIA_CAIDA"
    assert data["error"]["mensaje"] == "API caída"


async def test_salida_invalida_del_grafo() -> None:
    grafo = GrafoFijo(salida={"texto": "sin tipo"})
    app = crear_servidor_a2a(
        "orquestador", SKILLS["orquestador"], grafo, [TOKEN], url_publica="http://test"
    )
    respuesta = await _post(app, solicitud_para())
    data = data_de_respuesta(respuesta.json())
    assert data["ok"] is False
    assert data["error"]["codigo"] == "SALIDA_INVALIDA"


async def test_excepcion_del_grafo_es_interna_y_no_filtra_stacktrace() -> None:
    grafo = GrafoFijo(excepcion=RuntimeError("detalle secreto interno"))
    app = crear_servidor_a2a(
        "orquestador", SKILLS["orquestador"], grafo, [TOKEN], url_publica="http://test"
    )
    respuesta = await _post(app, solicitud_para())
    data = data_de_respuesta(respuesta.json())
    assert data["ok"] is False
    assert data["error"]["codigo"] == "INTERNO"
    assert "detalle secreto interno" not in data["error"]["mensaje"]
    assert "Traceback" not in data["error"]["mensaje"]


@pytest.mark.parametrize(
    ("servicio", "skill", "input_data"),
    [
        ("orquestador", "orquestador.procesar_mensaje", None),
        ("comidas", "comidas.interpretar_comida", None),
        ("glucosa", "glucosa.interpretar_medicion", None),
        (
            "analista",
            "analista.resumen_dia",
            {"usuario_id": "usr_001", "fecha": "2026-11-28"},
        ),
        ("analista", "analista.responder_pregunta", None),
    ],
)
async def test_agentes_falsos_responden_todos_los_ejemplos(
    servicio: str, skill: str, input_data: dict | None
) -> None:
    app = crear_agente_falso(servicio, token=TOKEN, url_publica="http://test")
    solicitud = solicitud_para(skill=skill, input_data=input_data)
    respuesta = await _post(app, solicitud)
    data = data_de_respuesta(respuesta.json())
    assert data["ok"] is True, data


async def test_agente_falso_comidas_responde_ejemplo() -> None:
    app = crear_agente_falso("comidas", token=TOKEN, url_publica="http://test")
    solicitud = solicitud_para(skill="comidas.interpretar_comida")
    respuesta = await _post(app, solicitud)
    data = data_de_respuesta(respuesta.json())
    assert data["ok"] is True
    assert data["data"]["momento"] == "once"
    assert data["data"]["carbohidratos_total_g"] == 47.0


async def test_servidor_exige_al_menos_un_token() -> None:
    with pytest.raises(ValueError, match="al menos un token"):
        crear_servidor_a2a(
            "orquestador", SKILLS["orquestador"], GrafoFijo(), ["", "   "], url_publica="http://x"
        )
