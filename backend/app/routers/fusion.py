"""Conflictos de una propuesta con la versión principal y cómo resolverlos."""

from uuid import UUID

from fastapi import APIRouter

from app.auth import EsMiembroDePropuesta
from app.db import Db
from app.schemas.fusion import EstadoFusion, ResolucionCrear, VistaPrevia
from app.servicios import fusion

router = APIRouter(tags=["fusion"])


@router.get("/propuestas/{propuesta_id}/fusion", response_model=EstadoFusion)
def ver_fusion(propuesta_id: UUID, miembro: EsMiembroDePropuesta, db: Db) -> EstadoFusion:
    """Qué cambió cada lado, qué está en conflicto y qué se ha elegido."""
    return fusion.estado(db, miembro, propuesta_id)


@router.put("/propuestas/{propuesta_id}/fusion/resoluciones", response_model=EstadoFusion)
def resolver_conflicto(
    propuesta_id: UUID, datos: ResolucionCrear, miembro: EsMiembroDePropuesta, db: Db
) -> EstadoFusion:
    """Elige con qué versión quedarse. Propietario, o un coordinador que no sea el autor."""
    fusion.resolver(db, miembro, propuesta_id, datos)
    return fusion.estado(db, miembro, propuesta_id)


@router.post("/propuestas/{propuesta_id}/fusion/vista-previa", response_model=VistaPrevia)
def previsualizar(propuesta_id: UUID, miembro: EsMiembroDePropuesta, db: Db) -> VistaPrevia:
    return fusion.vista_previa(db, miembro, propuesta_id)
