"""Rutas de proyectos (con la base falsa de conftest.py)."""

from uuid import uuid4

from app.schemas.comunes import Rol
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, respuesta

FILA = {
    "id": str(PROYECTO_ID),
    "nombre": "Torre Norte",
    "descripcion": None,
    "propietario_id": str(USUARIO_ID),
    "version_principal_id": None,
    "archivado": False,
    "creado_en": "2026-12-03T10:00:00+00:00",
}


# ----------------------------- POST /proyectos -----------------------------


def test_crear_proyecto_llama_a_la_funcion_con_el_usuario_del_token(api):
    base = BaseFalsa({("rpc:crear_proyecto", "rpc"): respuesta(FILA)})
    r = api(base).post(
        "/proyectos", json={"nombre": "  Torre Norte  ", "disciplina": " Arquitectura "}
    )
    assert r.status_code == 201
    assert r.json()["nombre"] == "Torre Norte"
    (parametros,) = base.llamadas_a("rpc:crear_proyecto", "rpc")[0].pasos[0][1]
    assert parametros == {
        "p_nombre": "Torre Norte",
        "p_descripcion": None,
        "p_propietario": str(USUARIO_ID),
        "p_disciplina": "arquitectura",
    }


def test_crear_proyecto_ignora_un_propietario_enviado_por_el_cliente(api):
    base = BaseFalsa({("rpc:crear_proyecto", "rpc"): respuesta(FILA)})
    otro = str(uuid4())
    api(base).post("/proyectos", json={"nombre": "Torre", "propietario_id": otro})
    (parametros,) = base.llamadas_a("rpc:crear_proyecto", "rpc")[0].pasos[0][1]
    assert parametros["p_propietario"] == str(USUARIO_ID)


def test_crear_proyecto_sin_nombre_es_422_y_no_toca_la_base(api):
    base = BaseFalsa()
    assert api(base).post("/proyectos", json={"nombre": "   "}).status_code == 422
    assert base.llamadas == []


# ------------------------------ GET /proyectos ------------------------------


def test_listar_oculta_archivados_y_ordena_del_mas_reciente(api):
    viejo = {**FILA, "id": str(uuid4()), "nombre": "Viejo", "creado_en": "2026-01-01T00:00:00Z"}
    archivado = {**FILA, "id": str(uuid4()), "archivado": True}
    base = BaseFalsa(
        {
            ("miembros", "select"): respuesta(
                [
                    {"rol": "lector", "disciplina": "electricas", "proyectos": viejo},
                    {"rol": "propietario", "disciplina": "coordinacion", "proyectos": FILA},
                    {"rol": "colaborador", "disciplina": "mecanicas", "proyectos": archivado},
                ]
            )
        }
    )
    r = api(base).get("/proyectos")
    assert r.status_code == 200
    assert [(p["nombre"], p["mi_rol"]) for p in r.json()] == [
        ("Torre Norte", "propietario"),
        ("Viejo", "lector"),
    ]
    assert len(api(base).get("/proyectos?incluir_archivados=true").json()) == 3


# -------------------------- GET /proyectos/{id} ---------------------------


def test_ver_proyecto_trae_conteos_y_mi_rol(api):
    base = BaseFalsa(
        {
            ("proyectos", "select"): respuesta([FILA]),
            ("propuestas", "select"): respuesta(count=3),
            ("choques", "select"): respuesta(count=None),
        }
    )
    r = api(base, Rol.LECTOR).get(f"/proyectos/{PROYECTO_ID}")
    assert r.status_code == 200
    cuerpo = r.json()
    assert (cuerpo["mi_rol"], cuerpo["propuestas_abiertas"], cuerpo["choques_abiertos"]) == (
        "lector",
        3,
        0,
    )


def test_ver_proyecto_ajeno_es_404(api):
    assert api(BaseFalsa(), rol=None).get(f"/proyectos/{PROYECTO_ID}").status_code == 404


# ------------------------- PATCH /proyectos/{id} --------------------------


def test_archivar_manda_solo_ese_campo_y_lo_registra(api):
    base = BaseFalsa({("proyectos", "update"): respuesta([{**FILA, "archivado": True}])})
    r = api(base).patch(f"/proyectos/{PROYECTO_ID}", json={"archivado": True})
    assert r.status_code == 200
    assert base.llamadas_a("proyectos", "update")[0].pasos[0][1][0] == {"archivado": True}
    (registro,) = base.llamadas_a("actividad", "insert")
    assert registro.pasos[0][1][0]["accion"] == "archivar_proyecto"


def test_editar_permite_borrar_la_descripcion(api):
    base = BaseFalsa({("proyectos", "update"): respuesta([FILA])})
    r = api(base).patch(f"/proyectos/{PROYECTO_ID}", json={"descripcion": None})
    assert r.status_code == 200
    assert base.llamadas_a("proyectos", "update")[0].pasos[0][1][0] == {"descripcion": None}


def test_editar_rechaza_cambios_vacios_o_nulos(api):
    cliente = api(BaseFalsa())
    assert cliente.patch(f"/proyectos/{PROYECTO_ID}", json={}).status_code == 422
    assert cliente.patch(f"/proyectos/{PROYECTO_ID}", json={"nombre": None}).status_code == 422
    assert cliente.patch(f"/proyectos/{PROYECTO_ID}", json={"archivado": None}).status_code == 422


def test_solo_el_propietario_edita_el_proyecto(api):
    r = api(BaseFalsa(), Rol.COORDINADOR).patch(f"/proyectos/{PROYECTO_ID}", json={"nombre": "X"})
    assert r.status_code == 403


def test_eliminar_proyecto_limpia_solo_sus_archivos(api):
    carpeta = f"{PROYECTO_ID}/revisiones/{uuid4()}"
    ruta = f"{carpeta}/original.ifc"
    base = BaseFalsa(
        {
            ("proyectos", "delete"): respuesta([FILA]),
            ("revisiones", "select"): respuesta(
                [{"archivo_ruta": ruta}, {"archivo_ruta": f"{uuid4()}/original.ifc"}]
            ),
        }
    )
    r = api(base).delete(f"/proyectos/{PROYECTO_ID}")
    assert r.status_code == 200
    assert r.json() == {"archivos_pendientes": 0}
    (borrado,) = base.llamadas_a("proyectos", "delete")
    assert ("eq", ("propietario_id", str(USUARIO_ID)), {}) in borrado.pasos
    assert {ruta_borrada.split("/", 1)[1] for ruta_borrada in base.borrados} == {
        ruta,
        f"{carpeta}/geometria.json",
        f"{carpeta}/previa.ifc",
        f"{carpeta}/previa.json",
    }


def test_solo_el_propietario_elimina_el_proyecto(api):
    base = BaseFalsa()
    assert api(base, Rol.COORDINADOR).delete(f"/proyectos/{PROYECTO_ID}").status_code == 403
    assert base.llamadas == []
    assert base.borrados == []


def test_eliminar_proyecto_inexistente_no_borra_archivos(api):
    base = BaseFalsa({("revisiones", "select"): respuesta([])})
    assert api(base).delete(f"/proyectos/{PROYECTO_ID}").status_code == 404
    assert base.borrados == []
