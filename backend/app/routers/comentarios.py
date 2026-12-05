"""Comentarios anclados a una propuesta o a un elemento (GlobalId)."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.auth import EsMiembro, PuedeProponer
from app.db import Db
from app.schemas.consultas import Comentario, ComentarioCrear

router = APIRouter(tags=["comentarios"])


@router.post(
    "/proyectos/{proyecto_id}/comentarios",
    response_model=Comentario,
    status_code=status.HTTP_201_CREATED,
)
def comentar(
    proyecto_id: UUID, datos: ComentarioCrear, miembro: PuedeProponer, db: Db
) -> Comentario:
    """Comenta (propietario, coordinador o colaborador; el lector solo lee)."""
    if datos.propuesta_id:
        # La propuesta debe ser de ESTE proyecto: si no, sería comentar en un proyecto ajeno
        es_del_proyecto = (
            db.table("propuestas")
            .select("id")
            .eq("id", str(datos.propuesta_id))
            .eq("proyecto_id", str(proyecto_id))
            .limit(1)
            .execute()
            .data
        )
        if not es_del_proyecto:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Propuesta no encontrada")
    fila = {
        "proyecto_id": str(proyecto_id),
        "propuesta_id": str(datos.propuesta_id) if datos.propuesta_id else None,
        "global_id": datos.global_id or None,
        "autor_id": str(miembro.usuario_id),
        "texto": datos.texto,
        "respuesta_a": str(datos.respuesta_a) if datos.respuesta_a else None,
    }
    return db.table("comentarios").insert(fila).execute().data[0]


@router.get("/proyectos/{proyecto_id}/comentarios", response_model=list[Comentario])
def listar_comentarios(
    proyecto_id: UUID,
    miembro: EsMiembro,
    db: Db,
    propuesta_id: UUID | None = None,
    global_id: str | None = None,
) -> list[Comentario]:
    consulta = db.table("comentarios").select("*").eq("proyecto_id", str(proyecto_id))
    if propuesta_id:
        consulta = consulta.eq("propuesta_id", str(propuesta_id))
    if global_id:
        consulta = consulta.eq("global_id", global_id)
    return consulta.order("creado_en").execute().data
