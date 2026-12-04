from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints


class PreguntaAsistente(BaseModel):
    mensaje: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class ReferenciaAsistente(BaseModel):
    tipo: Literal["propuesta", "version"]
    id: UUID
    numero: int
    titulo: str


class RespuestaAsistente(BaseModel):
    respuesta: str
    referencias: list[ReferenciaAsistente]
