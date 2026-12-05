"""Versión principal del proyecto (v1, v2...)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile, status

from app.auth import EsAdministrador, EsMiembro, EsMiembroDeRevision
from app.config import get_settings
from app.db import Db
from app.schemas.comunes import Rol
from app.schemas.consultas import ModeloRevision, RestaurarVersion, Version
from app.schemas.propuestas import Mensaje, Revision
from app.servicios import consultas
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
    return consultas.consultar_versiones(db, miembro.proyecto_id)


@router.post(
    "/proyectos/{proyecto_id}/versiones/{version_id}/restaurar",
    response_model=Version,
    status_code=status.HTTP_201_CREATED,
)
def restaurar_version(
    proyecto_id: UUID,
    version_id: UUID,
    miembro: EsAdministrador,
    db: Db,
    datos: RestaurarVersion | None = None,
) -> Version:
    """Vuelve a una versión anterior, como un git revert: no borra nada.

    Crea una versión nueva con el modelo de la elegida y la deja como principal.
    Las propuestas abiertas quedan desactualizadas y sus autores reciben aviso.
    """
    resultado = llamar_funcion(
        db,
        "restaurar_version",
        {
            "p_proyecto": str(proyecto_id),
            "p_version": str(version_id),
            "p_comentario": datos.comentario if datos and datos.comentario else None,
            "p_usuario": str(miembro.usuario_id),
        },
    )
    return Version.model_validate(resultado["version"])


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


@router.post(
    "/revisiones/{revision_id}/procesar",
    response_model=Revision,
    status_code=status.HTTP_202_ACCEPTED,
)
def reprocesar_revision(
    revision_id: UUID, miembro: EsMiembroDeRevision, db: Db, tareas: BackgroundTasks
) -> Revision:
    """Vuelve a pasar el IFC por el motor (por ejemplo, después de un error).

    Pueden hacerlo los administradores del proyecto y quien subió la revisión.
    """
    revision = (
        db.table("revisiones").select("subida_por").eq("id", str(revision_id)).execute().data[0]
    )
    es_administrador = miembro.rol in (Rol.PROPIETARIO, Rol.COORDINADOR)
    if not es_administrador and revision["subida_por"] != str(miembro.usuario_id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Solo un administrador o quien subió la revisión puede reprocesarla",
        )
    # Un solo UPDATE condicionado: si dos personas reprocesan a la vez, solo una gana.
    actualizada = (
        db.table("revisiones")
        .update({"estado": "procesando", "error": None})
        .eq("id", str(revision_id))
        .neq("estado", "procesando")
        .execute()
        .data
    )
    if not actualizada:
        raise HTTPException(status.HTTP_409_CONFLICT, "La revisión ya se está procesando")
    tareas.add_task(procesar_en_segundo_plano, db, revision_id)
    return Revision.model_validate(actualizada[0])
