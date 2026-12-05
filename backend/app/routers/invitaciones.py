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
from app.servicios.correo import (
    Cartero,
    CarteroDep,
    CorreoNoConfigurado,
    CorreoNoEnviado,
    mensaje_de_invitacion,
)

router = APIRouter(tags=["invitaciones"])

# Lo que un coordinador puede ofrecer al invitar (la guía: "solo colaboradores y lectores")
ROLES_QUE_INVITA_EL_COORDINADOR = {Rol.COLABORADOR, Rol.LECTOR}


def _con_enlace(fila: dict) -> Invitacion:
    enlace = f"{get_settings().frontend_url}/invitaciones/{fila['codigo']}"
    return Invitacion(**fila, enlace=enlace)


def _nombre(db: Db, tabla: str, id_: UUID, si_falta: str) -> str:
    filas = db.table(tabla).select("nombre").eq("id", str(id_)).limit(1).execute().data
    return filas[0]["nombre"] if filas and filas[0].get("nombre") else si_falta


def _enviar(
    db: Db, cartero: Cartero, invitacion: Invitacion, proyecto_id: UUID, invita: UUID
) -> None:
    """Manda el enlace al correo invitado. Lanza CorreoNoConfigurado o CorreoNoEnviado."""
    cartero.enviar(
        mensaje_de_invitacion(
            para=invitacion.correo,
            enlace=invitacion.enlace,
            proyecto=_nombre(db, "proyectos", proyecto_id, "un proyecto"),
            invita=_nombre(db, "perfiles", invita, "Alguien de tu equipo"),
            rol=invitacion.rol,
            vence_en=invitacion.vence_en,
        )
    )


@router.post(
    "/proyectos/{proyecto_id}/invitaciones",
    response_model=Invitacion,
    status_code=status.HTTP_201_CREATED,
)
def invitar(
    proyecto_id: UUID,
    datos: InvitacionCrear,
    miembro: EsAdministrador,
    db: Db,
    cartero: CarteroDep,
) -> Invitacion:
    """Crea el enlace de invitación y, si se pide (por defecto sí), lo manda por correo.

    Si el correo no sale, la invitación queda creada igual: la respuesta dice por qué
    y el enlace se puede copiar o reenviar después.
    """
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
    invitacion = _con_enlace(creada)
    if not datos.enviar_correo:
        return invitacion
    try:
        _enviar(db, cartero, invitacion, proyecto_id, miembro.usuario_id)
    except (CorreoNoConfigurado, CorreoNoEnviado) as error:
        return invitacion.model_copy(update={"correo_enviado": False, "motivo_correo": str(error)})
    return invitacion.model_copy(update={"correo_enviado": True})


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


@router.post(
    "/proyectos/{proyecto_id}/invitaciones/{invitacion_id}/enviar", response_model=Invitacion
)
def enviar_invitacion(
    proyecto_id: UUID,
    invitacion_id: UUID,
    miembro: EsAdministrador,
    db: Db,
    cartero: CarteroDep,
) -> Invitacion:
    """Manda (o vuelve a mandar) una invitación pendiente al correo invitado."""
    consulta = (
        db.table("invitaciones")
        .select("*")
        .eq("id", str(invitacion_id))
        .eq("proyecto_id", str(proyecto_id))
        .eq("estado", "pendiente")
    )
    if miembro.rol == Rol.COORDINADOR:
        consulta = consulta.in_("rol", sorted(ROLES_QUE_INVITA_EL_COORDINADOR))
    filas = consulta.execute().data
    if not filas:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay una invitación pendiente")
    invitacion = _con_enlace(filas[0])
    if invitacion.vence_en <= datetime.now(UTC):
        raise HTTPException(status.HTTP_409_CONFLICT, "La invitación venció. Crea una nueva.")
    try:
        _enviar(db, cartero, invitacion, proyecto_id, miembro.usuario_id)
    except CorreoNoConfigurado as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error
    except CorreoNoEnviado as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from error
    registrar_actividad(
        db,
        proyecto_id,
        miembro.usuario_id,
        "enviar_invitacion",
        {"invitacion_id": str(invitacion_id), "correo": invitacion.correo},
    )
    return invitacion.model_copy(update={"correo_enviado": True})


@router.post("/invitaciones/{codigo}/aceptar", response_model=InvitacionAceptada)
def aceptar_invitacion(codigo: str, usuario: UsuarioActual, db: Db) -> InvitacionAceptada:
    aceptada = llamar_funcion(
        db,
        "aceptar_invitacion",
        {"p_codigo": codigo, "p_usuario": str(usuario.id), "p_correo": usuario.correo},
    )
    return InvitacionAceptada.model_validate(aceptada)
