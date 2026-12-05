"""Rutas de miembros (con la base falsa de conftest.py)."""

from uuid import uuid4

import pytest

from app.schemas.comunes import Rol
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, respuesta

BETO_ID = uuid4()
URL = f"/proyectos/{PROYECTO_ID}/miembros"


def fila(usuario_id, nombre, rol, disciplina="coordinacion"):
    return {
        "usuario_id": str(usuario_id),
        "rol": rol,
        "disciplina": disciplina,
        "unido_en": "2026-12-03T10:00:00Z",
        "perfiles": {"nombre": nombre, "correo": f"{nombre.lower()}@demo.co", "empresa": None},
    }


# ------------------------------ GET miembros -------------------------------


def test_listar_miembros_une_el_perfil_y_pone_primero_al_propietario(api):
    base = BaseFalsa(
        {
            ("miembros", "select"): respuesta(
                [
                    fila(uuid4(), "Zoe", "lector"),
                    fila(BETO_ID, "Beto", "colaborador", "hidrosanitarias"),
                    fila(USUARIO_ID, "Ana", "propietario"),
                    fila(uuid4(), "Caro", "colaborador", "electricas"),
                ]
            )
        }
    )
    r = api(base, Rol.LECTOR).get(URL)
    assert r.status_code == 200
    assert [m["nombre"] for m in r.json()] == ["Ana", "Beto", "Caro", "Zoe"]
    assert r.json()[1]["correo"] == "beto@demo.co"


# ----------------------------- PATCH miembro ------------------------------


def test_cambiar_rol_de_un_miembro_lo_registra_con_el_antes_y_despues(api):
    base = BaseFalsa(
        {
            ("miembros", "select"): [
                respuesta([fila(BETO_ID, "Beto", "colaborador", "hidrosanitarias")]),
                respuesta([fila(BETO_ID, "Beto", "coordinador", "hidrosanitarias")]),
            ]
        }
    )
    r = api(base).patch(f"{URL}/{BETO_ID}", json={"rol": "coordinador"})
    assert r.status_code == 200
    assert r.json()["rol"] == "coordinador"
    assert base.llamadas_a("miembros", "update")[0].pasos[0][1][0] == {"rol": "coordinador"}
    detalle = base.llamadas_a("actividad", "insert")[0].pasos[0][1][0]
    assert detalle["accion"] == "cambiar_rol"
    assert detalle["detalle"]["antes"]["rol"] == "colaborador"


def test_el_propietario_puede_cambiar_su_propia_disciplina(api):
    base = BaseFalsa({("miembros", "select"): respuesta([fila(USUARIO_ID, "Ana", "propietario")])})
    r = api(base).patch(f"{URL}/{USUARIO_ID}", json={"disciplina": "Arquitectura"})
    assert r.status_code == 200
    assert base.llamadas_a("miembros", "update")[0].pasos[0][1][0] == {
        "disciplina": "arquitectura"
    }


def test_el_propietario_no_puede_cambiar_su_propio_rol(api):
    base = BaseFalsa()
    r = api(base).patch(f"{URL}/{USUARIO_ID}", json={"rol": "coordinador"})
    assert r.status_code == 409
    assert base.llamadas_a("miembros", "update") == []


@pytest.mark.parametrize(
    "cuerpo",
    [{}, {"rol": None}, {"disciplina": "  "}, {"rol": "propietario"}, {"rol": "jefe"}],
)
def test_cambios_invalidos_son_422(api, cuerpo):
    assert api(BaseFalsa()).patch(f"{URL}/{BETO_ID}", json=cuerpo).status_code == 422


def test_cambiar_a_alguien_que_no_es_miembro_es_404(api):
    base = BaseFalsa({("miembros", "select"): respuesta([])})
    assert api(base).patch(f"{URL}/{uuid4()}", json={"rol": "lector"}).status_code == 404
    assert base.llamadas_a("miembros", "update") == []


def test_solo_el_propietario_cambia_roles(api):
    r = api(BaseFalsa(), Rol.COORDINADOR).patch(f"{URL}/{BETO_ID}", json={"rol": "lector"})
    assert r.status_code == 403


# ----------------------------- DELETE miembro -----------------------------


def test_quitar_miembro_borra_y_registra(api):
    base = BaseFalsa({("miembros", "select"): respuesta([fila(BETO_ID, "Beto", "colaborador")])})
    r = api(base).delete(f"{URL}/{BETO_ID}")
    assert r.status_code == 204
    assert len(base.llamadas_a("miembros", "delete")) == 1
    assert base.llamadas_a("actividad", "insert")[0].pasos[0][1][0]["accion"] == "quitar_miembro"


def test_el_propietario_no_puede_quitarse_a_si_mismo(api):
    base = BaseFalsa()
    assert api(base).delete(f"{URL}/{USUARIO_ID}").status_code == 409
    assert base.llamadas_a("miembros", "delete") == []


def test_quitar_a_quien_no_es_miembro_es_404(api):
    base = BaseFalsa({("miembros", "select"): respuesta([])})
    assert api(base).delete(f"{URL}/{uuid4()}").status_code == 404


def test_solo_el_propietario_quita_miembros(api):
    assert api(BaseFalsa(), Rol.COORDINADOR).delete(f"{URL}/{BETO_ID}").status_code == 403
