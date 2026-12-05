"""Conflictos entre una propuesta y la versión principal, y las elecciones para resolverlos."""

from enum import StrEnum
from typing import Annotated, Any, Self
from uuid import UUID

from pydantic import BaseModel, StringConstraints, model_validator


class Eleccion(StrEnum):
    PRINCIPAL = "principal"  # quedarse con la versión principal
    RAMA = "rama"  # quedarse con la propuesta
    AMBOS = "ambos"  # falsa colisión: conservar los dos objetos


class ConflictoDetalle(BaseModel):
    clave: str
    tipo: str  # mismo_elemento · eliminado_modificado · colision
    global_id: str
    otro_global_id: str | None
    titulo: str
    explicacion: str
    opciones: list[Eleccion]
    base: dict[str, Any] | None
    principal: dict[str, Any] | None
    rama: dict[str, Any] | None
    penetracion_mm: int | None
    zona: list[float] | None
    eleccion: Eleccion | None = None
    motivo: str | None = None


class CambioResumen(BaseModel):
    global_id: str
    tipo: str
    clases: list[str]
    nombre: str


class EstadoFusion(BaseModel):
    propuesta_id: UUID
    version_principal_id: UUID
    version_principal_numero: int
    base_revision_id: UUID
    principal_revision_id: UUID
    rama_revision_id: UUID
    requiere_fusion: bool  # la principal cambió desde que nació la propuesta
    conflictos: list[ConflictoDetalle]
    pendientes: int
    cambios_rama: list[CambioResumen]
    cambios_principal: list[CambioResumen]
    puede_resolver: bool


class ResolucionCrear(BaseModel):
    clave: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    eleccion: Eleccion
    motivo: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    # Lo que la persona estaba viendo: si cambió entre tanto, la elección no se guarda.
    revision_id: UUID
    version_principal_id: UUID

    @model_validator(mode="after")
    def motivo_obligatorio(self) -> Self:
        if self.eleccion == Eleccion.AMBOS and not self.motivo:
            raise ValueError("Para conservar los dos objetos explica por qué no es una colisión")
        return self


class VistaPrevia(BaseModel):
    ifc_url: str
    geometria_url: str
    vence_en_segundos: int
