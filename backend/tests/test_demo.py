"""Siembra de la demo para el jurado: cuentas de prueba y proyecto de ejemplo.

Se puede correr varias veces sin duplicar nada (idempotente).
"""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.servicios.demo import CUENTAS, NOMBRE_PROYECTO, sembrar
from tests.conftest import BaseFalsa, respuesta

CLAVE = "Jurado-2026!"


class AdminFalso:
    """Imita db.auth.admin: usuarios de Supabase Auth."""

    def __init__(self, existentes: dict[str, str] | None = None):
        self.usuarios = dict(existentes or {})  # correo -> id
        self.creados: list[dict] = []
        self.actualizados: list[tuple[str, dict]] = []

    def list_users(self, page=None, per_page=None):
        return [SimpleNamespace(email=c, id=i) for c, i in self.usuarios.items()]

    def create_user(self, atributos):
        nuevo = str(uuid4())
        self.usuarios[atributos["email"]] = nuevo
        self.creados.append(atributos)
        return SimpleNamespace(user=SimpleNamespace(id=nuevo))

    def update_user_by_id(self, uid, atributos):
        self.actualizados.append((uid, atributos))
        return SimpleNamespace(user=SimpleNamespace(id=uid))


def base_con(admin: AdminFalso, proyecto_existente: bool = False) -> BaseFalsa:
    proyecto = {"id": str(uuid4()), "nombre": NOMBRE_PROYECTO}
    base = BaseFalsa(
        {
            ("proyectos", "select"): respuesta([proyecto] if proyecto_existente else []),
            ("rpc:crear_proyecto", "rpc"): respuesta(proyecto),
        }
    )
    base.auth = SimpleNamespace(admin=admin)
    return base


def test_crea_las_cuentas_confirmadas_y_el_proyecto():
    admin = AdminFalso()
    base = base_con(admin)
    resultado = sembrar(base, CLAVE, dominio="demo.co")
    assert {c["email"] for c in admin.creados} == {f"{c.alias}@demo.co" for c in CUENTAS}
    assert all(c["email_confirm"] and c["password"] == CLAVE for c in admin.creados)
    assert len(base.llamadas_a("rpc:crear_proyecto", "rpc")) == 1
    assert set(resultado["cuentas"]) == {f"{c.alias}@demo.co" for c in CUENTAS}


def test_agrega_a_los_demas_con_su_rol_y_disciplina():
    base = base_con(AdminFalso())
    sembrar(base, CLAVE, dominio="demo.co")
    (insercion,) = base.llamadas_a("miembros", "upsert")
    filas = insercion.pasos[0][1][0]
    roles = sorted((f["rol"], f["disciplina"]) for f in filas)
    assert roles == [
        ("colaborador", "arquitectura"),
        ("colaborador", "hidrosanitarias"),
        ("coordinador", "coordinacion"),
    ]


def test_correrlo_de_nuevo_no_duplica_cuentas_ni_proyecto():
    existentes = {f"{c.alias}@demo.co": str(uuid4()) for c in CUENTAS}
    admin = AdminFalso(existentes)
    base = base_con(admin, proyecto_existente=True)
    sembrar(base, CLAVE, dominio="demo.co")
    assert admin.creados == []
    assert base.llamadas_a("rpc:crear_proyecto", "rpc") == []
    # Se restablece la clave, para que el jurado siempre entre con la publicada
    assert {uid for uid, _ in admin.actualizados} == set(existentes.values())


def test_rechaza_una_clave_debil():
    with pytest.raises(ValueError):
        sembrar(base_con(AdminFalso()), "123", dominio="demo.co")
