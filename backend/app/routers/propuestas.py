"""Propuestas ("ramas"), sus revisiones y la decisión del coordinador."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile, status

from app.auth import EsMiembro, EsMiembroDePropuesta, PuedeProponer
from app.config import get_settings
from app.db import Db
from app.schemas.comunes import Rol
from app.schemas.consultas import PropuestaDetalle
from app.schemas.decisiones import DecisionCrear, DecisionTomada
from app.schemas.propuestas import (
    EstadoPropuesta,
    Mensaje,
    Propuesta,
    PropuestaCreada,
    Revision,
    Titulo,
)
from app.servicios.archivos import guardar_revision, leer_ifc
from app.servicios.bd import llamar_funcion
from app.servicios.procesamiento import procesar_en_segundo_plano

router = APIRouter(tags=["propuestas"])

ROLES_QUE_DECIDEN = {Rol.PROPIETARIO, Rol.COORDINADOR}


@router.post(
    "/proyectos/{proyecto_id}/propuestas",
    response_model=PropuestaCreada,
    status_code=status.HTTP_201_CREATED,
)
def crear_propuesta(
    proyecto_id: UUID,
    titulo: Annotated[Titulo, Form()],
    archivo: Annotated[UploadFile, File()],
    miembro: PuedeProponer,
    db: Db,
    tareas: BackgroundTasks,
    mensaje: Annotated[Mensaje | None, Form()] = None,
) -> PropuestaCreada:
    """Crea la propuesta con su primer IFC, a nombre de la disciplina de quien la sube."""
    contenido = leer_ifc(archivo, get_settings().max_ifc_mb)
    revision_id, creada = guardar_revision(
        db,
        proyecto_id,
        contenido,
        lambda revision_id, ruta: llamar_funcion(
            db,
            "crear_propuesta",
            {
                "p_proyecto": str(proyecto_id),
                "p_revision": str(revision_id),
                "p_titulo": titulo,
                "p_mensaje": mensaje or None,
                "p_archivo": ruta,
                "p_autor": str(miembro.usuario_id),
                "p_disciplina": miembro.disciplina,
            },
        ),
    )
    tareas.add_task(procesar_en_segundo_plano, db, revision_id)
    return PropuestaCreada.model_validate(creada)


@router.post(
    "/propuestas/{propuesta_id}/revisiones",
    response_model=Revision,
    status_code=status.HTTP_201_CREATED,
)
def subir_revision(
    propuesta_id: UUID,
    archivo: Annotated[UploadFile, File()],
    miembro: EsMiembroDePropuesta,
    db: Db,
    tareas: BackgroundTasks,
    mensaje: Annotated[Mensaje | None, Form()] = None,
) -> Revision:
    """Sube un IFC corregido a la misma propuesta. Solo el autor (lo verifica la base)."""
    contenido = leer_ifc(archivo, get_settings().max_ifc_mb)
    revision_id, creada = guardar_revision(
        db,
        miembro.proyecto_id,
        contenido,
        lambda revision_id, ruta: llamar_funcion(
            db,
            "agregar_revision",
            {
                "p_propuesta": str(propuesta_id),
                "p_revision": str(revision_id),
                "p_archivo": ruta,
                "p_mensaje": mensaje or None,
                "p_usuario": str(miembro.usuario_id),
            },
        ),
    )
    tareas.add_task(procesar_en_segundo_plano, db, revision_id)
    return Revision.model_validate(creada)


@router.post("/propuestas/{propuesta_id}/decision", response_model=DecisionTomada)
def decidir(
    propuesta_id: UUID, datos: DecisionCrear, miembro: EsMiembroDePropuesta, db: Db
) -> DecisionTomada:
    """Aprueba, pide ajustes o rechaza. Propietario o coordinador; nunca el autor.

    Las reglas que dependen del estado (autor, propuesta abierta, revisión lista,
    desactualizada) las verifica la base dentro de la misma transacción.
    """
    if miembro.rol not in ROLES_QUE_DECIDEN:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Solo el propietario o un coordinador deciden propuestas"
        )
    tomada = llamar_funcion(
        db,
        "decidir_propuesta",
        {
            "p_propuesta": str(propuesta_id),
            "p_tipo": datos.tipo,
            "p_comentario": datos.comentario or None,
            "p_usuario": str(miembro.usuario_id),
        },
    )
    return DecisionTomada.model_validate(tomada)


@router.get("/proyectos/{proyecto_id}/propuestas", response_model=list[Propuesta])
def listar_propuestas(
    proyecto_id: UUID,
    miembro: EsMiembro,
    db: Db,
    estado: EstadoPropuesta | None = None,
    disciplina: str | None = None,
) -> list[Propuesta]:
    consulta = db.table("propuestas").select("*").eq("proyecto_id", str(proyecto_id))
    if estado:
        consulta = consulta.eq("estado", estado)
    if disciplina:
        consulta = consulta.eq("disciplina", disciplina.strip().lower())
    return consulta.order("numero", desc=True).execute().data


@router.get("/propuestas/{propuesta_id}", response_model=PropuestaDetalle)
def ver_propuesta(
    propuesta_id: UUID, miembro: EsMiembroDePropuesta, db: Db
) -> PropuestaDetalle:
    """Todo lo que necesita la pantalla de revisión del coordinador."""
    propuesta = db.table("propuestas").select("*").eq("id", str(propuesta_id)).execute().data[0]
    revisiones = (
        db.table("revisiones")
        .select("*")
        .eq("propuesta_id", str(propuesta_id))
        .order("numero", desc=True)
        .execute()
        .data
    )
    ultima = revisiones[0]["id"]
    cambios = db.table("cambios").select("*").eq("revision_id", ultima).execute().data
    choques = (
        db.table("choques")
        .select("*")
        .or_(f"revision_a.eq.{ultima},revision_b.eq.{ultima}")
        .neq("estado", "cerrado")
        .execute()
        .data
    )
    decisiones = (
        db.table("decisiones")
        .select("*")
        .eq("propuesta_id", str(propuesta_id))
        .order("fecha", desc=True)
        .execute()
        .data
    )
    return PropuestaDetalle(
        propuesta=propuesta,
        revisiones=revisiones,
        cambios=cambios,
        choques=choques,
        decisiones=decisiones,
    )
