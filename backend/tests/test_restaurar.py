"""Volver a una versión anterior: crea una versión nueva con el modelo de la elegida."""

from uuid import UUID, uuid4

import pytest

from app.schemas.comunes import Rol
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, error_bd, respuesta

VERSION_V1 = uuid4()
REVISION_V1 = uuid4()


def url(version_id=VERSION_V1) -> str:
    return f"/proyectos/{PROYECTO_ID}/versiones/{version_id}/restaurar"


def restaurada() -> dict:
    return {
        "version": {
            "id": str(uuid4()),
            "proyecto_id": str(PROYECTO_ID),
            "numero": 3,
            "revision_id": str(REVISION_V1),
            "aprobada_por": str(USUARIO_ID),
            "aprobada_en": "2026-12-05T17:00:00Z",
            "restaurada_de": str(VERSION_V1),
        }
    }


@pytest.mark.parametrize("rol", [Rol.PROPIETARIO, Rol.COORDINADOR])
def test_un_administrador_restaura_una_version_anterior(api, rol):
    base = BaseFalsa({("rpc:restaurar_version", "rpc"): respuesta(restaurada())})

    r = api(base, rol).post(url(), json={"comentario": "  La v2 rompió la cubierta  "})

    assert r.status_code == 201
    cuerpo = r.json()
    assert (cuerpo["numero"], cuerpo["revision_id"], cuerpo["restaurada_de"]) == (
        3,
        str(REVISION_V1),
        str(VERSION_V1),
    )
    (parametros,) = base.llamadas_a("rpc:restaurar_version", "rpc")[0].pasos[0][1]
    assert parametros == {
        "p_proyecto": str(PROYECTO_ID),
        "p_version": str(VERSION_V1),
        "p_comentario": "La v2 rompió la cubierta",
        "p_usuario": str(USUARIO_ID),
    }


def test_el_motivo_es_opcional(api):
    base = BaseFalsa({("rpc:restaurar_version", "rpc"): respuesta(restaurada())})
    assert api(base, Rol.PROPIETARIO).post(url()).status_code == 201
    (parametros,) = base.llamadas_a("rpc:restaurar_version", "rpc")[0].pasos[0][1]
    assert parametros["p_comentario"] is None


@pytest.mark.parametrize("rol", [Rol.COLABORADOR, Rol.LECTOR])
def test_otros_roles_no_restauran(api, rol):
    base = BaseFalsa()
    assert api(base, rol).post(url()).status_code == 403
    assert base.llamadas_a("rpc:restaurar_version", "rpc") == []


def test_quien_no_es_miembro_recibe_404(api):
    assert api(BaseFalsa(), rol=None).post(url()).status_code == 404


@pytest.mark.parametrize(
    ("tipo", "estado"), [("no_encontrado", 404), ("prohibido", 403), ("conflicto", 409)]
)
def test_los_errores_de_la_base_llegan_con_su_codigo(api, tipo, estado):
    base = BaseFalsa(
        {("rpc:restaurar_version", "rpc"): error_bd(tipo, "Esa versión ya es la versión principal")}
    )
    r = api(base, Rol.PROPIETARIO).post(url())
    assert r.status_code == estado
    assert r.json()["detail"] == "Esa versión ya es la versión principal"


def test_el_historial_dice_de_que_version_viene_una_restauracion(api):
    version = restaurada()["version"]
    base = BaseFalsa({("versiones", "select"): respuesta([version])})
    (publicada,) = api(base, Rol.LECTOR).get(f"/proyectos/{PROYECTO_ID}/versiones").json()
    assert UUID(publicada["restaurada_de"]) == VERSION_V1
