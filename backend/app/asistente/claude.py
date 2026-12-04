"""Resuelve un turno de conversación con Claude y consultas locales de solo lectura."""

import json

import httpx

from app.asistente.herramientas import ConsultasAsistente
from app.asistente.protocolo import (
    HERRAMIENTAS,
    INSTRUCCIONES,
    MAX_RONDAS_HERRAMIENTAS,
    ejecutar,
    registrar_referencias,
    texto_contexto,
)
from app.config import Settings
from app.schemas.asistente import MensajeAsistente, RespuestaAsistente

URL_MENSAJES = "https://api.anthropic.com/v1/messages"


class ErrorClaude(Exception):
    """La API de Claude no pudo completar el turno."""


def responder(
    settings: Settings,
    consultas: ConsultasAsistente,
    pregunta: str,
    historial: list[MensajeAsistente],
) -> RespuestaAsistente:
    mensajes = [
        {
            "role": "user" if mensaje.rol == "usuario" else "assistant",
            "content": texto_contexto(mensaje),
        }
        for mensaje in historial
    ]
    mensajes.append({"role": "user", "content": pregunta})
    referencias = {}
    headers = {"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01"}
    with httpx.Client(headers=headers, timeout=30) as cliente:
        for ronda in range(MAX_RONDAS_HERRAMIENTAS + 1):
            try:
                respuesta = cliente.post(
                    URL_MENSAJES,
                    json={
                        "model": settings.llm_model,
                        "max_tokens": 1200,
                        "system": INSTRUCCIONES,
                        "tools": HERRAMIENTAS,
                        "tool_choice": {
                            "type": "none" if ronda == MAX_RONDAS_HERRAMIENTAS else "auto"
                        },
                        "messages": mensajes,
                    },
                )
                respuesta.raise_for_status()
                cuerpo = respuesta.json()
                bloques = cuerpo["content"]
                motivo = cuerpo["stop_reason"]
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
                raise ErrorClaude from error

            if motivo == "end_turn":
                texto = "\n".join(
                    bloque["text"] for bloque in bloques if bloque["type"] == "text"
                ).strip()
                if texto:
                    return RespuestaAsistente(
                        respuesta=texto, referencias=list(referencias.values())
                    )
                break
            llamadas = [bloque for bloque in bloques if bloque["type"] == "tool_use"]
            if motivo != "tool_use" or not llamadas or ronda == MAX_RONDAS_HERRAMIENTAS:
                break

            resultados = []
            for llamada in llamadas:
                resultado = {"type": "tool_result", "tool_use_id": llamada["id"]}
                try:
                    contenido, tipo, filas = ejecutar(consultas, llamada["name"], llamada["input"])
                except ValueError:
                    resultado.update(content="Herramienta o argumentos inválidos.", is_error=True)
                else:
                    resultado["content"] = json.dumps(contenido, ensure_ascii=False)
                    registrar_referencias(referencias, tipo, filas)
                resultados.append(resultado)

            mensajes.extend(
                [
                    {"role": "assistant", "content": bloques},
                    {"role": "user", "content": resultados},
                ]
            )
    raise ErrorClaude
