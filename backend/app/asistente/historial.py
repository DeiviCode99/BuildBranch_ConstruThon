"""Persistencia de la conversación privada del asistente."""

from supabase import Client

from app.asistente.protocolo import limpiar_texto
from app.schemas.asistente import MensajeAsistente, RespuestaAsistente
from app.schemas.comunes import Miembro

LIMITE_CONTEXTO = 12


def leer_historial(db: Client, miembro: Miembro, limite: int) -> list[MensajeAsistente]:
    filas = (
        db.table("mensajes_asistente")
        .select("id, rol, texto, creado_en, herramientas")
        .eq("proyecto_id", str(miembro.proyecto_id))
        .eq("usuario_id", str(miembro.usuario_id))
        .order("creado_en", desc=True)
        .order("rol", desc=True)
        .order("id", desc=True)
        .limit(limite)
        .execute()
        .data
    )
    mensajes = []
    for fila in reversed(filas):
        # Las filas anteriores pueden tener metadatos de herramientas en este campo.
        metadatos = fila["herramientas"]
        referencias = metadatos.get("referencias", []) if isinstance(metadatos, dict) else []
        mensaje = MensajeAsistente(**fila, referencias=referencias)
        if mensaje.rol == "asistente":
            mensaje.texto = limpiar_texto(mensaje.texto)
        mensajes.append(mensaje)
    return mensajes


def guardar_turno(
    db: Client, miembro: Miembro, pregunta: str, respuesta: RespuestaAsistente
) -> None:
    ambito = {"proyecto_id": str(miembro.proyecto_id), "usuario_id": str(miembro.usuario_id)}
    # Una sola inserción conserva el par completo. Ambas filas reciben el mismo now().
    db.table("mensajes_asistente").insert(
        [
            {**ambito, "rol": "usuario", "texto": pregunta, "herramientas": []},
            {
                **ambito,
                "rol": "asistente",
                "texto": respuesta.respuesta,
                "herramientas": {"referencias": respuesta.model_dump(mode="json")["referencias"]},
            },
        ]
    ).execute()
