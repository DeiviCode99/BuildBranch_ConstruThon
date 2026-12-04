"""Sesión y permisos.

Aquí van las dependencias que usan todas las rutas:
- usuario_actual: lee el token (JWT) de Supabase Auth del encabezado Authorization
  y lo verifica. Sin token o con token inválido -> 401.
- requiere_rol(proyecto_id, roles): busca al usuario en `miembros`.
  No es miembro -> 404 (para no revelar que el proyecto existe).
  Es miembro pero su rol no alcanza -> 403.
"""

from functools import lru_cache
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from supabase import Client

from app.config import Settings, get_settings
from app.db import get_db
from app.schemas.comunes import Miembro, Rol

ALGORITMOS = ["ES256", "RS256"]
DESFASE_RELOJ_SEGUNDOS = 8
bearer = HTTPBearer(auto_error=False)

class Usuario(BaseModel):
    id: UUID
    correo:str | None = None

@lru_cache
def _cliente_jwks(url:str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True)

def verificar_token(token:str, settings:Settings) -> dict:
    clave = _cliente_jwks(settings.jwks_url).get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        clave.key,
        algorithms = ALGORITMOS,
        audience = "authenticated",
        leeway=DESFASE_RELOJ_SEGUNDOS,
        options={"require": ["exp", "sub"]}
    )

def _no_autorizado(detalle:str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detalle, headers={"WWW-Authenticate": "Bearer"}
    )

def usuario_actual(
        credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
        settings: Annotated[Settings, Depends(get_settings)],
) -> Usuario:
    if credenciales is None:
        raise _no_autorizado("Inicie sesión para continuar")
    try:
        datos = verificar_token(credenciales.credentials, settings)
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "No se pudo validar la sesión"
        ) from None
    except jwt.PyJWTError:
        raise _no_autorizado("Sesión inválida o vencida") from None
    return Usuario(id=datos["sub"], correo=datos.get("email"))

UsuarioActual = Annotated[Usuario, Depends(usuario_actual)]

def _buscar_membresia(db: Client, proyecto_id: UUID, usuario_id: UUID) -> Miembro | None:
    respuesta = (
        db.table("miembros")
        .select("rol, disciplina")
        .eq("proyecto_id", str(proyecto_id))
        .eq("usuario_id", str(usuario_id))
        .limit(1)
        .execute()
    )
    if not respuesta.data:
        return None
    return Miembro(proyecto_id=proyecto_id, usuario_id=usuario_id, **respuesta.data[0])


def miembro_actual(
    proyecto_id: UUID,
    usuario: UsuarioActual,
    db: Annotated[Client, Depends(get_db)],
) -> Miembro | None:
    """Rol y disciplina del usuario en el proyecto, o None si no es miembro."""
    return _buscar_membresia(db, proyecto_id, usuario.id)


def requiere_rol(*roles: Rol):
    """Exige ser miembro del proyecto y, si se indican roles, tener uno de ellos.

    No es miembro -> 404 (no revela que el proyecto existe). Rol insuficiente -> 403.
    Sin roles -> basta con ser miembro (incluido el lector).
    """

    def dependencia(
        miembro: Annotated[Miembro | None, Depends(miembro_actual)],
    ) -> Miembro:
        if miembro is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado")
        if roles and miembro.rol not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Tu rol no permite esta acción")
        return miembro

    return dependencia


# Atajos para las rutas (las filas que más se repiten en la matriz de permisos)
EsMiembro = Annotated[Miembro, Depends(requiere_rol())]
EsAdministrador = Annotated[Miembro, Depends(requiere_rol(Rol.PROPIETARIO, Rol.COORDINADOR))]
EsPropietario = Annotated[Miembro, Depends(requiere_rol(Rol.PROPIETARIO))]
PuedeProponer = Annotated[
    Miembro, Depends(requiere_rol(Rol.PROPIETARIO, Rol.COORDINADOR, Rol.COLABORADOR))
]


# --------------------------------------------------------------------------
# Rutas sin proyecto_id en la URL (/propuestas/{id}, /revisiones/{id}):
# el proyecto se averigua desde el recurso. Si el recurso no existe o la
# persona no es miembro, 404 en ambos casos (no se revela qué existe).
# --------------------------------------------------------------------------


def _miembro_por_recurso(
    db: Client, tabla: str, recurso_id: UUID, usuario_id: UUID, no_encontrado: str
) -> Miembro:
    respuesta = (
        db.table(tabla).select("proyecto_id").eq("id", str(recurso_id)).limit(1).execute()
    )
    miembro = (
        _buscar_membresia(db, UUID(respuesta.data[0]["proyecto_id"]), usuario_id)
        if respuesta.data
        else None
    )
    if miembro is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, no_encontrado)
    return miembro


def miembro_de_propuesta(
    propuesta_id: UUID, usuario: UsuarioActual, db: Annotated[Client, Depends(get_db)]
) -> Miembro:
    return _miembro_por_recurso(
        db, "propuestas", propuesta_id, usuario.id, "Propuesta no encontrada"
    )


def miembro_de_revision(
    revision_id: UUID, usuario: UsuarioActual, db: Annotated[Client, Depends(get_db)]
) -> Miembro:
    return _miembro_por_recurso(
        db, "revisiones", revision_id, usuario.id, "Revisión no encontrada"
    )


EsMiembroDePropuesta = Annotated[Miembro, Depends(miembro_de_propuesta)]
EsMiembroDeRevision = Annotated[Miembro, Depends(miembro_de_revision)]
