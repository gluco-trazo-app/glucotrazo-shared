"""Tests del contrato Pydantic: un caso válido y uno inválido por modelo."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from glucotrazo_shared.contracts.a2a import RespuestaA2A, SolicitudA2A
from glucotrazo_shared.contracts.modelos import (
    Alimento,
    ComidaGuardada,
    DiaDetalle,
    EntradaMensaje,
    ErrorInfo,
    GuardarComida,
    GuardarMedicion,
    GuardarResumen,
    Historial,
    Indicadores,
    MedicionGlucosa,
    MedicionGuardada,
    Prediccion,
    PreguntaFaltante,
    RegistroComida,
    RegistroGuardado,
    RespuestaUsuario,
    ResumenDia,
    SolicitudPrediccion,
    SolicitudResumen,
)

ZONA = ZoneInfo("America/Santiago")
AVISO = (
    "GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo "
    "habitual, consulten a su equipo de salud."
)


def alimento(**cambios) -> dict:
    datos = {
        "nombre": "pan",
        "porcion": "medio pan",
        "carbohidratos_g": 15.0,
        "confianza": "alta",
    }
    datos.update(cambios)
    return datos


def comida(**cambios) -> dict:
    datos = {
        "momento": "once",
        "hora": "18:30",
        "alimentos": [alimento(), alimento(nombre="torta", carbohidratos_g=30.0)],
        "carbohidratos_total_g": 45.0,
    }
    datos.update(cambios)
    return datos


def medicion(**cambios) -> dict:
    datos = {
        "valor_mg_dl": 182,
        "hora": "22:30",
        "momento": "antes_de_dormir",
        "valido": True,
        "motivo_rechazo": None,
        "alerta": None,
    }
    datos.update(cambios)
    return datos


def resumen(**cambios) -> dict:
    datos = {
        "fecha": "2026-11-28",
        "valor_mg_dl": 182,
        "meta_mg_dl": 150,
        "diferencia": 32,
        "comidas_destacadas": ["once con torta"],
        "datos_faltantes": [],
        "asociaciones": ["La torta coincidió con la glucosa alta."],
        "aviso_medico": AVISO,
    }
    datos.update(cambios)
    return datos


def dia(**cambios) -> dict:
    datos = {
        "fecha": "2026-11-28",
        "comidas": [comida() | {"id": "c-1", "fecha": "2026-11-28"}],
        "mediciones": [medicion() | {"id": "m-1", "fecha": "2026-11-28"}],
        "resumen": resumen(),
    }
    datos.update(cambios)
    return datos


def historial(**cambios) -> dict:
    datos = {
        "usuario_id": "usr_001",
        "meta_mg_dl": 150,
        "desde": "2026-11-22",
        "hasta": "2026-11-28",
        "dias": [dia()],
    }
    datos.update(cambios)
    return datos


def test_modelo_base_prohibe_extra_y_recorta_espacios() -> None:
    entrada = EntradaMensaje(
        trace_id="t",
        usuario_id="u",
        texto="  once con pan  ",
        origen="texto",
        fecha_hora=datetime(2026, 11, 28, 18, 30, tzinfo=ZONA),
    )
    assert entrada.texto == "once con pan"
    with pytest.raises(ValidationError):
        EntradaMensaje(
            trace_id="t",
            usuario_id="u",
            texto="x",
            origen="texto",
            fecha_hora=datetime(2026, 11, 28, 18, 30, tzinfo=ZONA),
            extra="no permitido",
        )


def test_entrada_mensaje() -> None:
    assert EntradaMensaje(
        trace_id="t",
        usuario_id="u",
        texto="once",
        origen="audio",
        fecha_hora=datetime(2026, 11, 28, 18, 30, tzinfo=ZONA),
    ).origen == "audio"
    with pytest.raises(ValidationError):
        EntradaMensaje(
            trace_id="t",
            usuario_id="u",
            texto="once",
            origen="texto",
            fecha_hora=datetime(2026, 11, 28, 18, 30),
        )
    with pytest.raises(ValidationError):
        EntradaMensaje(
            trace_id="t",
            usuario_id="u",
            texto="",
            origen="texto",
            fecha_hora=datetime(2026, 11, 28, 18, 30, tzinfo=ZONA),
        )


def test_alimento() -> None:
    assert Alimento(**alimento()).carbohidratos_g == 15.0
    with pytest.raises(ValidationError):
        Alimento(**alimento(carbohidratos_g=501))
    with pytest.raises(ValidationError):
        Alimento(**alimento(carbohidratos_g=-1))


def test_registro_comida() -> None:
    assert RegistroComida(**comida()).carbohidratos_total_g == 45.0
    with pytest.raises(ValidationError):
        RegistroComida(**comida(carbohidratos_total_g=99.0))
    with pytest.raises(ValidationError):
        RegistroComida(**comida(alimentos=[]))
    with pytest.raises(ValidationError):
        RegistroComida(**comida(hora="24:00"))


def test_medicion_glucosa() -> None:
    assert MedicionGlucosa(**medicion()).valor_mg_dl == 182
    assert MedicionGlucosa(**medicion(valido=False, valor_mg_dl=None, motivo_rechazo="ilegible"))
    with pytest.raises(ValidationError):
        MedicionGlucosa(**medicion(valido=False, motivo_rechazo=None))
    with pytest.raises(ValidationError):
        MedicionGlucosa(**medicion(valor_mg_dl=19))
    with pytest.raises(ValidationError):
        MedicionGlucosa(**medicion(valor_mg_dl=601))
    with pytest.raises(ValidationError):
        MedicionGlucosa(**medicion(motivo_rechazo="no debería estar"))


def test_resumen_dia() -> None:
    assert ResumenDia(**resumen()).diferencia == 32
    with pytest.raises(ValidationError):
        ResumenDia(**resumen(diferencia=31))
    with pytest.raises(ValidationError):
        ResumenDia(**resumen(valor_mg_dl=None, diferencia=0))
    assert ResumenDia(**resumen(valor_mg_dl=None, diferencia=None)).valor_mg_dl is None


def test_pregunta_faltante() -> None:
    assert PreguntaFaltante(pregunta="¿Qué comiste?", dato_faltante="alimentos")
    with pytest.raises(ValidationError):
        PreguntaFaltante(pregunta="¿Qué comiste?")


def test_indicadores() -> None:
    datos = {
        "desde": "2026-11-22",
        "hasta": "2026-11-28",
        "promedio": 158.5,
        "maximo": 182,
        "pct_bajo_meta": 42.9,
        "dias_seguidos_sobre_meta": 2,
        "carbohidratos_por_momento": {"once": 47.0},
        "alimentos_dias_altos": ["torta"],
        "alimentos_dias_bajos": ["ensalada"],
        "constancia_pct": 85.7,
    }
    assert Indicadores(**datos).constancia_pct == 85.7
    with pytest.raises(ValidationError):
        Indicadores(**(datos | {"constancia_pct": 120}))
    with pytest.raises(ValidationError):
        Indicadores(**(datos | {"hasta": "2026-11-01"}))


def test_error_info() -> None:
    assert ErrorInfo(codigo="TIMEOUT", mensaje="sin respuesta").codigo == "TIMEOUT"
    with pytest.raises(ValidationError):
        ErrorInfo(codigo="OTRO", mensaje="x")


def test_respuesta_usuario() -> None:
    assert RespuestaUsuario(texto="ok", tipo="respuesta").registro_id is None
    with pytest.raises(ValidationError):
        RespuestaUsuario(texto="ok", tipo="otro")


def test_solicitud_resumen() -> None:
    assert SolicitudResumen(usuario_id="u", fecha=date(2026, 11, 28)).fecha == date(2026, 11, 28)
    with pytest.raises(ValidationError):
        SolicitudResumen(usuario_id="u", fecha="28-11-2026")


def test_guardar_comida() -> None:
    assert GuardarComida(
        usuario_id="u", trace_id="t", fecha="2026-11-28", origen="texto", registro=comida()
    ).registro.momento == "once"
    with pytest.raises(ValidationError):
        GuardarComida(
            usuario_id="u", trace_id="t", fecha="2026-11-28", origen="telegram", registro=comida()
        )


def test_guardar_medicion() -> None:
    assert GuardarMedicion(
        usuario_id="u", trace_id="t", fecha="2026-11-28", origen="audio", medicion=medicion()
    ).medicion.valido
    with pytest.raises(ValidationError):
        GuardarMedicion(
            usuario_id="u",
            trace_id="t",
            fecha="2026-11-28",
            origen="audio",
            medicion=medicion(valido=False, motivo_rechazo=None),
        )


def test_guardar_resumen() -> None:
    assert GuardarResumen(usuario_id="u", trace_id="t", resumen=resumen()).resumen.diferencia == 32
    with pytest.raises(ValidationError):
        GuardarResumen(usuario_id="u", trace_id="t", resumen=resumen(diferencia=0))


def test_registro_guardado() -> None:
    assert RegistroGuardado(id="abc").id == "abc"
    with pytest.raises(ValidationError):
        RegistroGuardado()


def test_comida_guardada() -> None:
    assert ComidaGuardada(**(comida() | {"id": "c-1", "fecha": "2026-11-28"})).id == "c-1"
    with pytest.raises(ValidationError):
        ComidaGuardada(**(comida() | {"fecha": "2026-11-28"}))
    with pytest.raises(ValidationError):
        ComidaGuardada(
            **(comida(carbohidratos_total_g=100.0) | {"id": "c-1", "fecha": "2026-11-28"})
        )


def test_medicion_guardada() -> None:
    assert MedicionGuardada(**(medicion() | {"id": "m-1", "fecha": "2026-11-28"})).fecha == date(
        2026, 11, 28
    )
    with pytest.raises(ValidationError):
        MedicionGuardada(**(medicion() | {"id": "m-1"}))


def test_dia_detalle() -> None:
    assert len(DiaDetalle(**dia()).comidas) == 1
    with pytest.raises(ValidationError):
        DiaDetalle(**(dia() | {"resumen": {"fecha": "2026-11-28"}}))


def test_historial() -> None:
    assert Historial(**historial()).meta_mg_dl == 150
    with pytest.raises(ValidationError):
        Historial(**(historial() | {"dias": "no es lista"}))
    with pytest.raises(ValidationError):
        Historial(**(historial() | {"meta_mg_dl": "ciento cincuenta"}))


def test_solicitud_prediccion() -> None:
    assert SolicitudPrediccion(
        historial=historial(), fecha_objetivo="2026-11-29"
    ).fecha_objetivo == date(2026, 11, 29)
    with pytest.raises(ValidationError):
        SolicitudPrediccion(historial=historial(), fecha_objetivo="mañana")


def test_prediccion() -> None:
    datos = {
        "disponible": True,
        "faltan_dias": 0,
        "rango_min": 150,
        "rango_max": 190,
        "prob_superar_meta": 0.62,
        "mae_modelo": 18.4,
        "mae_linea_base": 24.1,
        "aviso_medico": AVISO,
    }
    assert Prediccion(**datos).prob_superar_meta == 0.62
    with pytest.raises(ValidationError):
        Prediccion(**(datos | {"prob_superar_meta": 1.5}))
    with pytest.raises(ValidationError):
        Prediccion(**(datos | {"faltan_dias": -1}))


def test_solicitud_a2a() -> None:
    assert SolicitudA2A(skill="comidas.interpretar_comida", usuario_id="u", trace_id="t", input={})
    with pytest.raises(ValidationError):
        SolicitudA2A(skill="x", usuario_id="u", trace_id="t", input=["no", "dict"])


def test_respuesta_a2a_coherencia() -> None:
    ok = RespuestaA2A(ok=True, data={"x": 1})
    assert ok.error is None
    with pytest.raises(ValidationError):
        RespuestaA2A(ok=True, data={"x": 1}, error=ErrorInfo(codigo="INTERNO", mensaje="x"))
    with pytest.raises(ValidationError):
        RespuestaA2A(ok=True)
    with pytest.raises(ValidationError):
        RespuestaA2A(ok=False)
    with pytest.raises(ValidationError):
        RespuestaA2A(ok=False, data={"x": 1}, error=ErrorInfo(codigo="INTERNO", mensaje="x"))


def test_respuesta_a2a_helpers() -> None:
    salida = RespuestaUsuario(texto="hola", tipo="respuesta")
    exito = RespuestaA2A.exito(salida)
    assert exito.ok is True
    assert exito.data == {"texto": "hola", "tipo": "respuesta", "registro_id": None}

    fallo = RespuestaA2A.fallo("TIMEOUT", "sin respuesta")
    assert fallo.ok is False
    assert fallo.error is not None
    assert fallo.error.codigo == "TIMEOUT"
