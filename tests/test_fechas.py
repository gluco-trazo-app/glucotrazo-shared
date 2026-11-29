"""Tests de fechas, momentos y zona horaria de Santiago."""

from __future__ import annotations

from datetime import UTC, date, datetime

from glucotrazo_shared.fechas import (
    ZONA,
    a_local,
    ahora,
    fecha_de_registro,
    hora_hhmm,
    momento_comida,
    momento_glucosa,
)


def _dt(hora: int, minuto: int = 0, dia: int = 28) -> datetime:
    return datetime(2026, 11, dia, hora, minuto, tzinfo=ZONA)


def test_zona_es_santiago() -> None:
    assert str(ZONA) == "America/Santiago"


def test_momento_comida() -> None:
    assert momento_comida(_dt(18, 30)) == "once"
    assert momento_comida(_dt(7, 0)) == "desayuno"
    assert momento_comida(_dt(10, 59)) == "desayuno"
    assert momento_comida(_dt(11, 0)) == "almuerzo"
    assert momento_comida(_dt(15, 59)) == "almuerzo"
    assert momento_comida(_dt(16, 0)) == "once"
    assert momento_comida(_dt(19, 59)) == "once"
    assert momento_comida(_dt(20, 0)) == "cena"
    assert momento_comida(_dt(23, 59)) == "cena"
    assert momento_comida(_dt(0, 0)) == "otro"
    assert momento_comida(_dt(4, 59)) == "otro"


def test_momento_glucosa() -> None:
    assert momento_glucosa(_dt(22, 45)) == "antes_de_dormir"
    assert momento_glucosa(_dt(7, 0)) == "ayunas"
    assert momento_glucosa(_dt(20, 0)) == "antes_de_dormir"
    assert momento_glucosa(_dt(3, 59)) == "antes_de_dormir"
    assert momento_glucosa(_dt(4, 0)) == "otro"
    assert momento_glucosa(_dt(12, 0)) == "otro"


def test_fecha_de_registro_parte_el_dia_a_las_04() -> None:
    assert fecha_de_registro(_dt(3, 59, dia=29)) == date(2026, 11, 28)
    assert fecha_de_registro(_dt(0, 30, dia=29)) == date(2026, 11, 28)
    assert fecha_de_registro(_dt(4, 0, dia=29)) == date(2026, 11, 29)
    assert fecha_de_registro(_dt(23, 0, dia=28)) == date(2026, 11, 28)


def test_a_local_convierte_desde_utc() -> None:
    utc = datetime(2026, 11, 29, 1, 30, tzinfo=UTC)
    local = a_local(utc)
    assert hora_hhmm(utc) == "22:30"
    assert local.date() == date(2026, 11, 28)
    assert fecha_de_registro(utc) == date(2026, 11, 28)


def test_a_local_interpreta_naive_como_santiago() -> None:
    naive = datetime(2026, 11, 28, 18, 30)
    assert a_local(naive).tzinfo is ZONA
    assert hora_hhmm(naive) == "18:30"


def test_ahora_es_aware_y_local() -> None:
    instante = ahora()
    assert instante.tzinfo is not None
    assert instante.utcoffset() is not None
    assert instante.astimezone(ZONA) == instante
