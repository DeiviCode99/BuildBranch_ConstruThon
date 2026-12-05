"""Asistente del proyecto y su historial privado."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.asistente import claude, gemini, historial
from app.asistente.herramientas import ConsultasAsistente
from app.auth import EsMiembro
from app.config import Settings, get_settings
from app.db import Db
from app.schemas.asistente import MensajeAsistente, PreguntaAsistente, RespuestaAsistente

router = APIRouter(tags=["asistente"])


@router.get("/proyectos/{proyecto_id}/asistente", response_model=list[MensajeAsistente])
def listar_historial(
    proyecto_id: UUID,
    miembro: EsMiembro,
    db: Db,
    limite: Annotated[int, Query(ge=1, le=100)] = 40,
) -> list[MensajeAsistente]:
    return historial.leer_historial(db, miembro, limite)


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
    contexto = historial.leer_historial(db, miembro, historial.LIMITE_CONTEXTO)
    if contexto and contexto[0].rol == "asistente":
        contexto = contexto[1:]
    try:
        respuesta = proveedor.responder(
            settings, ConsultasAsistente(db, miembro), pregunta.mensaje, contexto
        )
    except gemini.CuotaGemini:
        raise HTTPException(429, "Gemini alcanzó su cuota. Intenta más tarde.") from None
    except gemini.GeminiNoDisponible:
        raise HTTPException(
            503, "Gemini está temporalmente ocupado. Vuelve a enviar tu mensaje."
        ) from None
    except gemini.ErrorGemini:
        raise HTTPException(502, "Gemini no pudo responder en este momento") from None
    except claude.ErrorClaude:
        raise HTTPException(502, "Claude no pudo responder en este momento") from None
    historial.guardar_turno(db, miembro, pregunta.mensaje, respuesta)
    return respuesta
