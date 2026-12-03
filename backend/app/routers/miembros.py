"""Miembros de un proyecto, con rol y disciplina.

Rutas de la guía:
- GET /proyectos/{id}/miembros
- PATCH /proyectos/{id}/miembros/{usuario}
- DELETE /proyectos/{id}/miembros/{usuario}
"""

from fastapi import APIRouter

router = APIRouter(tags=["miembros"])
