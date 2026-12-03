"""Versión principal del proyecto (v1, v2...)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Form, UploadFile, status

from app.auth import EsAdministrador
from app.config import get_settings
from app.db import Db
from app.schemas.propuestas import Mensaje, Revision
from app.servicios.archivos import guardar_revision, leer_ifc
from app.servicios.bd import llamar_funcion
from app.servicios.procesamiento import procesar_en_segundo_plano

router = APIRouter(tags=["versiones"])


@router.post(
    "/proyectos/{proyecto_id}/versiones",
    response_model=Revision,
    status_code=status.HTTP_201_CREATED,
)
def subir_version_inicial(
    proyecto_id: UUID,
    archivo: Annotated[UploadFile, File()],
    miembro: EsAdministrador,
    db: Db,
    tareas: BackgroundTasks,
    mensaje: Annotated[Mensaje | None, Form()] = None,
) -> Revision:
    """Sube la v1. Después de la v1, la versión principal solo cambia por aprobación."""
    contenido = leer_ifc(archivo, get_settings().max_ifc_mb)
    revision_id, creada = guardar_revision(
        db,
        proyecto_id,
        contenido,
        lambda revision_id, ruta: llamar_funcion(
            db,
            "registrar_version_inicial",
            {
                "p_proyecto": str(proyecto_id),
                "p_revision": str(revision_id),
                "p_archivo": ruta,
                "p_mensaje": mensaje or None,
                "p_usuario": str(miembro.usuario_id),
            },
        ),
    )
    tareas.add_task(procesar_en_segundo_plano, db, revision_id)
    return Revision.model_validate(creada)
