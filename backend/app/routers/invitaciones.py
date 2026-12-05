"""Invitaciones con código de un solo uso (vence en 7 días)."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status

from app.auth import EsAdministrador, UsuarioActual
from app.config import get_settings
from app.db import Db
from app.schemas.comunes import Rol
from app.schemas.invitaciones import Invitacion, InvitacionAceptada, InvitacionCrear
from app.servicios.actividad import registrar_actividad
from app.servicios.bd import llamar_funcion

router = APIRouter(tags=["invitaciones"])

# Lo que un coordinador puede ofrecer al invitar (la guía: "solo colaboradores y lectores")
ROLES_QUE_INVITA_EL_COORDINADOR = {Rol.COLABORADOR, Rol.LECTOR}


def _con_enlace(fila: dict) -> Invitacion:
    enlace = f"{get_settings().frontend_url}/invitaciones/{fila['codigo']}"
    return Invitacion(**fila, enlace=enlace)


@router.post(
    "/proyectos/{proyecto_id}/invitaciones",
    response_model=Invitacion,
    status_code=status.HTTP_201_CREATED,
)
def invitar(
    proyecto_id: UUID, datos: InvitacionCrear, miembro: EsAdministrador, db: Db
) -> Invitacion:
    if miembro.rol == Rol.COORDINADOR and datos.rol not in ROLES_QUE_INVITA_EL_COORDINADOR:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Un coordinador solo invita colaboradores y lectores"
        )
    creada = llamar_funcion(
        db,
        "crear_invitacion",
        {
            "p_proyecto": str(proyecto_id),
            "p_correo": datos.correo,
            "p_rol": datos.rol,
            "p_disciplina": datos.disciplina,
            "p_invitado_por": str(miembro.usuario_id),
        },
    )
    return _con_enlace(creada)


@router.get("/proyectos/{proyecto_id}/invitaciones", response_model=list[Invitacion])
def listar_invitaciones_pendientes(
    proyecto_id: UUID, miembro: EsAdministrador, db: Db
) -> list[Invitacion]:
    respuesta = (
        db.table("invitaciones")
        .select("*")
        .eq("proyecto_id", str(proyecto_id))
        .eq("estado", "pendiente")
        .order("creado_en", desc=True)
        .execute()
    )
    ahora = datetime.now(UTC)
    invitaciones = [_con_enlace(fila) for fila in respuesta.data]
    return [i for i in invitaciones if i.vence_en > ahora]


@router.delete(
    "/proyectos/{proyecto_id}/invitaciones/{invitacion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def cancelar_invitacion(
    proyecto_id: UUID, invitacion_id: UUID, miembro: EsAdministrador, db: Db
) -> Response:
    """El enlace deja de servir. Un coordinador solo cancela lo que él podría haber invitado."""
    consulta = (
        db.table("invitaciones")
        .update({"estado": "cancelada"})
        .eq("id", str(invitacion_id))
        .eq("proyecto_id", str(proyecto_id))
        .eq("estado", "pendiente")
    )
    if miembro.rol == Rol.COORDINADOR:
        consulta = consulta.in_("rol", sorted(ROLES_QUE_INVITA_EL_COORDINADOR))
    if not consulta.execute().data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay una invitación pendiente")
    registrar_actividad(
        db,
        proyecto_id,
        miembro.usuario_id,
        "cancelar_invitacion",
        {"invitacion_id": str(invitacion_id)},
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/invitaciones/{codigo}/aceptar", response_model=InvitacionAceptada)
def aceptar_invitacion(codigo: str, usuario: UsuarioActual, db: Db) -> InvitacionAceptada:
    aceptada = llamar_funcion(
        db,
        "aceptar_invitacion",
        {"p_codigo": codigo, "p_usuario": str(usuario.id), "p_correo": usuario.correo},
    )
    return InvitacionAceptada.model_validate(aceptada)
