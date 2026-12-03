""" Registro de auditoría: quien hizo qué en cada proyecto. """

from uuid import UUID

from supabase import Client


def registrar_actividad(
        db: Client, proyecto_id: UUID, usuario_id:UUID, accion:str, detalle: dict | None = None
) -> None:
    db.table("actividad").insert(
        {
            "proyecto_id" : str(proyecto_id),
            "usuario_id" : str(usuario_id),
            "accion": accion,
            "detalle" : detalle or {}
        }
    ).execute()