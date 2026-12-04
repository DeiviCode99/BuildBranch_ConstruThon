"""Asistente del proyecto (solo herramientas de lectura).

Rutas de la guía:
- POST /proyectos/{id}/asistente
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.asistente import claude, gemini
from app.asistente.herramientas import ConsultasAsistente
from app.auth import EsMiembro
from app.config import Settings, get_settings
from app.db import Db
from app.schemas.asistente import PreguntaAsistente, RespuestaAsistente

router = APIRouter(tags=["asistente"])


@router.post("/proyectos/{proyecto_id}/asistente", response_model=RespuestaAsistente)
def preguntar(
    proyecto_id: UUID,
    pregunta: PreguntaAsistente,
    miembro: EsMiembro,
    db: Db,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RespuestaAsistente:
    usa_gemini = settings.llm_provider == "gemini"
    clave = settings.gemini_api_key if usa_gemini else settings.llm_api_key
    if not clave.strip():
        raise HTTPException(503, "El asistente aún no está configurado")
    proveedor = gemini if usa_gemini else claude
    try:
        return proveedor.responder(settings, ConsultasAsistente(db, miembro), pregunta.mensaje)
    except gemini.CuotaGemini:
        raise HTTPException(429, "Gemini alcanzó su cuota. Intenta más tarde.") from None
    except gemini.ErrorGemini:
        raise HTTPException(502, "Gemini no pudo responder en este momento") from None
    except claude.ErrorClaude:
        raise HTTPException(502, "Claude no pudo responder en este momento") from None
