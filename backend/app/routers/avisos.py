"""Avisos dentro de la plataforma (la campana).

La API usa la clave de servicio, que se salta la RLS: por eso CADA consulta filtra
por el usuario de la sesión. Sin ese filtro, cualquiera vería los avisos de todos.
"""

from fastapi import APIRouter

from app.auth import UsuarioActual
from app.db import Db
from app.schemas.consultas import Aviso, AvisosLeer, AvisosMarcados

router = APIRouter(tags=["avisos"])

LIMITE_AVISOS = 50


@router.get("/avisos", response_model=list[Aviso])
def mis_avisos(usuario: UsuarioActual, db: Db, solo_no_leidos: bool = False) -> list[Aviso]:
    consulta = db.table("avisos").select("*").eq("usuario_id", str(usuario.id))
    if solo_no_leidos:
        consulta = consulta.eq("leido", False)
    return consulta.order("creado_en", desc=True).limit(LIMITE_AVISOS).execute().data


@router.post("/avisos/leer", response_model=AvisosMarcados)
def marcar_leidos(datos: AvisosLeer, usuario: UsuarioActual, db: Db) -> AvisosMarcados:
    consulta = (
        db.table("avisos")
        .update({"leido": True})
        .eq("usuario_id", str(usuario.id))
        .eq("leido", False)
    )
    if datos.ids:
        consulta = consulta.in_("id", [str(i) for i in datos.ids])
    return AvisosMarcados(marcados=len(consulta.execute().data))
