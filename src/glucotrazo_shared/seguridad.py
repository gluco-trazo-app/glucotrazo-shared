"""Verificación de tokens Bearer en tiempo constante."""

from __future__ import annotations

import hmac
import os
from collections.abc import Callable, Iterable

from fastapi import Header, HTTPException


def _extraer_token(header_authorization: str | None) -> str | None:
    if not header_authorization:
        return None
    partes = header_authorization.strip().split(None, 1)
    if len(partes) != 2 or partes[0].lower() != "bearer":
        return None
    token = partes[1].strip()
    return token or None


def verificar_token(header_authorization: str | None, tokens_permitidos: list[str]) -> bool:
    """Valida ``Authorization: Bearer <token>`` sin cortocircuitos.

    Ignora los tokens vacíos de la lista; si no queda ninguno, rechaza todo.
    La comparación se hace con ``hmac.compare_digest`` y sin salir antes de
    tiempo, para no filtrar información por tiempos de respuesta.
    """
    token = _extraer_token(header_authorization)
    if token is None:
        return False
    candidatos = [t.strip() for t in tokens_permitidos if t.strip()]
    if not candidatos:
        return False
    token_bytes = token.encode("utf-8")
    valido = False
    for candidato in candidatos:
        valido |= hmac.compare_digest(token_bytes, candidato.encode("utf-8"))
    return valido


def bearer_requerido(tokens_permitidos: Iterable[str]) -> Callable[..., str]:
    """Crea una dependencia de FastAPI que exige un Bearer válido.

    Devuelve el token aceptado para que la API pueda mapearlo a un permiso.
    Si falta el header o el token no está permitido responde ``401`` con
    ``WWW-Authenticate: Bearer``.
    """
    tokens = [token.strip() for token in tokens_permitidos if token.strip()]

    async def dependencia(
        authorization: str | None = Header(default=None, alias="Authorization"),
    ) -> str:
        token = _extraer_token(authorization)
        if token is None or not verificar_token(authorization, tokens):
            raise HTTPException(
                status_code=401,
                detail="No autorizado",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return token

    return dependencia


def tokens_desde_env(*nombres: str) -> list[str]:
    """Lee tokens no vacíos desde las variables de entorno indicadas."""
    vistos: set[str] = set()
    tokens: list[str] = []
    for nombre in nombres:
        valor = os.getenv(nombre, "").strip()
        if valor and valor not in vistos:
            vistos.add(valor)
            tokens.append(valor)
    return tokens
