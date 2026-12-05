"""Punto de entrada de la API de BuildBranch.

Correr en local (desde backend/):  uvicorn app.main:app --reload
Documentación interactiva:         http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import (
    asistente,
    avisos,
    choques,
    comentarios,
    cuenta,
    fusion,
    invitaciones,
    miembros,
    propuestas,
    proyectos,
    versiones,
)

settings = get_settings()

app = FastAPI(
    title="BuildBranch API",
    description="Git para modelos BIM: propuestas, diff de IFC, choques y aprobaciones.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.lista_cors,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["sistema"])
def health() -> dict[str, str]:
    return {"estado": "ok"}


for modulo in (
    proyectos,
    miembros,
    invitaciones,
    versiones,
    propuestas,
    fusion,
    choques,
    comentarios,
    avisos,
    asistente,
    cuenta,
):
    app.include_router(modulo.router)
