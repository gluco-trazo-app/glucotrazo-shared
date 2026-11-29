"""Tests de seguridad Bearer."""

from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from glucotrazo_shared.seguridad import (
    bearer_requerido,
    tokens_desde_env,
    verificar_token,
)

TOKEN = "token-secreto"


def test_verificar_token_valido() -> None:
    assert verificar_token(f"Bearer {TOKEN}", [TOKEN]) is True
    assert verificar_token(f"bearer {TOKEN}", [TOKEN]) is True
    assert verificar_token(f"  Bearer   {TOKEN}  ", [TOKEN]) is True


def test_verificar_token_invalido() -> None:
    assert verificar_token(None, [TOKEN]) is False
    assert verificar_token("", [TOKEN]) is False
    assert verificar_token(TOKEN, [TOKEN]) is False
    assert verificar_token("Basic token-secreto", [TOKEN]) is False
    assert verificar_token("Bearer otro", [TOKEN]) is False
    assert verificar_token("Bearer ", [TOKEN]) is False


def test_tokens_vacios_se_ignoran_y_lista_vacia_rechaza() -> None:
    assert verificar_token("Bearer ", ["", "   "]) is False
    assert verificar_token(f"Bearer {TOKEN}", ["", TOKEN]) is True
    assert verificar_token(f"Bearer {TOKEN}", []) is False


def test_bearer_requerido_devuelve_token_y_401_con_www_authenticate() -> None:
    app = FastAPI()

    @app.get("/privado")
    async def privado(token: str = Depends(bearer_requerido([TOKEN]))) -> dict:
        return {"token": token}

    cliente = TestClient(app)
    ok = cliente.get("/privado", headers={"Authorization": f"Bearer {TOKEN}"})
    assert ok.status_code == 200
    assert ok.json() == {"token": TOKEN}

    sin_token = cliente.get("/privado")
    assert sin_token.status_code == 401
    assert sin_token.headers["www-authenticate"] == "Bearer"

    ajeno = cliente.get("/privado", headers={"Authorization": "Bearer ajeno"})
    assert ajeno.status_code == 401


def test_tokens_desde_env(monkeypatch) -> None:
    monkeypatch.setenv("TOKEN_A", " uno ")
    monkeypatch.setenv("TOKEN_B", "")
    monkeypatch.setenv("TOKEN_C", "dos")
    assert tokens_desde_env("TOKEN_A", "TOKEN_B", "TOKEN_C", "NO_EXISTE") == ["uno", "dos"]
    assert tokens_desde_env("NO_EXISTE") == []
