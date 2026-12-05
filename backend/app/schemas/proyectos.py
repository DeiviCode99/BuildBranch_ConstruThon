"""Datos que entran y salen de las rutas de proyectos"""

from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, StringConstraints, model_validator

from app.schemas.comunes import Disciplina, Rol

Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Descripcion = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ProyectoCrear(BaseModel):
    nombre: Nombre
    descripcion: Descripcion | None = None
    disciplina: Disciplina = "coordinacion"  # la del propietario dentro de su proyecto


class ProyectoEditar(BaseModel):
    nombre: Nombre | None = None
    descripcion: Descripcion | None = None
    archivado: bool | None = None

    @model_validator(mode="after")
    def revisar_cambios(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para cambiar")
        for campo in ("nombre", "archivado"):
            if campo in self.model_fields_set and getattr(self, campo) is None:
                raise ValueError(f"{campo} no puede quedar vacío")
        return self


class Proyecto(BaseModel):
    id: UUID
    nombre: str
    descripcion: str | None
    propietario_id: UUID
    version_principal_id: UUID | None
    archivado: bool
    creado_en: datetime


class ProyectoConMiRol(Proyecto):
    mi_rol: Rol
    mi_disciplina: str


class ProyectoResumen(ProyectoConMiRol):
    propuestas_abiertas: int
    choques_abiertos: int


class ProyectoEliminado(BaseModel):
    archivos_pendientes: int
