"""Procesamiento de una revisión en segundo plano, alrededor del Motor IFC.

La API responde apenas guarda el archivo; esto corre después. Si el motor falla,
la revisión queda en "error" con un mensaje claro y quien la subió recibe un aviso,
en lugar de quedarse "procesando" para siempre.
"""

import logging
import threading
from uuid import UUID

from supabase import Client

from app import motor
from app.config import get_settings

logger = logging.getLogger("buildbranch.procesamiento")

MOTOR_NO_DISPONIBLE = "El procesamiento de IFC todavía no está disponible"

# Leer un IFC usa mucha CPU y memoria: si llegan varios a la vez, los demás esperan turno.
_turnos = threading.BoundedSemaphore(get_settings().motor_simultaneos)


def procesar_en_segundo_plano(db: Client, revision_id: UUID) -> None:
    try:
        with _turnos:
            motor.procesar_revision(str(revision_id), db)
    except NotImplementedError:
        _marcar_error(db, revision_id, MOTOR_NO_DISPONIBLE)
        return
    except Exception as error:
        logger.exception("Falló el procesamiento de la revisión %s", revision_id)
        _marcar_error(db, revision_id, f"No se pudo procesar el IFC: {error}")
        return

    revision = _leer_revision(db, revision_id)
    if revision and revision["estado"] == "procesando":
        db.table("revisiones").update({"estado": "lista"}).eq("id", str(revision_id)).execute()


def _leer_revision(db: Client, revision_id: UUID) -> dict | None:
    respuesta = (
        db.table("revisiones")
        .select("proyecto_id, propuesta_id, numero, subida_por, estado")
        .eq("id", str(revision_id))
        .limit(1)
        .execute()
    )
    return respuesta.data[0] if respuesta.data else None


def _marcar_error(db: Client, revision_id: UUID, mensaje: str) -> None:
    try:
        revision = _leer_revision(db, revision_id)
        db.table("revisiones").update({"estado": "error", "error": mensaje}).eq(
            "id", str(revision_id)
        ).execute()
        if revision:
            enlace = (
                f"/propuestas/{revision['propuesta_id']}"
                if revision["propuesta_id"]
                else f"/proyectos/{revision['proyecto_id']}"
            )
            db.table("avisos").insert(
                {
                    "usuario_id": revision["subida_por"],
                    "proyecto_id": revision["proyecto_id"],
                    "tipo": "revision_error",
                    "titulo": f"No se pudo procesar la revisión {revision['numero']}",
                    "texto": mensaje,
                    "enlace": enlace,
                }
            ).execute()
    except Exception:
        logger.exception("No se pudo registrar el error de la revisión %s", revision_id)
