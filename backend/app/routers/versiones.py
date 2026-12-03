"""Versión principal del proyecto (v1, v2...).

Rutas de la guía:
- POST /proyectos/{id}/versiones  (solo la v1)
- GET /proyectos/{id}/versiones
- GET /revisiones/{id}/modelo  (enlace firmado a la geometría)
"""

from fastapi import APIRouter

router = APIRouter(tags=["versiones"])
