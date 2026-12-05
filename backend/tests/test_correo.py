"""El correo de invitación y su envío por SMTP (sin conectarse a ningún servidor)."""

import smtplib
from datetime import UTC, datetime

import pytest

from app.config import Settings
from app.servicios import correo
from app.servicios.correo import (
    CarteroSmtp,
    CorreoNoConfigurado,
    CorreoNoEnviado,
    mensaje_de_invitacion,
)

ENLACE = "https://buildbranch.app/invitaciones/abc123"


def invitacion(**cambios):
    datos = {
        "para": "eli@demo.co",
        "enlace": ENLACE,
        "proyecto": "Torre Norte",
        "invita": "Ana Pérez",
        "rol": "colaborador",
        "vence_en": datetime(2026, 12, 12, 15, 0, tzinfo=UTC),
    }
    return mensaje_de_invitacion(**(datos | cambios))


def test_el_correo_dice_quien_invita_a_que_proyecto_y_trae_el_enlace():
    mensaje = invitacion()
    assert mensaje.para == "eli@demo.co"
    assert mensaje.asunto == "Ana Pérez te invitó a «Torre Norte» en BuildBranch"
    for texto in (mensaje.texto, mensaje.html):
        assert ENLACE in texto
        assert "Torre Norte" in texto and "Ana Pérez" in texto
        assert "12/12/2026" in texto
    assert "eli@demo.co" in mensaje.texto  # debe entrar con ese mismo correo


def test_los_nombres_no_inyectan_html_ni_saltos_de_linea_en_el_asunto():
    mensaje = invitacion(proyecto="<script>x</script>", invita="Ana\nBcc: otro@x.co")
    assert "<script>" not in mensaje.html
    assert "&lt;script&gt;" in mensaje.html
    assert "\n" not in mensaje.asunto


class SmtpFalso:
    """Imita smtplib.SMTP y anota lo que se hizo con él."""

    instancias: list["SmtpFalso"] = []
    falla: Exception | None = None

    def __init__(self, host, puerto, timeout):
        self.host, self.puerto, self.timeout = host, puerto, timeout
        self.pasos: list = []
        SmtpFalso.instancias.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.pasos.append("cerrar")

    def starttls(self):
        self.pasos.append("starttls")

    def login(self, usuario, clave):
        if SmtpFalso.falla:
            raise SmtpFalso.falla
        self.pasos.append(("login", usuario, clave))

    def send_message(self, mensaje):
        self.pasos.append(("enviar", mensaje))


@pytest.fixture
def smtp(monkeypatch):
    SmtpFalso.instancias, SmtpFalso.falla = [], None
    monkeypatch.setattr(correo.smtplib, "SMTP", SmtpFalso)
    return SmtpFalso


def ajustes(**cambios) -> Settings:
    datos = {"smtp_usuario": "buildbranch.demo@gmail.com", "smtp_clave": "abcd efgh ijkl mnop"}
    return Settings(_env_file=None, **(datos | cambios))


def test_sin_usuario_o_clave_el_cartero_no_esta_configurado(smtp):
    cartero = CarteroSmtp(ajustes(smtp_clave=""))
    assert not cartero.configurado
    with pytest.raises(CorreoNoConfigurado):
        cartero.enviar(invitacion())
    assert smtp.instancias == []


def test_envia_por_gmail_con_tls_y_la_clave_sin_espacios(smtp):
    CarteroSmtp(ajustes()).enviar(invitacion())

    (conexion,) = smtp.instancias
    assert (conexion.host, conexion.puerto) == ("smtp.gmail.com", 587)
    assert conexion.pasos[0] == "starttls"
    assert conexion.pasos[1] == ("login", "buildbranch.demo@gmail.com", "abcdefghijklmnop")
    _, enviado = conexion.pasos[2]
    assert enviado["To"] == "eli@demo.co"
    assert enviado["From"] == "BuildBranch <buildbranch.demo@gmail.com>"
    assert enviado["Subject"] == "Ana Pérez te invitó a «Torre Norte» en BuildBranch"
    tipos = {parte.get_content_type() for parte in enviado.walk()}
    assert {"text/plain", "text/html"} <= tipos


@pytest.mark.parametrize(
    "falla",
    [smtplib.SMTPAuthenticationError(535, b"bad credentials"), OSError("sin red")],
)
def test_un_fallo_del_servidor_de_correo_se_explica(smtp, falla):
    smtp.falla = falla
    with pytest.raises(CorreoNoEnviado):
        CarteroSmtp(ajustes()).enviar(invitacion())
