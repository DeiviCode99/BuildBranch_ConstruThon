"""Datos que entran y salen de las rutas de miembros."""

from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, model_validator

from app.schemas.comunes import Disciplina, Rol


class MiembroDetalle(BaseModel):
    usuario_id: UUID
    nombre: str
    correo: str
    empresa: str | None
    rol: Rol
    disciplina: str
    unido_en: datetime


class MiembroEditar(BaseModel):
    rol: Rol | None = None
    disciplina: Disciplina | None = None

    @model_validator(mode="after")
    def revisar_cambios(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para cambiar")
        for campo in ("rol", "disciplina"):
            if campo in self.model_fields_set and getattr(self, campo) is None:
                raise ValueError(f"{campo} no puede quedar vacío")
        if self.rol == Rol.PROPIETARIO:
            raise ValueError("La propiedad del proyecto no se asigna cambiando el rol")
        return self
