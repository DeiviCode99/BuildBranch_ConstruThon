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
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

from app import auth
from app.auth import Usuario
from app.db import get_db
from app.main import app
from app.schemas.comunes import Miembro, Rol

ACCIONES = ("select", "insert", "update", "delete")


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


class BaseFalsa:
    def __init__(self, respuestas: dict | None = None):
        self.respuestas = respuestas or {}
        self.llamadas: list[SimpleNamespace] = []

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


@pytest.fixture
def api():
    """api(base, rol) -> TestClient con sesión iniciada y ese rol en PROYECTO_ID."""

    def crear(base: BaseFalsa, rol: Rol | None = Rol.PROPIETARIO, usuario_id: UUID = USUARIO_ID):
        app.dependency_overrides[get_db] = lambda: base
        app.dependency_overrides[auth.usuario_actual] = lambda: Usuario(
            id=usuario_id, correo="ana@demo.co"
        )
        app.dependency_overrides[auth.miembro_actual] = lambda: (
            None
            if rol is None
            else Miembro(
                proyecto_id=PROYECTO_ID, usuario_id=usuario_id, rol=rol, disciplina="coordinacion"
            )
        )
        return TestClient(app)

    yield crear
    app.dependency_overrides.clear()
