"""Proyectos: el "repositorio".

Rutas de la guía:
- POST /proyectos
- GET /proyectos
- GET /proyectos/{id}
- PATCH /proyectos/{id}
"""

from fastapi import APIRouter

router = APIRouter(tags=["proyectos"])
