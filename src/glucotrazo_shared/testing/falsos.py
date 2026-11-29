"""Servidores A2A falsos para desarrollo y pruebas.

Nunca se importa desde código de producción. Cualquier compañero puede levantar
un agente falso sin escribir código::

    python -m glucotrazo_shared.testing.falsos --servicio comidas --puerto 8002

Token por defecto: ``token-dev`` (o ``GLUCOTRAZO_FAKE_TOKEN``).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from glucotrazo_shared.a2a.servidor import crear_servidor_a2a
from glucotrazo_shared.contracts.skills import SKILLS
from glucotrazo_shared.guardrails import AVISO_MEDICO

TOKEN_POR_DEFECTO = "token-dev"

RESPUESTAS_POR_DEFECTO: dict[str, dict[str, dict[str, Any]]] = {
    "orquestador": {
        "orquestador.procesar_mensaje": {
            "texto": "Registré tu once: pan y medio con palta y un trozo de torta.",
            "tipo": "registro_comida",
            "registro_id": "11111111-1111-4111-8111-111111111111",
        }
    },
    "comidas": {
        "comidas.interpretar_comida": {
            "momento": "once",
            "hora": "18:30",
            "alimentos": [
                {
                    "nombre": "pan",
                    "porcion": "medio pan",
                    "carbohidratos_g": 15.0,
                    "confianza": "alta",
                },
                {
                    "nombre": "palta",
                    "porcion": "un trozo",
                    "carbohidratos_g": 2.0,
                    "confianza": "alta",
                },
                {
                    "nombre": "torta",
                    "porcion": "un trozo",
                    "carbohidratos_g": 30.0,
                    "confianza": "media",
                },
            ],
            "carbohidratos_total_g": 47.0,
        }
    },
    "glucosa": {
        "glucosa.interpretar_medicion": {
            "valor_mg_dl": 182,
            "hora": "22:30",
            "momento": "antes_de_dormir",
            "valido": True,
            "motivo_rechazo": None,
            "alerta": None,
        }
    },
    "analista": {
        "analista.resumen_dia": {
            "fecha": "2026-11-28",
            "valor_mg_dl": 182,
            "meta_mg_dl": 150,
            "diferencia": 32,
            "comidas_destacadas": ["once: pan y medio con palta y un trozo de torta"],
            "datos_faltantes": [],
            "asociaciones": [
                "La once incluyó torta, lo que coincidió con la glucosa de 182 mg/dL."
            ],
            "aviso_medico": AVISO_MEDICO,
        },
        "analista.responder_pregunta": {
            "texto": "El registro del día está completo: hay una comida y una medición.",
            "tipo": "respuesta",
            "registro_id": None,
        },
    },
}


class _GrafoFijo:
    """Grafo mínimo compatible con el contrato del servidor."""

    def __init__(self, respuestas: dict[str, dict[str, Any]]) -> None:
        self._respuestas = respuestas

    async def ainvoke(self, entrada: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        skill = entrada.get("skill")
        if skill not in self._respuestas:
            return {
                "error": {
                    "codigo": "INTERNO",
                    "mensaje": f"El agente falso no tiene respuesta para {skill!r}.",
                }
            }
        return {"salida": self._respuestas[skill]}


def crear_agente_falso(
    servicio: str,
    respuestas: dict[str, dict] | None = None,
    token: str = TOKEN_POR_DEFECTO,
    *,
    url_publica: str | None = None,
) -> Any:
    """Devuelve una app ASGI A2A real con respuestas fijas.

    ``respuestas`` se indexa por id de skill y sobreescribe los ejemplos por
    defecto. Debe incluir todas las skills del servicio.
    """
    if servicio not in SKILLS:
        raise ValueError(
            f"Servicio desconocido: {servicio!r}. Disponibles: {', '.join(sorted(SKILLS))}"
        )
    skills = SKILLS[servicio]
    combinadas: dict[str, dict[str, Any]] = dict(RESPUESTAS_POR_DEFECTO[servicio])
    if respuestas:
        combinadas.update(respuestas)

    faltantes = [skill for skill in skills if skill not in combinadas]
    if faltantes:
        raise ValueError(
            f"Faltan respuestas para las skills: {', '.join(faltantes)}"
        )

    return crear_servidor_a2a(
        nombre=f"falso-{servicio}",
        skills=skills,
        grafo_langgraph=_GrafoFijo(combinadas),
        tokens_permitidos=[token],
        descripcion=f"Agente falso de {servicio} para desarrollo de GlucoTrazo.",
        url_publica=url_publica
        or os.getenv("AGENT_URL")
        or "http://127.0.0.1:8000",
    )


def _cargar_respuestas(ruta: str | None) -> dict[str, dict] | None:
    if not ruta:
        return None
    contenido = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if not isinstance(contenido, dict):
        raise ValueError("El archivo de respuestas debe ser un objeto JSON por skill.")
    return contenido


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Levanta un agente A2A falso de GlucoTrazo."
    )
    parser.add_argument("--servicio", required=True, choices=sorted(SKILLS))
    parser.add_argument("--puerto", type=int, default=8001)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument(
        "--token",
        default=os.getenv("GLUCOTRAZO_FAKE_TOKEN", TOKEN_POR_DEFECTO),
        help="Token Bearer aceptado (por defecto token-dev).",
    )
    parser.add_argument(
        "--respuestas",
        default=None,
        help="Archivo JSON opcional {skill: respuesta} para sobreescribir ejemplos.",
    )
    args = parser.parse_args(argv)

    import uvicorn  # import local: solo se necesita para desarrollo

    url = os.getenv("AGENT_URL") or f"http://{args.host}:{args.puerto}"
    app = crear_agente_falso(
        args.servicio,
        _cargar_respuestas(args.respuestas),
        args.token,
        url_publica=url,
    )
    print(
        f"Agente falso '{args.servicio}' en {url} "
        f"(Agent Card: {url}/.well-known/agent-card.json, token: {args.token})"
    )
    uvicorn.run(app, host=args.host, port=args.puerto, log_level="info")


if __name__ == "__main__":
    main()
