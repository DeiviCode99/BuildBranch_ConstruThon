"""Choques entre propuestas abiertas."""

from uuid import UUID

from fastapi import APIRouter

from app.auth import EsMiembro
from app.db import Db
from app.schemas.consultas import ChoqueConRevisiones, EstadoChoque
from app.servicios import consultas

router = APIRouter(tags=["choques"])


@router.get("/proyectos/{proyecto_id}/choques", response_model=list[ChoqueConRevisiones])
def listar_choques(
    proyecto_id: UUID, miembro: EsMiembro, db: Db, estado: EstadoChoque | None = None
) -> list[ChoqueConRevisiones]:
    return consultas.choques_con_revisiones(db, miembro.proyecto_id, estado)
