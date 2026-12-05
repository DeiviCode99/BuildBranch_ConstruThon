"""Correo saliente: hoy, el de las invitaciones a un proyecto.

Se envía por SMTP (con Gmail, usando una contraseña de aplicación). Si no hay
usuario o clave configurados, el envío falla con CorreoNoConfigurado y la API
lo explica: la invitación se crea igual y el enlace se puede copiar.
"""

import smtplib
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
from typing import Annotated, Protocol

from fastapi import Depends

from app.config import Settings, get_settings

ESPERA_SEGUNDOS = 15

ROL_LEGIBLE = {
    "coordinador": "coordinador",
    "colaborador": "colaborador",
    "lector": "lector (solo consulta)",
}


class CorreoNoConfigurado(Exception):
    """El servidor no tiene usuario o clave de correo."""

    def __str__(self) -> str:
        return "El envío de correos no está configurado en el servidor"


class CorreoNoEnviado(Exception):
    """El servidor de correo rechazó el envío o no respondió."""


@dataclass(frozen=True)
class Mensaje:
    para: str
    asunto: str
    texto: str
    html: str


class Cartero(Protocol):
    def enviar(self, mensaje: Mensaje) -> None: ...


def _una_linea(texto: str) -> str:
    return " ".join(texto.split())


def mensaje_de_invitacion(
    *, para: str, enlace: str, proyecto: str, invita: str, rol: str, vence_en: datetime
) -> Mensaje:
    proyecto, invita = _una_linea(proyecto), _una_linea(invita)
    rol = ROL_LEGIBLE.get(rol, rol)
    vence = vence_en.strftime("%d/%m/%Y")
    texto = (
        f"Hola,\n\n"
        f"{invita} te invitó a unirte al proyecto «{proyecto}» en BuildBranch como {rol}.\n\n"
        f"Acepta la invitación con este enlace (vence el {vence}):\n{enlace}\n\n"
        f"Entra o crea tu cuenta con este mismo correo ({para}); con otro correo "
        f"la invitación no se puede aceptar.\n\n"
        f"BuildBranch"
    )
    html = f"""\
<div style="font-family: Inter, Arial, sans-serif; color: #1b1b1c; max-width: 520px">
  <p>Hola,</p>
  <p><strong>{escape(invita)}</strong> te invitó a unirte al proyecto
     <strong>«{escape(proyecto)}»</strong> en BuildBranch como {escape(rol)}.</p>
  <p><a href="{escape(enlace, quote=True)}"
        style="display: inline-block; padding: 12px 20px; border-radius: 10px;
               background: #780026; color: #ffffff; font-weight: 600; text-decoration: none">
     Aceptar la invitación</a></p>
  <p style="color: #594143; font-size: 14px">El enlace vence el {vence}. Entra o crea tu cuenta
     con este mismo correo ({escape(para)}); con otro correo la invitación no se puede aceptar.</p>
  <p style="color: #594143; font-size: 13px">Si el botón no funciona, copia este enlace:<br>
     {escape(enlace)}</p>
</div>"""
    asunto = f"{invita} te invitó a «{proyecto}» en BuildBranch"
    return Mensaje(para=para, asunto=asunto, texto=texto, html=html)


class CarteroSmtp:
    def __init__(self, ajustes: Settings):
        self.ajustes = ajustes

    @property
    def configurado(self) -> bool:
        return bool(self.ajustes.smtp_usuario and self.ajustes.smtp_clave)

    def enviar(self, mensaje: Mensaje) -> None:
        if not self.configurado:
            raise CorreoNoConfigurado()
        a = self.ajustes
        correo = EmailMessage()
        correo["From"] = formataddr((a.correo_remitente, a.smtp_usuario))
        correo["To"] = mensaje.para
        correo["Subject"] = mensaje.asunto
        correo.set_content(mensaje.texto)
        correo.add_alternative(mensaje.html, subtype="html")
        try:
            with smtplib.SMTP(a.smtp_host, a.smtp_puerto, timeout=ESPERA_SEGUNDOS) as servidor:
                servidor.starttls()
                # Google muestra la contraseña de aplicación en grupos con espacios
                servidor.login(a.smtp_usuario, a.smtp_clave.replace(" ", ""))
                servidor.send_message(correo)
        except smtplib.SMTPAuthenticationError as error:
            raise CorreoNoEnviado(
                "El servidor de correo rechazó el usuario o la clave (SMTP_USUARIO, SMTP_CLAVE)"
            ) from error
        except (smtplib.SMTPException, OSError) as error:
            raise CorreoNoEnviado(
                f"No se pudo conectar con el servidor de correo: {error}"
            ) from error


def get_cartero() -> Cartero:
    return CarteroSmtp(get_settings())


CarteroDep = Annotated[Cartero, Depends(get_cartero)]
