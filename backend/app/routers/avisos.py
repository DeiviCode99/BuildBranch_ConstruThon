"""Avisos dentro de la plataforma.

Rutas de la guía:
- GET /avisos
- POST /avisos/leer
"""

from fastapi import APIRouter

router = APIRouter(tags=["avisos"])
