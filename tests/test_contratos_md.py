"""Verifica que docs/contratos.md no se desactualice del contrato real."""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel

import glucotrazo_shared.contracts.a2a as contrato_a2a
from glucotrazo_shared.contracts import modelos
from glucotrazo_shared.contracts.skills import SKILLS, validar_entrada, validar_salida

RUTA_DOC = Path(__file__).resolve().parents[1] / "docs" / "contratos.md"
DOC = RUTA_DOC.read_text(encoding="utf-8")


def _secciones(prefijo: str):
    patron = re.compile(rf"^## {prefijo}: (.+?)\s*$", re.MULTILINE)
    coincidencias = list(patron.finditer(DOC))
    for indice, coincidencia in enumerate(coincidencias):
        fin = (
            coincidencias[indice + 1].start()
            if indice + 1 < len(coincidencias)
            else len(DOC)
        )
        yield coincidencia.group(1).strip(), DOC[coincidencia.end() : fin]


def _primer_json(cuerpo: str) -> str:
    bloque = re.search(r"```json\n(.*?)\n```", cuerpo, re.DOTALL)
    assert bloque is not None, "Falta un bloque ```json en la sección"
    return bloque.group(1)


def _modelos_definidos() -> dict[str, type[BaseModel]]:
    resultado: dict[str, type[BaseModel]] = {}
    for modulo in (modelos, contrato_a2a):
        resultado.update(
            {
                nombre: objeto
                for nombre, objeto in vars(modulo).items()
                if isinstance(objeto, type)
                and issubclass(objeto, BaseModel)
                and objeto is not modelos.ModeloBase
                and objeto.__module__ == modulo.__name__
            }
        )
    return resultado


def test_todos_los_modelos_estan_documentados_y_validan() -> None:
    documentados = dict(_secciones("Modelo"))
    definidos = _modelos_definidos()
    assert set(definidos) - set(documentados) == set()
    assert set(documentados) - set(definidos) == set()
    for nombre, cuerpo in documentados.items():
        modelo = definidos[nombre]
        instancia = modelo.model_validate_json(_primer_json(cuerpo))
        assert isinstance(instancia, modelo)


def test_todas_las_skills_estan_documentadas_y_validan() -> None:
    documentadas = dict(_secciones("Skill"))
    esperadas = {skill for grupo in SKILLS.values() for skill in grupo}
    assert set(documentadas) == esperadas

    for skill, cuerpo in documentadas.items():
        solicitudes = re.findall(
            r"^### Solicitud[^\n]*\n+\s*```json\n(.*?)\n```", cuerpo, re.DOTALL | re.MULTILINE
        )
        respuestas = re.findall(
            r"^### Respuesta[^\n]*\n+\s*```json\n(.*?)\n```", cuerpo, re.DOTALL | re.MULTILINE
        )
        assert solicitudes, f"Falta la solicitud de {skill}"
        assert len(solicitudes) == len(respuestas), f"Pares incompletos en {skill}"
        for solicitud, respuesta in zip(solicitudes, respuestas, strict=True):
            validar_entrada(skill, json.loads(solicitud))
            validar_salida(skill, json.loads(respuesta))


def test_ejemplos_de_texto_requeridos() -> None:
    assert "once: pan y medio con palta y un trozo de torta" in DOC
    assert "glucosa 182 antes de dormir" in DOC
    assert "glucosa 2230" in DOC


def test_cada_skill_se_documenta_una_sola_vez() -> None:
    nombres = [nombre for nombre, _ in _secciones("Skill")]
    assert len(nombres) == len(set(nombres))

    modelos_doc = [nombre for nombre, _ in _secciones("Modelo")]
    assert len(modelos_doc) == len(set(modelos_doc))
