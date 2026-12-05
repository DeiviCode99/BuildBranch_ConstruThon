"""Datos que entran y salen de las rutas de invitaciones."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints, field_validator

from app.schemas.comunes import Disciplina, Rol

Correo = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]


class InvitacionCrear(BaseModel):
    correo: Correo
    rol: Rol
    disciplina: Disciplina
    enviar_correo: bool = True  # además de crear el enlace, mandarlo al correo invitado

    @field_validator("rol")
    @classmethod
    def no_propietario(cls, rol: Rol) -> Rol:
        if rol == Rol.PROPIETARIO:
            raise ValueError("No se puede invitar a alguien como propietario")
        return rol


class Invitacion(BaseModel):
    id: UUID
    correo: str
    rol: Rol
    disciplina: str
    codigo: str
    enlace: str
    vence_en: datetime
    estado: str
    creado_en: datetime
    correo_enviado: bool | None = None  # None: no se intentó enviar
    motivo_correo: str | None = None  # por qué no salió el correo, para mostrarlo


class InvitacionAceptada(BaseModel):
    proyecto_id: UUID
    rol: Rol
    disciplina: str
