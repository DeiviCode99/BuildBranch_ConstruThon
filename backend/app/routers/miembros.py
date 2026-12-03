"""Miembros de un proyecto, con rol y disciplina."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from supabase import Client

from app.auth import EsMiembro, EsPropietario
from app.db import Db
from app.schemas.comunes import Rol
from app.schemas.miembros import MiembroDetalle, MiembroEditar
from app.servicios.actividad import registrar_actividad

router = APIRouter(tags=["miembros"])

# Orden en que se muestran: primero quien administra
ORDEN_ROL = {Rol.PROPIETARIO: 0, Rol.COORDINADOR: 1, Rol.COLABORADOR: 2, Rol.LECTOR: 3}
COLUMNAS = "usuario_id, rol, disciplina, unido_en, perfiles(nombre, correo, empresa)"


def _a_detalle(fila: dict) -> MiembroDetalle:
    """Junta la fila de miembros con los datos de su perfil."""
    datos = {clave: valor for clave, valor in fila.items() if clave != "perfiles"}
    return MiembroDetalle(**datos, **fila["perfiles"])


def _buscar_miembro(db: Client, proyecto_id: UUID, usuario_id: UUID) -> MiembroDetalle:
    respuesta = (
        db.table("miembros")
        .select(COLUMNAS)
        .eq("proyecto_id", str(proyecto_id))
        .eq("usuario_id", str(usuario_id))
        .limit(1)
        .execute()
    )
    if not respuesta.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Miembro no encontrado")
    return _a_detalle(respuesta.data[0])


@router.get("/proyectos/{proyecto_id}/miembros", response_model=list[MiembroDetalle])
def listar_miembros(proyecto_id: UUID, miembro: EsMiembro, db: Db) -> list[MiembroDetalle]:
    respuesta = db.table("miembros").select(COLUMNAS).eq("proyecto_id", str(proyecto_id)).execute()
    miembros = [_a_detalle(fila) for fila in respuesta.data]
    return sorted(miembros, key=lambda m: (ORDEN_ROL[m.rol], m.nombre.lower()))


@router.patch("/proyectos/{proyecto_id}/miembros/{usuario_id}", response_model=MiembroDetalle)
def editar_miembro(
    proyecto_id: UUID, usuario_id: UUID, datos: MiembroEditar, miembro: EsPropietario, db: Db
) -> MiembroDetalle:
    cambios = datos.model_dump(exclude_unset=True)
    if usuario_id == miembro.usuario_id and "rol" in cambios:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "El propietario no puede cambiar su propio rol: el proyecto quedaría sin dueño",
        )
    antes = _buscar_miembro(db, proyecto_id, usuario_id)

    db.table("miembros").update(cambios).eq("proyecto_id", str(proyecto_id)).eq(
        "usuario_id", str(usuario_id)
    ).execute()
    registrar_actividad(
        db,
        proyecto_id,
        miembro.usuario_id,
        "cambiar_rol" if "rol" in cambios else "cambiar_disciplina",
        {
            "usuario_id": str(usuario_id),
            "antes": {"rol": antes.rol, "disciplina": antes.disciplina},
            "despues": cambios,
        },
    )
    return _buscar_miembro(db, proyecto_id, usuario_id)


@router.delete(
    "/proyectos/{proyecto_id}/miembros/{usuario_id}", status_code=status.HTTP_204_NO_CONTENT
)
def quitar_miembro(
    proyecto_id: UUID, usuario_id: UUID, miembro: EsPropietario, db: Db
) -> Response:
    if usuario_id == miembro.usuario_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "El propietario no puede salir de su proyecto: el proyecto quedaría sin dueño",
        )
    quitado = _buscar_miembro(db, proyecto_id, usuario_id)

    db.table("miembros").delete().eq("proyecto_id", str(proyecto_id)).eq(
        "usuario_id", str(usuario_id)
    ).execute()
    registrar_actividad(
        db,
        proyecto_id,
        miembro.usuario_id,
        "quitar_miembro",
        {"usuario_id": str(usuario_id), "rol": quitado.rol, "disciplina": quitado.disciplina},
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
