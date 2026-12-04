"""Choques entre propuestas abiertas."""

from uuid import UUID

from fastapi import APIRouter

from app.auth import EsMiembro
from app.db import Db
from app.schemas.consultas import Choque, EstadoChoque
from app.servicios import consultas

router = APIRouter(tags=["choques"])


@router.get("/proyectos/{proyecto_id}/choques", response_model=list[Choque])
def listar_choques(
    proyecto_id: UUID, miembro: EsMiembro, db: Db, estado: EstadoChoque | None = None
) -> list[Choque]:
    return consultas.listar_choques(db, miembro.proyecto_id, estado)
