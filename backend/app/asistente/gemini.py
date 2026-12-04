"""Resuelve un turno con Gemini y las consultas de solo lectura de BuildBranch."""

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

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/"
DECLARACIONES = [
    {
        "name": herramienta["name"],
        "description": herramienta["description"],
        "parametersJsonSchema": herramienta["input_schema"],
    }
    for herramienta in HERRAMIENTAS
]


class ErrorGemini(Exception):
    """Gemini no completó el turno."""


class CuotaGemini(ErrorGemini):
    """Gemini devolvió HTTP 429."""


def responder(
    settings: Settings,
    consultas: ConsultasAsistente,
    pregunta: str,
    historial: list[MensajeAsistente],
) -> RespuestaAsistente:
    mensajes = [
        {
            "role": "user" if mensaje.rol == "usuario" else "model",
            "parts": [{"text": texto_contexto(mensaje)}],
        }
        for mensaje in historial
    ]
    mensajes.append({"role": "user", "parts": [{"text": pregunta}]})
    referencias = {}
    url = f"{API_URL}{settings.gemini_model}:generateContent"
    with httpx.Client(headers={"x-goog-api-key": settings.gemini_api_key}, timeout=30) as cliente:
        for ronda in range(MAX_RONDAS_HERRAMIENTAS + 1):
            modo = "NONE" if ronda == MAX_RONDAS_HERRAMIENTAS else "AUTO"
            try:
                respuesta = cliente.post(
                    url,
                    json={
                        "contents": mensajes,
                        "systemInstruction": {"parts": [{"text": INSTRUCCIONES}]},
                        "tools": [{"functionDeclarations": DECLARACIONES}],
                        "toolConfig": {"functionCallingConfig": {"mode": modo}},
                        "generationConfig": {"maxOutputTokens": 1600},
                    },
                )
                if respuesta.status_code == 429:
                    raise CuotaGemini
                respuesta.raise_for_status()
                candidato = respuesta.json()["candidates"][0]
                contenido = candidato["content"]
                partes = contenido["parts"]
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
                raise ErrorGemini from error

            llamadas = [parte["functionCall"] for parte in partes if "functionCall" in parte]
            if not llamadas:
                texto = "\n".join(
                    parte["text"]
                    for parte in partes
                    if "text" in parte and not parte.get("thought")
                ).strip()
                if texto and candidato.get("finishReason") == "STOP":
                    return RespuestaAsistente(
                        respuesta=texto, referencias=list(referencias.values())
                    )
                break
            if modo == "NONE":
                break

            resultados = []
            for llamada in llamadas:
                nombre = llamada["name"]
                resultado = {"name": nombre}
                if llamada.get("id"):
                    resultado["id"] = llamada["id"]
                try:
                    datos, tipo, filas = ejecutar(consultas, nombre, llamada.get("args", {}))
                except ValueError:
                    resultado["response"] = {"error": "Herramienta o argumentos inválidos."}
                else:
                    resultado["response"] = {"output": datos}
                    registrar_referencias(referencias, tipo, filas)
                resultados.append({"functionResponse": resultado})

            # Gemini exige conservar las firmas incluidas en el turno del modelo.
            mensajes.extend([contenido, {"role": "user", "parts": resultados}])
    raise ErrorGemini
