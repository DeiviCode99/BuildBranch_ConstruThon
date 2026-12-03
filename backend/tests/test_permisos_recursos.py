"""Permisos en rutas que no traen proyecto_id: /propuestas/{id} y /revisiones/{id}.

El proyecto se averigua desde el recurso y luego se exige ser miembro.
Si el recurso no existe o la persona no es miembro: 404 en ambos casos.
"""

from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import auth
from app.auth import EsMiembroDePropuesta, EsMiembroDeRevision, Usuario
from app.db import get_db
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, respuesta

app_prueba = FastAPI()


@app_prueba.get("/propuestas/{propuesta_id}")
def ver_propuesta(propuesta_id: UUID, miembro: EsMiembroDePropuesta) -> dict:
    return {"proyecto_id": str(miembro.proyecto_id), "rol": miembro.rol}


@app_prueba.get("/revisiones/{revision_id}")
def ver_revision(revision_id: UUID, miembro: EsMiembroDeRevision) -> dict:
    return {"proyecto_id": str(miembro.proyecto_id), "rol": miembro.rol}


def cliente(base: BaseFalsa) -> TestClient:
    app_prueba.dependency_overrides[get_db] = lambda: base
    app_prueba.dependency_overrides[auth.usuario_actual] = lambda: Usuario(id=USUARIO_ID)
    return TestClient(app_prueba)


def test_miembro_de_propuesta_resuelve_el_proyecto_y_el_rol():
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta([{"proyecto_id": str(PROYECTO_ID)}]),
            ("miembros", "select"): respuesta([{"rol": "lector", "disciplina": "x"}]),
        }
    )
    r = cliente(base).get(f"/propuestas/{uuid4()}")
    assert r.status_code == 200
    assert r.json() == {"proyecto_id": str(PROYECTO_ID), "rol": "lector"}


def test_propuesta_inexistente_es_404():
    base = BaseFalsa({("propuestas", "select"): respuesta([])})
    assert cliente(base).get(f"/propuestas/{uuid4()}").status_code == 404


def test_propuesta_de_un_proyecto_ajeno_es_404():
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta([{"proyecto_id": str(PROYECTO_ID)}]),
            ("miembros", "select"): respuesta([]),
        }
    )
    assert cliente(base).get(f"/propuestas/{uuid4()}").status_code == 404


def test_miembro_de_revision_resuelve_el_proyecto():
    base = BaseFalsa(
        {
            ("revisiones", "select"): respuesta([{"proyecto_id": str(PROYECTO_ID)}]),
            ("miembros", "select"): respuesta([{"rol": "colaborador", "disciplina": "x"}]),
        }
    )
    assert cliente(base).get(f"/revisiones/{uuid4()}").json()["rol"] == "colaborador"


def test_revision_de_un_proyecto_ajeno_es_404():
    base = BaseFalsa(
        {
            ("revisiones", "select"): respuesta([{"proyecto_id": str(PROYECTO_ID)}]),
            ("miembros", "select"): respuesta([]),
        }
    )
    assert cliente(base).get(f"/revisiones/{uuid4()}").status_code == 404
