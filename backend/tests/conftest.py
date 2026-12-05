"""Herramientas compartidas para probar rutas sin Supabase real.

- BaseFalsa imita al cliente de Supabase: acepta cualquier cadena de filtros
  (.select().eq().limit()...) y devuelve la respuesta que el test le preparó.
  Además anota cada llamada para revisar qué se le pidió a la base.
- La fixture `api` arma un TestClient con un usuario y un rol ya resueltos,
  así cada test se concentra en la lógica de la ruta y no en el token.
"""

from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

from app import auth
from app.auth import Usuario
from app.db import get_db
from app.main import app
from app.schemas.comunes import Miembro, Rol
from app.servicios.correo import get_cartero

ACCIONES = ("select", "insert", "update", "upsert", "delete")


def respuesta(data=None, count=None) -> SimpleNamespace:
    return SimpleNamespace(data=data if data is not None else [], count=count)


def error_bd(mensaje: str, detalle: str = "", codigo: str = "P0001") -> APIError:
    """Error como el que devuelve Supabase cuando una función hace RAISE EXCEPTION."""
    return APIError({"message": mensaje, "details": detalle, "code": codigo, "hint": None})


class _Consulta:
    def __init__(self, base: "BaseFalsa", tabla: str):
        self.base, self.tabla, self.accion, self.pasos = base, tabla, None, []

    def __getattr__(self, nombre):
        def paso(*args, **kwargs):
            if nombre in ACCIONES and self.accion is None:
                self.accion = nombre
            self.pasos.append((nombre, args, kwargs))
            return self

        return paso

    def execute(self):
        self.base.llamadas.append(
            SimpleNamespace(tabla=self.tabla, accion=self.accion, pasos=self.pasos)
        )
        clave = (self.tabla, self.accion)
        preparada = self.base.respuestas.get(clave, respuesta())
        # Una lista de respuestas se entrega en orden, una por llamada
        if isinstance(preparada, list):
            preparada = preparada.pop(0) if preparada else respuesta()
        # Una excepción preparada simula un error de la base (por ejemplo, de una función)
        if isinstance(preparada, Exception):
            raise preparada
        return preparada


class _CubetaFalsa:
    """Imita storage.from_(cubeta): anota subidas y borrados en la base falsa."""

    def __init__(self, base: "BaseFalsa", nombre: str):
        self.base, self.nombre = base, nombre

    def upload(self, path, file, file_options=None):
        if self.base.error_al_subir:
            raise self.base.error_al_subir
        self.base.subidos[f"{self.nombre}/{path}"] = file
        self.base.opciones_subida[f"{self.nombre}/{path}"] = file_options or {}
        return SimpleNamespace(path=path)

    def download(self, path):
        return self.base.subidos[f"{self.nombre}/{path}"]

    def remove(self, paths):
        self.base.borrados.extend(f"{self.nombre}/{p}" for p in paths)
        return []

    def create_signed_url(self, path, expires_in, options=None):
        url = f"https://firmado.test/{self.nombre}/{path}?vence={expires_in}"
        return {"signedURL": url, "signedUrl": url}


class _AlmacenFalso:
    def __init__(self, base: "BaseFalsa"):
        self.base = base

    def from_(self, cubeta: str) -> _CubetaFalsa:
        return _CubetaFalsa(self.base, cubeta)


class BaseFalsa:
    def __init__(self, respuestas: dict | None = None):
        self.respuestas = respuestas or {}
        self.llamadas: list[SimpleNamespace] = []
        self.subidos: dict[str, bytes] = {}
        self.opciones_subida: dict[str, dict] = {}
        self.borrados: list[str] = []
        self.error_al_subir: Exception | None = None
        self.storage = _AlmacenFalso(self)

    def table(self, tabla: str) -> _Consulta:
        return _Consulta(self, tabla)

    def rpc(self, funcion: str, parametros: dict) -> _Consulta:
        consulta = _Consulta(self, f"rpc:{funcion}")
        consulta.accion = "rpc"
        consulta.pasos.append(("rpc", (parametros,), {}))
        return consulta

    def llamadas_a(self, tabla: str, accion: str) -> list[SimpleNamespace]:
        return [c for c in self.llamadas if c.tabla == tabla and c.accion == accion]


USUARIO_ID = uuid4()
PROYECTO_ID = uuid4()


class CarteroFalso:
    """Reemplaza al envío por SMTP: anota los correos en vez de mandarlos."""

    def __init__(self):
        self.enviados: list = []
        self.falla: Exception | None = None

    def enviar(self, mensaje) -> None:
        if self.falla:
            raise self.falla
        self.enviados.append(mensaje)


@pytest.fixture
def cartero() -> CarteroFalso:
    return CarteroFalso()


@pytest.fixture
def api(cartero):
    """api(base, rol) -> TestClient con sesión iniciada y ese rol en PROYECTO_ID.

    rol=None simula a alguien que no es miembro (404 en rutas de proyecto, propuesta o revisión).
    """

    def crear(
        base: BaseFalsa,
        rol: Rol | None = Rol.PROPIETARIO,
        usuario_id: UUID = USUARIO_ID,
        disciplina: str = "coordinacion",
    ):
        app.dependency_overrides[get_db] = lambda: base
        # Ningún test manda correos de verdad, aunque el .env tenga SMTP configurado
        app.dependency_overrides[get_cartero] = lambda: cartero
        app.dependency_overrides[auth.usuario_actual] = lambda: Usuario(
            id=usuario_id, correo="ana@demo.co"
        )
        miembro = (
            None
            if rol is None
            else Miembro(
                proyecto_id=PROYECTO_ID, usuario_id=usuario_id, rol=rol, disciplina=disciplina
            )
        )

        def miembro_de_recurso():
            if miembro is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado")
            return miembro

        app.dependency_overrides[auth.miembro_actual] = lambda: miembro
        app.dependency_overrides[auth.miembro_de_propuesta] = miembro_de_recurso
        app.dependency_overrides[auth.miembro_de_revision] = miembro_de_recurso
        return TestClient(app)

    yield crear
    app.dependency_overrides.clear()
