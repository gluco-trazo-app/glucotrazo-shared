"""Tests de logs JSON: una línea, claves obligatorias y filtrado de PII."""

from __future__ import annotations

import json

from glucotrazo_shared.logs import configurar_logs, log, medir


def _leer(captured: str) -> list[dict]:
    lineas = [linea for linea in captured.splitlines() if linea.strip()]
    return [json.loads(linea) for linea in lineas]


def test_log_es_una_linea_json_con_campos(capsys) -> None:
    configurar_logs("comidas", "INFO")
    log("mensaje_clasificado", trace_id="trace-1", duracion_ms=12.5, intento=1)
    salida = capsys.readouterr().out
    registros = _leer(salida)
    assert len(registros) == 1
    registro = registros[0]
    assert registro["servicio"] == "comidas"
    assert registro["trace_id"] == "trace-1"
    assert registro["evento"] == "mensaje_clasificado"
    assert registro["duracion_ms"] == 12.5
    assert registro["nivel"] == "INFO"
    assert registro["intento"] == 1
    assert registro["timestamp"].endswith("Z")


def test_log_descarta_claves_prohibidas(capsys) -> None:
    configurar_logs("glucosa")
    log(
        "inyeccion_detectada",
        trace_id="t",
        texto="once con pan",
        email="persona@example.com",
        nombre="Ana",
        token="secreto",
        authorization="Bearer secreto",
        password="1234",
        valor_mg_dl=182,
        motivo="patron",
    )
    salida = capsys.readouterr().out
    registro = _leer(salida)[0]
    for prohibida in (
        "texto",
        "email",
        "nombre",
        "token",
        "authorization",
        "password",
        "valor_mg_dl",
    ):
        assert prohibida not in registro
    assert registro["motivo"] == "patron"
    assert "once con pan" not in salida
    assert "persona@example.com" not in salida


def test_medir_calcula_duracion(capsys) -> None:
    configurar_logs("api")
    with medir("llamada_api", "trace-9"):
        pass
    registro = _leer(capsys.readouterr().out)[0]
    assert registro["evento"] == "llamada_api"
    assert registro["trace_id"] == "trace-9"
    assert isinstance(registro["duracion_ms"], float)
    assert registro["duracion_ms"] >= 0


def test_medir_registra_error_si_el_bloque_falla(capsys) -> None:
    configurar_logs("api")
    try:
        with medir("operacion", "trace-10"):
            raise RuntimeError("falla")
    except RuntimeError:
        pass
    registro = _leer(capsys.readouterr().out)[0]
    assert registro["nivel"] == "ERROR"
    assert registro["evento"] == "operacion"


def test_nivel_invalido_cae_en_info(capsys) -> None:
    configurar_logs("api")
    log("evento", nivel="NO_EXISTE")
    registro = _leer(capsys.readouterr().out)[0]
    assert registro["nivel"] == "INFO"
