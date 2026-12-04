"""Pruebas de sesión (usuario_actual) y permisos (requiere_rol), sin Supabase real.

- Los tokens se firman aquí con una clave de prueba ES256, como los firma Supabase.
- El cliente de claves públicas (JWKS) se reemplaza para que devuelva esa clave.
- miembro_actual se reemplaza para no consultar la base de datos.
"""

import time
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import auth
from app.auth import EsAdministrador, EsMiembro, EsPropietario
from app.config import Settings, get_settings
from app.main import app
from app.schemas.comunes import Miembro, Rol

CLAVE_PRIVADA = ec.generate_private_key(ec.SECP256R1())
OTRA_CLAVE_PRIVADA = ec.generate_private_key(ec.SECP256R1())
USUARIO_ID = uuid4()
PROYECTO_ID = uuid4()


def crear_token(
    clave=CLAVE_PRIVADA,
    algoritmo: str = "ES256",
    sub: str | None = str(USUARIO_ID),
    aud: str = "authenticated",
    vence_en: int = 3600,
    emitido_en: int | None = None,
) -> str:
    datos = {"aud": aud, "exp": int(time.time()) + vence_en, "email": "ana@demo.co"}
    if sub is not None:
        datos["sub"] = sub
    if emitido_en is not None:
        datos["iat"] = int(time.time()) + emitido_en
    return jwt.encode(datos, clave, algorithm=algoritmo, headers={"kid": "clave-prueba"})


class ClaveFalsa:
    key = CLAVE_PRIVADA.public_key()


class JwksFalso:
    """Imita a PyJWKClient: siempre entrega la clave pública de prueba."""

    def get_signing_key_from_jwt(self, token: str) -> ClaveFalsa:
        return ClaveFalsa()


class JwksCaido:
    """Imita a Supabase sin responder."""

    def get_signing_key_from_jwt(self, token: str):
        raise jwt.PyJWKClientConnectionError("sin conexión")


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(auth, "_cliente_jwks", lambda url: JwksFalso())
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="https://prueba.supabase.co", _env_file=None
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def con_token(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --------------------------------------------------------------------------
# usuario_actual (a través de GET /yo)
# --------------------------------------------------------------------------


def test_sin_token_responde_401(cliente):
    respuesta = cliente.get("/yo")
    assert respuesta.status_code == 401
    assert respuesta.headers["www-authenticate"] == "Bearer"


def test_token_valido_devuelve_al_usuario(cliente):
    respuesta = cliente.get("/yo", headers=con_token(crear_token()))
    assert respuesta.status_code == 200
    assert respuesta.json() == {"id": str(USUARIO_ID), "correo": "ana@demo.co"}


def test_token_recien_emitido_tolere_desfase_pequeno(cliente):
    assert cliente.get("/yo", headers=con_token(crear_token(emitido_en=4))).status_code == 200
    assert cliente.get("/yo", headers=con_token(crear_token(emitido_en=30))).status_code == 401


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("esto-no-es-un-jwt", id="basura"),
        pytest.param(crear_token(vence_en=-10), id="vencido"),
        pytest.param(crear_token(aud="anon"), id="audiencia-incorrecta"),
        pytest.param(crear_token(sub=None), id="sin-sub"),
        pytest.param(crear_token(clave=OTRA_CLAVE_PRIVADA), id="firmado-por-otra-clave"),
        pytest.param(
            crear_token(clave="secreto-de-prueba-de-32-bytes-minimo!", algoritmo="HS256"),
            id="algoritmo-no-permitido",
        ),
    ],
)
def test_token_invalido_responde_401(cliente, token):
    assert cliente.get("/yo", headers=con_token(token)).status_code == 401


def test_supabase_sin_responder_da_503_y_no_401(cliente, monkeypatch):
    monkeypatch.setattr(auth, "_cliente_jwks", lambda url: JwksCaido())
    assert cliente.get("/yo", headers=con_token(crear_token())).status_code == 503


# --------------------------------------------------------------------------
# requiere_rol (con una app de prueba y miembro_actual reemplazado)
# --------------------------------------------------------------------------

app_permisos = FastAPI()


@app_permisos.get("/proyectos/{proyecto_id}/ver")
def ver(proyecto_id: UUID, miembro: EsMiembro) -> dict:
    return {"rol": miembro.rol}


@app_permisos.get("/proyectos/{proyecto_id}/administrar")
def administrar(proyecto_id: UUID, miembro: EsAdministrador) -> dict:
    return {"rol": miembro.rol}


@app_permisos.get("/proyectos/{proyecto_id}/configurar")
def configurar(proyecto_id: UUID, miembro: EsPropietario) -> dict:
    return {"rol": miembro.rol}


def cliente_con_rol(rol: Rol | None) -> TestClient:
    """rol=None simula a alguien que no es miembro del proyecto."""
    miembro = (
        None
        if rol is None
        else Miembro(
            proyecto_id=PROYECTO_ID, usuario_id=USUARIO_ID, rol=rol, disciplina="coordinacion"
        )
    )
    app_permisos.dependency_overrides[auth.miembro_actual] = lambda: miembro
    return TestClient(app_permisos)


@pytest.fixture(autouse=True)
def limpiar_permisos():
    yield
    app_permisos.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("rol", "ruta", "esperado"),
    [
        # No es miembro: 404 en todo, para no revelar que el proyecto existe
        (None, "ver", 404),
        (None, "administrar", 404),
        # Lector: solo ve
        (Rol.LECTOR, "ver", 200),
        (Rol.LECTOR, "administrar", 403),
        # Colaborador: ve, pero no administra
        (Rol.COLABORADOR, "ver", 200),
        (Rol.COLABORADOR, "administrar", 403),
        # Coordinador: administra, pero no configura el proyecto
        (Rol.COORDINADOR, "administrar", 200),
        (Rol.COORDINADOR, "configurar", 403),
        # Propietario: todo
        (Rol.PROPIETARIO, "administrar", 200),
        (Rol.PROPIETARIO, "configurar", 200),
    ],
)
def test_permisos_por_rol(rol, ruta, esperado):
    respuesta = cliente_con_rol(rol).get(f"/proyectos/{PROYECTO_ID}/{ruta}")
    assert respuesta.status_code == esperado


def test_id_de_proyecto_mal_formado_responde_422():
    respuesta = cliente_con_rol(Rol.PROPIETARIO).get("/proyectos/no-es-un-uuid/ver")
    assert respuesta.status_code == 422
