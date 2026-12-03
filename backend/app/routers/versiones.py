"""Versión principal del proyecto (v1, v2...)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Form, UploadFile, status

from app.auth import EsAdministrador, EsMiembro, EsMiembroDeRevision
from app.config import get_settings
from app.db import Db
from app.schemas.consultas import ModeloRevision, Version
from app.schemas.propuestas import Mensaje, Revision
from app.servicios.archivos import CUBETA, guardar_revision, leer_ifc
from app.servicios.bd import llamar_funcion
from app.servicios.procesamiento import procesar_en_segundo_plano

router = APIRouter(tags=["versiones"])

VIGENCIA_ENLACE = 600  # segundos: suficiente para que el visor descargue el modelo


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


@router.get("/proyectos/{proyecto_id}/versiones", response_model=list[Version])
def historial_de_versiones(proyecto_id: UUID, miembro: EsMiembro, db: Db) -> list[Version]:
    return (
        db.table("versiones")
        .select("id, numero, revision_id, aprobada_por, aprobada_en")
        .eq("proyecto_id", str(proyecto_id))
        .order("numero", desc=True)
        .execute()
        .data
    )


@router.get("/revisiones/{revision_id}/modelo", response_model=ModeloRevision)
def modelo_para_el_visor(revision_id: UUID, miembro: EsMiembroDeRevision, db: Db) -> ModeloRevision:
    """Enlaces temporales al IFC y a la geometría.

    El bucket es privado: sin un enlace firmado nadie descarga los modelos.
    """
    revision = (
        db.table("revisiones")
        .select("archivo_ruta, estado")
        .eq("id", str(revision_id))
        .execute()
        .data[0]
    )
    cubeta = db.storage.from_(CUBETA)
    ifc_url = cubeta.create_signed_url(revision["archivo_ruta"], VIGENCIA_ENLACE)["signedURL"]
    geometria_url = None
    if revision["estado"] == "lista":
        ruta_geometria = revision["archivo_ruta"].rsplit("/", 1)[0] + "/geometria.json"
        geometria_url = cubeta.create_signed_url(ruta_geometria, VIGENCIA_ENLACE)["signedURL"]
    return ModeloRevision(
        revision_id=revision_id,
        estado=revision["estado"],
        ifc_url=ifc_url,
        geometria_url=geometria_url,
        vence_en_segundos=VIGENCIA_ENLACE,
    )
