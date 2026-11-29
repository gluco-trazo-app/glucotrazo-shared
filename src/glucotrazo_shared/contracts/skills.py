"""Catálogo de skills A2A de GlucoTrazo.

``SKILLS`` es la fuente de verdad del contrato: para cada servicio declara qué
skills existen y cuáles son sus modelos de entrada y salida. La salida puede ser
una unión de modelos y se valida con ``pydantic.TypeAdapter``.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, TypeAdapter, ValidationError

from glucotrazo_shared.contracts.modelos import (
    EntradaMensaje,
    MedicionGlucosa,
    PreguntaFaltante,
    RegistroComida,
    RespuestaUsuario,
    ResumenDia,
    SolicitudResumen,
)

SKILLS: dict[str, dict[str, tuple[type, Any]]] = {
    "orquestador": {
        "orquestador.procesar_mensaje": (EntradaMensaje, RespuestaUsuario),
    },
    "comidas": {
        "comidas.interpretar_comida": (EntradaMensaje, RegistroComida | PreguntaFaltante),
    },
    "glucosa": {
        "glucosa.interpretar_medicion": (EntradaMensaje, MedicionGlucosa),
    },
    "analista": {
        "analista.resumen_dia": (SolicitudResumen, ResumenDia | PreguntaFaltante),
        "analista.responder_pregunta": (EntradaMensaje, RespuestaUsuario),
    },
}

Servicio = str
ModeloIn = type[BaseModel]
ModeloOut = Any


def _buscar(skill: str) -> tuple[ModeloIn, ModeloOut, Servicio]:
    for servicio, skills in SKILLS.items():
        if skill in skills:
            modelo_in, modelo_out = skills[skill]
            return modelo_in, modelo_out, servicio
    disponibles = ", ".join(sorted(s for skills in SKILLS.values() for s in skills))
    raise ValueError(f"Skill desconocida: {skill!r}. Skills disponibles: {disponibles}")


def _validar(tipo: ModeloIn | ModeloOut, data: Any, *, tipo_dato: str) -> BaseModel:
    try:
        resultado = TypeAdapter(tipo).validate_python(data)
    except ValidationError as exc:
        raise ValueError(f"{tipo_dato} inválida para el contrato: {exc}") from exc
    if not isinstance(resultado, BaseModel):
        raise ValueError(f"{tipo_dato} inválida: se esperaba un modelo Pydantic")
    return resultado


def validar_entrada(skill: str, data: Any) -> BaseModel:
    """Valida ``data`` contra el modelo de entrada de ``skill``.

    Lanza ``ValueError`` con un mensaje claro si la skill no existe o si el dato
    no cumple el contrato.
    """
    modelo_in, _, _ = _buscar(skill)
    return _validar(modelo_in, data, tipo_dato="Entrada")


def validar_salida(skill: str, data: Any) -> BaseModel:
    """Valida ``data`` contra el modelo (o unión) de salida de ``skill``.

    Lanza ``ValueError`` con un mensaje claro si la skill no existe o si el dato
    no cumple el contrato.
    """
    _, modelo_out, _ = _buscar(skill)
    return _validar(modelo_out, data, tipo_dato="Salida")


def modelos_de_skill(skill: str) -> tuple[ModeloIn, ModeloOut, Servicio]:
    """Devuelve ``(ModeloIn, ModeloOut, servicio)`` para una skill registrada."""
    return _buscar(skill)
