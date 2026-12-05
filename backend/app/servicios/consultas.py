"""Consultas de lectura compartidas entre las rutas y el asistente."""

from itertools import batched
from uuid import UUID

from supabase import Client

from app.schemas.consultas import Cambio, Choque, ChoqueConRevisiones, EstadoChoque, Version
from app.schemas.decisiones import Decision
from app.schemas.propuestas import EstadoPropuesta, Propuesta, Revision


def listar_propuestas(
    db: Client,
    proyecto_id: UUID,
    estado: EstadoPropuesta | None = None,
    disciplina: str | None = None,
) -> list[Propuesta]:
    consulta = db.table("propuestas").select("*").eq("proyecto_id", str(proyecto_id))
    if estado:
        consulta = consulta.eq("estado", estado)
    if disciplina:
        consulta = consulta.eq("disciplina", disciplina.strip().lower())
    filas = consulta.order("numero", desc=True).execute().data
    return [Propuesta.model_validate(fila) for fila in filas]


def buscar_propuesta(db: Client, proyecto_id: UUID, propuesta_id: UUID) -> Propuesta | None:
    filas = (
        db.table("propuestas")
        .select("*")
        .eq("proyecto_id", str(proyecto_id))
        .eq("id", str(propuesta_id))
        .limit(1)
        .execute()
        .data
    )
    return Propuesta.model_validate(filas[0]) if filas else None


def listar_revisiones(
    db: Client, proyecto_id: UUID, propuesta_id: UUID, limite: int | None = None
) -> list[Revision]:
    consulta = (
        db.table("revisiones")
        .select("*")
        .eq("proyecto_id", str(proyecto_id))
        .eq("propuesta_id", str(propuesta_id))
        .order("numero", desc=True)
    )
    if limite is not None:
        consulta = consulta.limit(limite)
    return [Revision.model_validate(fila) for fila in consulta.execute().data]


def listar_decisiones(db: Client, propuesta_id: UUID, limite: int | None = None) -> list[Decision]:
    """La propuesta debe haberse verificado en el proyecto antes de consultar sus decisiones."""
    consulta = (
        db.table("decisiones")
        .select("*")
        .eq("propuesta_id", str(propuesta_id))
        .order("fecha", desc=True)
    )
    if limite is not None:
        consulta = consulta.limit(limite)
    return [Decision.model_validate(fila) for fila in consulta.execute().data]


def consultar_versiones(db: Client, proyecto_id: UUID) -> list[Version]:
    filas = (
        db.table("versiones")
        .select("id, numero, revision_id, aprobada_por, aprobada_en, restaurada_de")
        .eq("proyecto_id", str(proyecto_id))
        .order("numero", desc=True)
        .execute()
        .data
    )

    # Una versión salió de la revisión de una propuesta, o de la fusión de una
    origen = {}
    ids = [fila["revision_id"] for fila in filas]
    for lote in batched(ids, 100):
        revisiones = (
            db.table("revisiones")
            .select("id, propuesta_id, fusion_de")
            .in_("id", list(lote))
            .execute()
            .data
        )
        for revision in revisiones:
            origen[revision["id"]] = revision.get("propuesta_id") or revision.get("fusion_de")

    return [
        Version.model_validate({**fila, "propuesta_id": origen.get(fila["revision_id"])})
        for fila in filas
    ]


def listar_choques(
    db: Client, proyecto_id: UUID, estado: EstadoChoque | None = None, limite: int | None = None
) -> list[Choque]:
    consulta = db.table("choques").select("*").eq("proyecto_id", str(proyecto_id))
    if estado:
        consulta = consulta.eq("estado", estado)
    consulta = consulta.order("creado_en", desc=True).order("id", desc=True)
    if limite is not None:
        consulta = consulta.limit(limite)
    return [Choque.model_validate(fila) for fila in consulta.execute().data]


def listar_cambios(db: Client, revision_id: UUID, limite: int | None = None) -> list[Cambio]:
    consulta = db.table("cambios").select("*").eq("revision_id", str(revision_id))
    if limite is not None:
        consulta = consulta.order("id").limit(limite)
    return [Cambio.model_validate(fila) for fila in consulta.execute().data]


def choques_con_revisiones(
    db: Client, proyecto_id: UUID, estado: EstadoChoque | None = None, limite: int | None = None
) -> list[ChoqueConRevisiones]:
    choques = listar_choques(db, proyecto_id, estado, limite)
    proyecto = str(proyecto_id)
    ids = sorted(
        {str(revision) for choque in choques for revision in (choque.revision_a, choque.revision_b)}
    )
    por_id = {}
    # PostgREST envía el filtro en la URL. Acotamos su longitud para proyectos grandes.
    for lote in batched(ids, 100):
        revisiones = (
            db.table("revisiones")
            # revisiones tiene dos llaves hacia propuestas (propuesta_id y fusion_de):
            # hay que nombrar cuál usar o Supabase responde con error de ambigüedad.
            .select(
                "id, numero, estado, "
                "propuestas!revisiones_propuesta_id_fkey(id, numero, titulo, proyecto_id)"
            )
            .eq("proyecto_id", proyecto)
            .in_("id", list(lote))
            .execute()
            .data
        )
        for revision in revisiones:
            propuesta = revision["propuestas"]
            por_id[revision["id"]] = {
                **revision,
                "propuesta": propuesta
                if propuesta and propuesta["proyecto_id"] == proyecto
                else None,
            }
    return [
        ChoqueConRevisiones(
            **choque.model_dump(),
            revision_a_detalle=por_id.get(str(choque.revision_a)),
            revision_b_detalle=por_id.get(str(choque.revision_b)),
        )
        for choque in choques
    ]
