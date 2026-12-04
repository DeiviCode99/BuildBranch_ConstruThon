from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints


class PreguntaAsistente(BaseModel):
    mensaje: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class ReferenciaAsistente(BaseModel):
    tipo: Literal["propuesta", "version", "choque"]
    id: UUID
    numero: int | None = None
    titulo: str


class RespuestaAsistente(BaseModel):
    respuesta: str
    referencias: list[ReferenciaAsistente]


class MensajeAsistente(BaseModel):
    id: UUID
    rol: Literal["usuario", "asistente"]
    texto: str
    creado_en: datetime
    referencias: list[ReferenciaAsistente] = Field(default_factory=list)
