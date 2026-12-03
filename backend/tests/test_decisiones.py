"""Decisión sobre una propuesta: aprobar, pedir ajustes o rechazar."""

from uuid import uuid4

import pytest

from app.schemas.comunes import Rol
from tests.conftest import USUARIO_ID, BaseFalsa, error_bd, respuesta
from tests.test_subidas import PROPUESTA_ID, fila_propuesta

URL = f"/propuestas/{PROPUESTA_ID}/decision"


def tomada(tipo: str, estado: str, version_nueva: int | None = None) -> dict:
    return {
        "decision": {
            "id": str(uuid4()),
            "propuesta_id": str(PROPUESTA_ID),
            "revision_id": str(uuid4()),
            "tipo": tipo,
            "comentario": None if tipo == "aprobacion" else "Falta el detalle",
            "decidido_por": str(USUARIO_ID),
            "fecha": "2026-12-03T12:00:00Z",
        },
        "propuesta": fila_propuesta(estado=estado),
        "version_nueva": version_nueva,
    }


def test_el_coordinador_aprueba_y_se_crea_la_nueva_version(api):
    base = BaseFalsa(
        {("rpc:decidir_propuesta", "rpc"): respuesta(tomada("aprobacion", "aprobada", 2))}
    )
    r = api(base, Rol.COORDINADOR).post(URL, json={"tipo": "aprobacion"})
    assert r.status_code == 200
    assert (r.json()["propuesta"]["estado"], r.json()["version_nueva"]) == ("aprobada", 2)
    (parametros,) = base.llamadas_a("rpc:decidir_propuesta", "rpc")[0].pasos[0][1]
    assert parametros == {
        "p_propuesta": str(PROPUESTA_ID),
        "p_tipo": "aprobacion",
        "p_comentario": None,
        "p_usuario": str(USUARIO_ID),
    }


def test_pedir_ajustes_manda_el_comentario_limpio(api):
    base = BaseFalsa({("rpc:decidir_propuesta", "rpc"): respuesta(tomada("ajustes", "ajustes"))})
    r = api(base).post(URL, json={"tipo": "ajustes", "comentario": "  Falta el detalle  "})
    assert r.status_code == 200
    (parametros,) = base.llamadas_a("rpc:decidir_propuesta", "rpc")[0].pasos[0][1]
    assert parametros["p_comentario"] == "Falta el detalle"


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"tipo": "ajustes"},
        {"tipo": "rechazo", "comentario": "   "},
        {"tipo": "fusionar"},
    ],
)
def test_ajustes_o_rechazo_sin_comentario_son_422(api, cuerpo):
    base = BaseFalsa()
    assert api(base).post(URL, json=cuerpo).status_code == 422
    assert base.llamadas == []


@pytest.mark.parametrize("rol", [Rol.COLABORADOR, Rol.LECTOR])
def test_solo_propietario_o_coordinador_deciden(api, rol):
    base = BaseFalsa()
    assert api(base, rol).post(URL, json={"tipo": "aprobacion"}).status_code == 403
    assert base.llamadas == []


def test_decidir_en_propuesta_ajena_es_404(api):
    assert api(BaseFalsa(), rol=None).post(URL, json={"tipo": "aprobacion"}).status_code == 404


@pytest.mark.parametrize(
    ("tipo_error", "estado"),
    [("prohibido", 403), ("conflicto", 409), ("no_encontrado", 404)],
)
def test_las_reglas_de_la_base_se_traducen(api, tipo_error, estado):
    base = BaseFalsa({("rpc:decidir_propuesta", "rpc"): error_bd(tipo_error, "motivo")})
    r = api(base, Rol.COORDINADOR).post(URL, json={"tipo": "aprobacion"})
    assert (r.status_code, r.json()["detail"]) == (estado, "motivo")
