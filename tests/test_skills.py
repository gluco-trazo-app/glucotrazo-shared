"""Tests del catálogo de skills y de la validación de entrada/salida."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from glucotrazo_shared.contracts.a2a import RespuestaA2A
from glucotrazo_shared.contracts.modelos import (
    EntradaMensaje,
    MedicionGlucosa,
    PreguntaFaltante,
    RegistroComida,
    RespuestaUsuario,
    ResumenDia,
    SolicitudResumen,
)
from glucotrazo_shared.contracts.skills import SKILLS, validar_entrada, validar_salida
from tests.conftest import entrada_valida


def _registro_comida() -> dict:
    return {
        "momento": "once",
        "hora": "18:30",
        "alimentos": [
            {"nombre": "pan", "porcion": "medio", "carbohidratos_g": 15.0, "confianza": "alta"}
        ],
        "carbohidratos_total_g": 15.0,
    }


def _resumen() -> dict:
    return {
        "fecha": "2026-11-28",
        "valor_mg_dl": 182,
        "meta_mg_dl": 150,
        "diferencia": 32,
        "comidas_destacadas": ["once"],
        "datos_faltantes": [],
        "asociaciones": [],
        "aviso_medico": "GlucoTrazo no entrega consejo médico.",
    }


def _salidas() -> dict[str, dict]:
    return {
        "orquestador.procesar_mensaje": {"texto": "ok", "tipo": "respuesta"},
        "comidas.interpretar_comida": _registro_comida(),
        "glucosa.interpretar_medicion": {
            "valor_mg_dl": 182,
            "hora": "22:30",
            "momento": "antes_de_dormir",
            "valido": True,
            "motivo_rechazo": None,
        },
        "analista.resumen_dia": _resumen(),
        "analista.responder_pregunta": {"texto": "ok", "tipo": "respuesta"},
    }


def _entradas() -> dict[str, dict]:
    entrada = entrada_valida().model_dump(mode="json")
    return {
        "orquestador.procesar_mensaje": entrada,
        "comidas.interpretar_comida": entrada,
        "glucosa.interpretar_medicion": entrada,
        "analista.resumen_dia": {"usuario_id": "usr_001", "fecha": "2026-11-28"},
        "analista.responder_pregunta": entrada,
    }


def test_catalogo_tiene_cuatro_servicios_y_cinco_skills() -> None:
    assert set(SKILLS) == {"orquestador", "comidas", "glucosa", "analista"}
    skills = [skill for grupo in SKILLS.values() for skill in grupo]
    assert len(skills) == 5
    for servicio, grupo in SKILLS.items():
        for skill in grupo:
            assert skill.startswith(f"{servicio}.")


@pytest.mark.parametrize("skill", [s for grupo in SKILLS.values() for s in grupo])
def test_validar_entrada_y_salida_de_cada_skill(skill: str) -> None:
    entrada = validar_entrada(skill, _entradas()[skill])
    salida = validar_salida(skill, _salidas()[skill])
    assert entrada.__class__ in (
        EntradaMensaje,
        SolicitudResumen,
    )
    assert salida.__class__ in (
        RespuestaUsuario,
        RegistroComida,
        MedicionGlucosa,
        ResumenDia,
        PreguntaFaltante,
    )


def test_salida_union_acepta_pregunta_faltante() -> None:
    salida = validar_salida(
        "comidas.interpretar_comida",
        {"pregunta": "¿Qué comiste en la once?", "dato_faltante": "alimentos"},
    )
    assert isinstance(salida, PreguntaFaltante)


def test_salida_union_acepta_resumen() -> None:
    assert isinstance(validar_salida("analista.resumen_dia", _resumen()), ResumenDia)


def test_skill_desconocida_lanza_value_error() -> None:
    with pytest.raises(ValueError, match="Skill desconocida"):
        validar_entrada("no.existe", {})
    with pytest.raises(ValueError, match="Skill desconocida"):
        validar_salida("no.existe", {})


def test_entrada_invalida_lanza_value_error() -> None:
    with pytest.raises(ValueError, match="Entrada inválida"):
        validar_entrada("glucosa.interpretar_medicion", {"texto": "falta todo"})


def test_salida_invalida_lanza_value_error() -> None:
    with pytest.raises(ValueError, match="Salida inválida"):
        validar_salida("glucosa.interpretar_medicion", {"valor_mg_dl": 182})


def test_respuesta_a2a_exito_con_modelo_de_salida() -> None:
    salida = validar_salida("comidas.interpretar_comida", _registro_comida())
    respuesta = RespuestaA2A.exito(salida)
    assert respuesta.ok
    assert respuesta.data is not None
    assert respuesta.data["momento"] == "once"


def test_medicion_glucosa_no_admite_extra() -> None:
    with pytest.raises(ValidationError):
        MedicionGlucosa(
            valor_mg_dl=182,
            hora="22:30",
            momento="antes_de_dormir",
            valido=True,
            motivo_rechazo=None,
            campo_extra=1,
        )
