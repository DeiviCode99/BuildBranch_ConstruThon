"""Decisión del coordinador sobre una propuesta."""

from datetime import datetime
from enum import StrEnum
from typing import Self
from uuid import UUID

from pydantic import BaseModel, model_validator

from app.schemas.propuestas import Mensaje, Propuesta


class TipoDecision(StrEnum):
    """Los mismos valores del enum tipo_decision de la base de datos."""

    APROBACION = "aprobacion"
    AJUSTES = "ajustes"
    RECHAZO = "rechazo"


class DecisionCrear(BaseModel):
    tipo: TipoDecision
    comentario: Mensaje | None = None

    @model_validator(mode="after")
    def comentario_obligatorio(self) -> Self:
        # Regla de rama protegida: pedir ajustes o rechazar exige explicar por qué
        if self.tipo != TipoDecision.APROBACION and not self.comentario:
            raise ValueError("Pedir ajustes o rechazar exige un comentario")
        return self


class Decision(BaseModel):
    id: UUID
    propuesta_id: UUID
    revision_id: UUID
    tipo: TipoDecision
    comentario: str | None
    decidido_por: UUID
    fecha: datetime


class DecisionTomada(BaseModel):
    decision: Decision
    propuesta: Propuesta
    version_nueva: int | None  # número de la nueva versión principal, si se aprobó
