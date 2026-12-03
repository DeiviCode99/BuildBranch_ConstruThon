"""Propuestas ("ramas"), sus revisiones y la decisión del coordinador.

Rutas de la guía:
- POST /proyectos/{id}/propuestas
- POST /propuestas/{id}/revisiones
- GET /propuestas/{id}
- POST /propuestas/{id}/decision
- POST /proyectos/{id}/comentarios
"""

from fastapi import APIRouter

router = APIRouter(tags=["propuestas"])
