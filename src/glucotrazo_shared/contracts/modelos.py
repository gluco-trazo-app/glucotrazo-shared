"""Modelos de contrato de GlucoTrazo.

Todos los modelos heredan de :class:`ModeloBase`, que prohíbe campos extra y
recorta espacios de los strings. Las fechas de calendario usan ``date`` y los
instantes usan ``datetime`` con zona horaria obligatoria.

Contrato estable v0.1.0: solo se permiten cambios aditivos (campos opcionales y
modelos nuevos) publicados con un tag nuevo.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

HORA_PATRON = r"^([01]\d|2[0-3]):[0-5]\d$"
"""Hora local en formato ``HH:MM`` (24 horas)."""

CodigoError = Literal[
    "NO_AUTORIZADO",
    "PROHIBIDO",
    "ENTRADA_INVALIDA",
    "INYECCION_DETECTADA",
    "SKILL_DESCONOCIDA",
    "SALIDA_INVALIDA",
    "DEPENDENCIA_CAIDA",
    "TIMEOUT",
    "NO_VINCULADO",
    "LIMITE_EXCEDIDO",
    "INTERNO",
]


class ModeloBase(BaseModel):
    """Base común: sin campos extra, strings recortados y validación estricta."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EntradaMensaje(ModeloBase):
    """Mensaje recibido desde Telegram (texto o audio transcrito)."""

    trace_id: str
    usuario_id: str
    texto: str = Field(min_length=1, max_length=1000)
    origen: Literal["texto", "audio"]
    fecha_hora: datetime

    @field_validator("fecha_hora")
    @classmethod
    def _fecha_con_zona(cls, valor: datetime) -> datetime:
        if valor.tzinfo is None or valor.utcoffset() is None:
            raise ValueError("fecha_hora debe incluir zona horaria")
        return valor


class Alimento(ModeloBase):
    """Alimento detectado en una comida."""

    nombre: str
    porcion: str
    carbohidratos_g: float = Field(ge=0, le=500)
    confianza: Literal["alta", "media", "baja"]


class RegistroComida(ModeloBase):
    """Comida interpretada, lista para guardarse."""

    momento: Literal["desayuno", "almuerzo", "once", "cena", "otro"]
    hora: str = Field(pattern=HORA_PATRON)
    alimentos: list[Alimento] = Field(min_length=1)
    carbohidratos_total_g: float = Field(ge=0)

    @model_validator(mode="after")
    def _total_coherente(self) -> RegistroComida:
        suma = sum(alimento.carbohidratos_g for alimento in self.alimentos)
        if abs(suma - self.carbohidratos_total_g) > 0.5:
            raise ValueError(
                "carbohidratos_total_g debe coincidir con la suma de los alimentos "
                f"(suma={suma}, total={self.carbohidratos_total_g}, tolerancia=0.5)"
            )
        return self


class MedicionGlucosa(ModeloBase):
    """Medición nocturna de glucosa en mg/dL."""

    valor_mg_dl: int | None
    hora: str = Field(pattern=HORA_PATRON)
    momento: Literal["ayunas", "antes_de_dormir", "otro"]
    valido: bool
    motivo_rechazo: str | None
    alerta: str | None = None

    @model_validator(mode="after")
    def _coherencia(self) -> MedicionGlucosa:
        if not self.valido:
            if not self.motivo_rechazo:
                raise ValueError("motivo_rechazo es obligatorio cuando valido es False")
            return self
        if self.valor_mg_dl is None:
            raise ValueError("valor_mg_dl es obligatorio cuando valido es True")
        if not 20 <= self.valor_mg_dl <= 600:
            raise ValueError("valor_mg_dl debe estar entre 20 y 600 cuando valido es True")
        if self.motivo_rechazo is not None:
            raise ValueError("motivo_rechazo debe ser None cuando valido es True")
        return self


class ResumenDia(ModeloBase):
    """Resumen diario generado por el agente analista."""

    fecha: date
    valor_mg_dl: int | None
    meta_mg_dl: int
    diferencia: int | None
    comidas_destacadas: list[str]
    datos_faltantes: list[str]
    asociaciones: list[str]
    aviso_medico: str

    @model_validator(mode="after")
    def _diferencia_coherente(self) -> ResumenDia:
        if self.valor_mg_dl is None:
            if self.diferencia is not None:
                raise ValueError("diferencia debe ser None cuando valor_mg_dl es None")
            return self
        esperada = self.valor_mg_dl - self.meta_mg_dl
        if self.diferencia is None:
            raise ValueError("diferencia es obligatoria cuando valor_mg_dl está presente")
        if self.diferencia != esperada:
            raise ValueError(
                f"diferencia debe ser valor_mg_dl - meta_mg_dl ({esperada}), "
                f"no {self.diferencia}"
            )
        return self


class PreguntaFaltante(ModeloBase):
    """El agente necesita un dato adicional para completar la interpretación."""

    pregunta: str
    dato_faltante: str


class Indicadores(ModeloBase):
    """Indicadores agregados de un período."""

    desde: date
    hasta: date
    promedio: float | None
    maximo: int | None
    pct_bajo_meta: float | None = Field(default=None, ge=0, le=100)
    dias_seguidos_sobre_meta: int = Field(ge=0)
    carbohidratos_por_momento: dict[str, float]
    alimentos_dias_altos: list[str]
    alimentos_dias_bajos: list[str]
    constancia_pct: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def _periodo_coherente(self) -> Indicadores:
        if self.hasta < self.desde:
            raise ValueError("hasta no puede ser anterior a desde")
        return self


class ErrorInfo(ModeloBase):
    """Error de contrato, seguro para devolverse al usuario."""

    codigo: CodigoError
    mensaje: str


class RespuestaUsuario(ModeloBase):
    """Respuesta final que se envía a la persona por Telegram."""

    texto: str
    tipo: Literal[
        "registro_comida",
        "registro_glucosa",
        "resumen",
        "respuesta",
        "pregunta_faltante",
        "rechazo",
        "error",
    ]
    registro_id: str | None = None


class SolicitudResumen(ModeloBase):
    """Entrada de la skill ``analista.resumen_dia``."""

    usuario_id: str
    fecha: date


class GuardarComida(ModeloBase):
    """Solicitud de guardado de una comida en la API."""

    usuario_id: str
    trace_id: str
    fecha: date
    origen: Literal["texto", "audio"]
    registro: RegistroComida


class GuardarMedicion(ModeloBase):
    """Solicitud de guardado de una medición en la API."""

    usuario_id: str
    trace_id: str
    fecha: date
    origen: Literal["texto", "audio"]
    medicion: MedicionGlucosa


class GuardarResumen(ModeloBase):
    """Solicitud de guardado del resumen diario en la API."""

    usuario_id: str
    trace_id: str
    resumen: ResumenDia


class RegistroGuardado(ModeloBase):
    """Identificador devuelto por la API al guardar."""

    id: str


class ComidaGuardada(RegistroComida):
    """Comida persistida, con id y fecha de registro."""

    id: str
    fecha: date


class MedicionGuardada(MedicionGlucosa):
    """Medición persistida, con id y fecha de registro."""

    id: str
    fecha: date


class DiaDetalle(ModeloBase):
    """Detalle de un día del historial."""

    fecha: date
    comidas: list[ComidaGuardada]
    mediciones: list[MedicionGuardada]
    resumen: ResumenDia | None


class Historial(ModeloBase):
    """Historial de un usuario para análisis y predicción."""

    usuario_id: str
    meta_mg_dl: int
    desde: date
    hasta: date
    dias: list[DiaDetalle]


class SolicitudPrediccion(ModeloBase):
    """Entrada de la predicción experimental."""

    historial: Historial
    fecha_objetivo: date


class Prediccion(ModeloBase):
    """Predicción experimental; siempre incluye aviso médico."""

    disponible: bool
    faltan_dias: int = Field(ge=0)
    rango_min: int | None
    rango_max: int | None
    prob_superar_meta: float | None = Field(default=None, ge=0, le=1)
    mae_modelo: float | None
    mae_linea_base: float | None
    aviso_medico: str
