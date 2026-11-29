"""Sobre A2A propio de GlucoTrazo.

El protocolo viaja en una única ``DataPart`` con el JSON de :class:`SolicitudA2A`
o :class:`RespuestaA2A`. Toda llamada HTTP lleva ``Authorization: Bearer``.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, model_validator

from glucotrazo_shared.contracts.modelos import CodigoError, ErrorInfo, ModeloBase


class SolicitudA2A(ModeloBase):
    """Contenido de la DataPart que envía un agente a otro."""

    skill: str
    usuario_id: str
    trace_id: str
    input: dict[str, Any]


class RespuestaA2A(ModeloBase):
    """Contenido de la DataPart con la que responde un agente."""

    ok: bool
    data: dict[str, Any] | None = None
    error: ErrorInfo | None = None

    @model_validator(mode="after")
    def _coherencia(self) -> RespuestaA2A:
        if self.ok:
            if self.error is not None:
                raise ValueError("ok=True no puede incluir error")
            if self.data is None:
                raise ValueError("ok=True debe incluir data")
        else:
            if self.data is not None:
                raise ValueError("ok=False no puede incluir data")
            if self.error is None:
                raise ValueError("ok=False debe incluir error")
        return self

    @classmethod
    def exito(cls, data: BaseModel | dict[str, Any]) -> RespuestaA2A:
        """Construye una respuesta exitosa serializando el modelo de salida."""
        payload = data.model_dump(mode="json") if isinstance(data, BaseModel) else data
        return cls(ok=True, data=payload)

    @classmethod
    def fallo(cls, codigo: CodigoError, mensaje: str) -> RespuestaA2A:
        """Construye una respuesta de error con código de contrato."""
        return cls(ok=False, error=ErrorInfo(codigo=codigo, mensaje=mensaje))
