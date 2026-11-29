"""Logs JSON de una línea por evento, sin datos personales.

Todas las aplicaciones deben usar :func:`log`; nunca registrar texto de usuario,
nombres, correos, tokens ni valores de glucosa asociados a una persona.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

CLAVES_PROHIBIDAS = frozenset(
    {
        "texto",
        "email",
        "nombre",
        "token",
        "authorization",
        "password",
        "valor_mg_dl",
    }
)

_LOGGER = logging.getLogger("glucotrazo")
_SERVICIO = os.getenv("GLUCOTRAZO_SERVICIO", "glucotrazo")
_NIVEL = os.getenv("LOG_LEVEL", "INFO").upper()
_INSTALADO = False


def _nivel_nombre(nivel: str) -> str:
    nombre = nivel.upper()
    return nombre if isinstance(getattr(logging, nombre, None), int) else "INFO"


def _nivel_numerico(nivel: str) -> int:
    return getattr(logging, _nivel_nombre(nivel), logging.INFO)


class _HandlerJSON(logging.Handler):
    """Escribe el payload como una línea JSON en el stdout actual.

    Se consulta ``sys.stdout`` en cada emisión para que pytest/capsys y los
    redireccionamientos del proceso funcionen sin volver a crear el handler.
    """

    def emit(self, record: logging.LogRecord) -> None:
        payload = getattr(record, "payload", None)
        if payload is None:
            return
        linea = json.dumps(payload, ensure_ascii=False, default=str)
        try:
            sys.stdout.write(linea + "\n")
            sys.stdout.flush()
        except Exception:  # pragma: no cover - stdout roto no debe tumbar la app
            self.handleError(record)


def _instalar_handler() -> None:
    global _INSTALADO
    if _INSTALADO:
        return
    handler = _HandlerJSON()
    handler.setLevel(_nivel_numerico(_NIVEL))
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(_nivel_numerico(_NIVEL))
    _LOGGER.propagate = False
    _INSTALADO = True


def configurar_logs(servicio: str, nivel: str = "INFO") -> None:
    """Configura el servicio y el nivel de los logs JSON.

    Es idempotente: reemplaza los handlers propios para respetar el ``stdout``
    actual del proceso.
    """
    global _SERVICIO, _NIVEL, _INSTALADO
    _SERVICIO = servicio
    _NIVEL = nivel.upper()
    for handler in list(_LOGGER.handlers):
        _LOGGER.removeHandler(handler)
    _INSTALADO = False
    _instalar_handler()


def _limpiar_extra(extra: dict[str, Any]) -> dict[str, Any]:
    limpio: dict[str, Any] = {}
    for clave, valor in extra.items():
        if clave.lower() in CLAVES_PROHIBIDAS:
            continue
        limpio[clave] = valor
    return limpio


def log(
    evento: str,
    *,
    trace_id: str | None = None,
    duracion_ms: float | None = None,
    nivel: str = "INFO",
    **extra: Any,
) -> None:
    """Escribe una línea JSON con el evento.

    Estructura mínima: ``timestamp``, ``servicio``, ``trace_id``, ``evento``,
    ``duracion_ms`` y ``nivel``. Las claves prohibidas de ``extra`` se descartan
    antes de serializar.
    """
    _instalar_handler()
    registro: dict[str, Any] = {
        "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        "servicio": _SERVICIO,
        "trace_id": trace_id,
        "evento": evento,
        "duracion_ms": duracion_ms,
        "nivel": _nivel_nombre(nivel),
    }
    for clave, valor in _limpiar_extra(extra).items():
        registro.setdefault(clave, valor)
    _LOGGER.log(_nivel_numerico(nivel), "", extra={"payload": registro})


@contextmanager
def medir(evento: str, trace_id: str | None = None):
    """Mide la duración del bloque y registra ``evento`` con ``duracion_ms``."""
    inicio = time.perf_counter()
    try:
        yield
    except BaseException:
        log(
            evento,
            trace_id=trace_id,
            duracion_ms=round((time.perf_counter() - inicio) * 1000, 2),
            nivel="ERROR",
        )
        raise
    else:
        log(
            evento,
            trace_id=trace_id,
            duracion_ms=round((time.perf_counter() - inicio) * 1000, 2),
        )
