"""Lo que devuelven las rutas de lectura (pantallas de propuesta, choques, visor y avisos)."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Self
from uuid import UUID

from pydantic import BaseModel, StringConstraints, model_validator

from app.schemas.decisiones import Decision
from app.schemas.propuestas import Mensaje, Propuesta, Revision


class EstadoChoque(StrEnum):
    """Los mismos valores del enum estado_choque de la base de datos."""

    ABIERTO = "abierto"
    POR_AJUSTAR = "por_ajustar"
    CERRADO = "cerrado"


class Cambio(BaseModel):
    global_id: str
    tipo: str  # agregado · modificado · eliminado
    propiedades: dict[str, Any]  # {"antes": {...}, "despues": {...}}


class Choque(BaseModel):
    id: UUID
    revision_a: UUID
    revision_b: UUID
    global_id: str
    severidad: str
    regla: str
    propiedades: dict[str, Any]
    explicacion: str | None
    estado: EstadoChoque
    creado_en: datetime


class PropuestaEnChoque(BaseModel):
    id: UUID
    numero: int
    titulo: str


class RevisionEnChoque(BaseModel):
    id: UUID
    numero: int
    estado: str
    propuesta: PropuestaEnChoque | None = None


class ChoqueConRevisiones(Choque):
    revision_a_detalle: RevisionEnChoque | None = None
    revision_b_detalle: RevisionEnChoque | None = None


class PropuestaDetalle(BaseModel):
    propuesta: Propuesta
    revisiones: list[Revision]  # de la más nueva a la más vieja
    cambios: list[Cambio]  # de la última revisión frente a su base
    choques: list[Choque]  # de la última revisión, sin los cerrados
    decisiones: list[Decision]  # de la más nueva a la más vieja


class Version(BaseModel):
    id: UUID
    numero: int
    revision_id: UUID
    aprobada_por: UUID | None
    aprobada_en: datetime
    propuesta_id: UUID | None = None  # la propuesta que se publicó como esta versión
    restaurada_de: UUID | None = None  # si nació de restaurar otra versión


class RestaurarVersion(BaseModel):
    comentario: Mensaje | None = None  # por qué se vuelve atrás; queda en la actividad


class ModeloRevision(BaseModel):
    revision_id: UUID
    estado: str
    ifc_url: str
    geometria_url: str | None  # solo cuando el motor terminó de procesar
    vence_en_segundos: int


TextoComentario = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class ComentarioCrear(BaseModel):
    propuesta_id: UUID | None = None
    global_id: Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)] | None = None
    texto: TextoComentario
    respuesta_a: UUID | None = None

    @model_validator(mode="after")
    def con_ancla(self) -> Self:
        if not self.propuesta_id and not self.global_id:
            raise ValueError("El comentario va sobre una propuesta o sobre un elemento (global_id)")
        return self


class Comentario(BaseModel):
    id: UUID
    propuesta_id: UUID | None
    global_id: str | None
    autor_id: UUID
    texto: str
    respuesta_a: UUID | None
    creado_en: datetime


class Aviso(BaseModel):
    id: UUID
    proyecto_id: UUID | None
    tipo: str
    titulo: str
    texto: str | None
    enlace: str | None
    leido: bool
    creado_en: datetime


class AvisosLeer(BaseModel):
    ids: list[UUID] | None = None  # sin ids: marca todos


class AvisosMarcados(BaseModel):
    marcados: int
