"""Choques entre propuestas abiertas."""

from uuid import UUID

from fastapi import APIRouter

from app.auth import EsMiembro
from app.db import Db
from app.schemas.consultas import Choque, EstadoChoque

router = APIRouter(tags=["choques"])


@router.get("/proyectos/{proyecto_id}/choques", response_model=list[Choque])
def listar_choques(
    proyecto_id: UUID, miembro: EsMiembro, db: Db, estado: EstadoChoque | None = None
) -> list[Choque]:
    consulta = db.table("choques").select("*").eq("proyecto_id", str(proyecto_id))
    if estado:
        consulta = consulta.eq("estado", estado)
    return consulta.order("creado_en", desc=True).execute().data
