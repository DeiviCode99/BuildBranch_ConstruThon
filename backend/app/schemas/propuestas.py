"""Datos de propuestas y revisiones."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

Titulo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Mensaje = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class EstadoPropuesta(StrEnum):
    """Los mismos valores del enum estado_propuesta de la base de datos."""

    ABIERTA = "abierta"
    AJUSTES = "ajustes"
    APROBADA = "aprobada"
    RECHAZADA = "rechazada"


class Revision(BaseModel):
    id: UUID
    proyecto_id: UUID
    propuesta_id: UUID | None
    numero: int
    archivo_ruta: str
    mensaje: str | None
    subida_por: UUID
    estado: str
    error: str | None
    creado_en: datetime


class Propuesta(BaseModel):
    id: UUID
    proyecto_id: UUID
    numero: int
    titulo: str
    autor_id: UUID
    disciplina: str
    base_version_id: UUID
    estado: str
    desactualizada: bool
    creado_en: datetime
    actualizado_en: datetime


class PropuestaCreada(BaseModel):
    propuesta: Propuesta
    revision: Revision
