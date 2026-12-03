"""Llamadas a funciones de la base de datos (RPC) con errores traducidos a HTTP.

Convención de las funciones SQL de BuildBranch: cuando una regla de negocio no se
cumple, hacen
    raise exception using errcode = 'P0001', message = '<tipo>', detail = '<texto>';
donde <tipo> es no_encontrado, prohibido o conflicto, y <texto> es lo que verá la persona.
"""

from fastapi import HTTPException, status
from postgrest.exceptions import APIError
from supabase import Client

ESTADO_POR_TIPO = {
    "no_encontrado": status.HTTP_404_NOT_FOUND,
    "prohibido": status.HTTP_403_FORBIDDEN,
    "conflicto": status.HTTP_409_CONFLICT,
}
VIOLACION_UNICA = "23505"


def llamar_funcion(db: Client, nombre: str, parametros: dict):
    try:
        return db.rpc(nombre, parametros).execute().data
    except APIError as error:
        if error.code == "P0001" and error.message in ESTADO_POR_TIPO:
            raise HTTPException(ESTADO_POR_TIPO[error.message], error.details) from error
        if error.code == VIOLACION_UNICA:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Ya existe un registro con esos datos"
            ) from error
        raise
