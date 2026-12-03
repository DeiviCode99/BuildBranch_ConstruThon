"""Cliente de Supabase (Postgres y Storage) para la API.

La API usa la clave de servicio, que se salta la RLS: por eso cada ruta revisa
permisos con app.auth antes de leer o escribir. La RLS protege lo que el frontend
lee directo de Supabase (por ejemplo, los avisos en vivo).
"""
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from supabase import Client, create_client

from app.config import get_settings


@lru_cache
def get_db() -> Client:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise RuntimeError("Falta SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY en backend/.env")
    return create_client(settings.supabase_url, settings.supabase_service_role_key)

Db = Annotated[Client, Depends(get_db)]