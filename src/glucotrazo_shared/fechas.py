"""Fechas, horas y momentos del día en la zona horaria de Santiago."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("America/Santiago")

# Cortes de los momentos de comida (hora local).
DESAYUNO_DESDE = 5
DESAYUNO_HASTA = 10
ALMUERZO_DESDE = 11
ALMUERZO_HASTA = 15
ONCE_DESDE = 16
ONCE_HASTA = 19
CENA_DESDE = 20
CENA_HASTA = 23

# Cortes de los momentos de glucosa (hora local).
AYUNAS_DESDE = 5
AYUNAS_HASTA = 10
ANTES_DE_DORMIR_DESDE = 20
ANTES_DE_DORMIR_HASTA = 3

# Una hora local anterior a este corte pertenece al día de registro anterior.
CORTE_DIA_HORA = 4


def ahora() -> datetime:
    """Instante actual con zona horaria de Santiago."""
    return datetime.now(ZONA)


def a_local(dt: datetime) -> datetime:
    """Convierte a la zona de Santiago.

    Un ``datetime`` sin zona se interpreta como hora local de Santiago.
    """
    if dt.tzinfo is None or dt.utcoffset() is None:
        return dt.replace(tzinfo=ZONA)
    return dt.astimezone(ZONA)


def hora_hhmm(dt: datetime) -> str:
    """Hora local en formato ``HH:MM``."""
    return a_local(dt).strftime("%H:%M")


def momento_comida(dt: datetime) -> str:
    """Clasifica la hora local en desayuno, almuerzo, once, cena u otro."""
    hora = a_local(dt).hour
    if DESAYUNO_DESDE <= hora <= DESAYUNO_HASTA:
        return "desayuno"
    if ALMUERZO_DESDE <= hora <= ALMUERZO_HASTA:
        return "almuerzo"
    if ONCE_DESDE <= hora <= ONCE_HASTA:
        return "once"
    if CENA_DESDE <= hora <= CENA_HASTA:
        return "cena"
    return "otro"


def momento_glucosa(dt: datetime) -> str:
    """Clasifica la hora local en ayunas, antes_de_dormir u otro."""
    hora = a_local(dt).hour
    if AYUNAS_DESDE <= hora <= AYUNAS_HASTA:
        return "ayunas"
    if hora >= ANTES_DE_DORMIR_DESDE or hora <= ANTES_DE_DORMIR_HASTA:
        return "antes_de_dormir"
    return "otro"


def fecha_de_registro(dt: datetime) -> date:
    """Fecha local de registro, con el día partido a las 04:00.

    Una medición a las 00:30 cuenta como la del día anterior ("la de anoche").
    """
    local = a_local(dt)
    if local.hour < CORTE_DIA_HORA:
        return (local - timedelta(days=1)).date()
    return local.date()
