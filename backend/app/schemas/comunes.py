"""Tipos compartidos por varias rutas."""

from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel


class Rol(StrEnum):
    """Los mismos valores del enum rol_proyecto de la base de datos."""

    PROPIETARIO = "propietario"
    COORDINADOR = "coordinador"
    COLABORADOR = "colaborador"
    LECTOR = "lector"


class Miembro(BaseModel):
    proyecto_id: UUID
    usuario_id: UUID
    rol: Rol
    disciplina: str
