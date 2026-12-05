"""Archivos IFC: validación de lo que se sube y guardado en Storage."""

import logging
from collections.abc import Callable
from itertools import batched
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile, status
from supabase import Client

logger = logging.getLogger("buildbranch.archivos")

CUBETA = "proyectos"
FIRMA_STEP = b"ISO-10303-21"  # todo IFC en texto (STEP) empieza así
ESPACIOS_INICIALES = b"\xef\xbb\xbf \t\r\n"  # BOM de UTF-8 y espacios


def leer_ifc(archivo: UploadFile, max_mb: int) -> bytes:
    """Devuelve el contenido si es un .ifc válido y no supera max_mb."""
    if not (archivo.filename or "").lower().endswith(".ifc"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "El archivo debe ser .ifc")
    limite = max_mb * 1024 * 1024
    contenido = archivo.file.read(limite + 1)  # uno de más para saber si se pasó
    if len(contenido) > limite:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, f"El archivo supera el máximo de {max_mb} MB"
        )
    if not contenido.lstrip(ESPACIOS_INICIALES).startswith(FIRMA_STEP):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "El archivo no es un IFC válido: falta el encabezado ISO-10303-21",
        )
    return contenido


def ruta_ifc(proyecto_id: UUID, revision_id: UUID) -> str:
    return f"{proyecto_id}/revisiones/{revision_id}/original.ifc"


def guardar_revision(
    db: Client,
    proyecto_id: UUID,
    contenido: bytes,
    registrar: Callable[[UUID, str], dict],
) -> tuple[UUID, dict]:
    """Sube el IFC y luego registra la revisión en la base con `registrar(revision_id, ruta)`.

    Se sube primero porque la revisión guarda la ruta del archivo: así nunca queda una
    revisión apuntando a un archivo que no existe. Si el registro falla, se borra el archivo.
    """
    revision_id = uuid4()
    ruta = ruta_ifc(proyecto_id, revision_id)
    db.storage.from_(CUBETA).upload(
        ruta, contenido, {"content-type": "application/x-step", "upsert": "false"}
    )
    try:
        return revision_id, registrar(revision_id, ruta)
    except Exception:
        _borrar_sin_fallar(db, ruta)
        raise


def _borrar_sin_fallar(db: Client, ruta: str) -> None:
    try:
        db.storage.from_(CUBETA).remove([ruta])
    except Exception:  # un archivo huérfano es menos grave que ocultar el error original
        logger.exception("No se pudo borrar el archivo huérfano %s", ruta)


def rutas_archivos_proyecto(db: Client, proyecto_id: UUID) -> list[str]:
    prefijo = f"{proyecto_id}/"
    rutas = set()
    pagina = 200
    desde = 0
    while True:
        filas = (
            db.table("revisiones")
            .select("archivo_ruta")
            .eq("proyecto_id", str(proyecto_id))
            .order("id")
            .range(desde, desde + pagina - 1)
            .execute()
            .data
        )
        for fila in filas:
            ruta = fila["archivo_ruta"]
            if ruta.startswith(prefijo) and ".." not in ruta.split("/"):
                carpeta = ruta.rsplit("/", 1)[0]
                # previa.*: la vista previa de una fusión, si alguien la pidió
                nombres = ("geometria.json", "previa.ifc", "previa.json")
                rutas.update((ruta, *(f"{carpeta}/{nombre}" for nombre in nombres)))
        if len(filas) < pagina:
            return sorted(rutas)
        desde += pagina


def limpiar_archivos_proyecto(db: Client, rutas: list[str]) -> int:
    pendientes = 0
    for lote in batched(rutas, 100):
        try:
            db.storage.from_(CUBETA).remove(list(lote))
        except Exception:
            pendientes += len(lote)
            logger.exception("No se pudo limpiar un lote de archivos del proyecto eliminado")
    return pendientes
