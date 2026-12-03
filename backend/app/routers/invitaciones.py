"""Invitaciones con código de un solo uso (vence en 7 días).

Rutas de la guía:
- POST /proyectos/{id}/invitaciones
- POST /invitaciones/{codigo}/aceptar
"""

from fastapi import APIRouter

router = APIRouter(tags=["invitaciones"])
