"""Tipos compartidos por varias rutas."""

from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints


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

Disciplina = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=50)
]