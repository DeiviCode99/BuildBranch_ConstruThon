"""Datos de la sesión actual."""

from fastapi import APIRouter

from app.auth import Usuario, UsuarioActual

router = APIRouter(tags=["cuenta"])


@router.get("/yo", response_model=Usuario)
def yo(usuario: UsuarioActual) -> Usuario:
    return usuario