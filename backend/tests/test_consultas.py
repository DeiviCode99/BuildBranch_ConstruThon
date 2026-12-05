"""Consultas para el frontend: propuestas, versiones, choques, modelo, comentarios y avisos."""

from uuid import uuid4

import pytest

from app.schemas.comunes import Rol
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, respuesta
from tests.test_subidas import PROPUESTA_ID, fila_propuesta, fila_revision

REV_1, REV_2 = str(uuid4()), str(uuid4())


def filtros(base: BaseFalsa, tabla: str, accion: str = "select") -> list[tuple]:
    """Los pasos .eq/.in_/.or_/... de la primera consulta a esa tabla."""
    return [(n, a) for n, a, _ in base.llamadas_a(tabla, accion)[0].pasos if n != accion]


def choque(**cambios) -> dict:
    fila = {
        "id": str(uuid4()),
        "proyecto_id": str(PROYECTO_ID),
        "revision_a": REV_1,
        "revision_b": REV_2,
        "global_id": "2O2Fr$t4X7Zf8NOew3FLOH",
        "severidad": "alta",
        "regla": "mismo_elemento",
        "propiedades": {},
        "explicacion": None,
        "estado": "abierto",
        "creado_en": "2026-12-03T10:00:00Z",
    }
    return {**fila, **cambios}


# ------------------------------ propuestas ------------------------------


def test_listar_propuestas_filtra_por_estado_y_disciplina(api):
    base = BaseFalsa({("propuestas", "select"): respuesta([fila_propuesta()])})
    r = api(base, Rol.LECTOR).get(
        f"/proyectos/{PROYECTO_ID}/propuestas?estado=abierta&disciplina=hidrosanitarias"
    )
    assert r.status_code == 200 and len(r.json()) == 1
    pasos = filtros(base, "propuestas")
    assert ("eq", ("estado", "abierta")) in pasos
    assert ("eq", ("disciplina", "hidrosanitarias")) in pasos


def test_listar_propuestas_con_estado_invalido_es_422(api):
    assert (
        api(BaseFalsa()).get(f"/proyectos/{PROYECTO_ID}/propuestas?estado=borrador").status_code
        == 422
    )


def test_detalle_de_propuesta_reune_todo_sobre_su_ultima_revision(api):
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta([fila_propuesta()]),
            ("revisiones", "select"): respuesta(
                [fila_revision(id=REV_2, numero=2), fila_revision(id=REV_1, numero=1)]
            ),
            ("cambios", "select"): respuesta(
                [
                    {
                        "global_id": "g1",
                        "tipo": "modificado",
                        "propiedades": {"antes": {}, "despues": {}},
                    }
                ]
            ),
            ("choques", "select"): respuesta([choque()]),
            ("decisiones", "select"): respuesta([]),
        }
    )
    r = api(base, Rol.LECTOR).get(f"/propuestas/{PROPUESTA_ID}")
    assert r.status_code == 200
    cuerpo = r.json()
    assert [rev["numero"] for rev in cuerpo["revisiones"]] == [2, 1]
    assert cuerpo["cambios"][0]["global_id"] == "g1" and len(cuerpo["choques"]) == 1
    assert ("eq", ("revision_id", REV_2)) in filtros(base, "cambios")
    assert ("or_", (f"revision_a.eq.{REV_2},revision_b.eq.{REV_2}",)) in filtros(base, "choques")
    assert ("neq", ("estado", "cerrado")) in filtros(base, "choques")


def test_detalle_de_propuesta_ajena_es_404(api):
    assert api(BaseFalsa(), rol=None).get(f"/propuestas/{PROPUESTA_ID}").status_code == 404


# ------------------------------ versiones y choques ------------------------------


def test_historial_de_versiones(api):
    version = {
        "id": str(uuid4()),
        "numero": 2,
        "revision_id": REV_2,
        "aprobada_por": str(USUARIO_ID),
        "aprobada_en": "2026-12-03T12:00:00Z",
    }
    base = BaseFalsa({("versiones", "select"): respuesta([version])})
    r = api(base, Rol.LECTOR).get(f"/proyectos/{PROYECTO_ID}/versiones")
    assert r.status_code == 200 and r.json()[0]["numero"] == 2
    assert ("order", ("numero",)) in filtros(base, "versiones")


def test_choques_del_proyecto_filtrados_por_estado(api):
    base = BaseFalsa({("choques", "select"): respuesta([choque(estado="por_ajustar")])})
    r = api(base, Rol.LECTOR).get(f"/proyectos/{PROYECTO_ID}/choques?estado=por_ajustar")
    assert r.status_code == 200 and r.json()[0]["estado"] == "por_ajustar"
    assert ("eq", ("estado", "por_ajustar")) in filtros(base, "choques")


def test_choque_expone_propuesta_y_revision_solo_del_proyecto(api):
    base = BaseFalsa(
        {
            ("choques", "select"): respuesta([choque()]),
            ("revisiones", "select"): respuesta(
                [
                    {
                        "id": REV_1,
                        "numero": 1,
                        "estado": "lista",
                        "propuestas": {
                            "id": str(PROPUESTA_ID),
                            "numero": 3,
                            "titulo": "Refuerzo",
                            "proyecto_id": str(PROYECTO_ID),
                        },
                    },
                    {
                        "id": REV_2,
                        "numero": 1,
                        "estado": "lista",
                        "propuestas": {
                            "id": str(uuid4()),
                            "numero": 1,
                            "titulo": "Ajena",
                            "proyecto_id": str(uuid4()),
                        },
                    },
                ]
            ),
        }
    )
    r = api(base, Rol.LECTOR).get(f"/proyectos/{PROYECTO_ID}/choques")
    assert r.status_code == 200
    (registro,) = r.json()
    assert registro["revision_a"] == REV_1
    assert registro["revision_a_detalle"]["propuesta"] == {
        "id": str(PROPUESTA_ID),
        "numero": 3,
        "titulo": "Refuerzo",
    }
    assert registro["revision_b_detalle"]["propuesta"] is None
    assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, "revisiones")


def test_choques_piden_la_propuesta_por_la_relacion_propuesta_id(api):
    """revisiones tiene dos llaves hacia propuestas (propuesta_id y fusion_de).

    Sin nombrar cuál usar, Supabase responde con error de ambigüedad (PGRST201)
    y la ruta termina en 500, que el navegador muestra como error de CORS.
    """
    base = BaseFalsa({("choques", "select"): respuesta([choque()])})
    api(base, Rol.LECTOR).get(f"/proyectos/{PROYECTO_ID}/choques")
    (consulta,) = base.llamadas_a("revisiones", "select")
    (columnas,) = consulta.pasos[0][1]
    assert "propuestas!revisiones_propuesta_id_fkey(" in columnas


def test_choques_con_estado_invalido_es_422(api):
    assert api(BaseFalsa()).get(f"/proyectos/{PROYECTO_ID}/choques?estado=raro").status_code == 422


# ------------------------------ modelo para el visor ------------------------------


def test_modelo_da_enlaces_firmados_y_geometria_solo_si_esta_lista(api):
    rev = fila_revision(
        id=REV_1, estado="lista", archivo_ruta=f"{PROYECTO_ID}/revisiones/{REV_1}/original.ifc"
    )
    base = BaseFalsa({("revisiones", "select"): respuesta([rev])})
    r = api(base, Rol.LECTOR).get(f"/revisiones/{REV_1}/modelo")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["ifc_url"].startswith(
        f"https://firmado.test/proyectos/{PROYECTO_ID}/revisiones/{REV_1}/original.ifc"
    )
    assert cuerpo["geometria_url"].endswith(f"{REV_1}/geometria.json?vence=600")
    assert cuerpo["vence_en_segundos"] == 600


def test_modelo_en_proceso_no_ofrece_geometria(api):
    base = BaseFalsa({("revisiones", "select"): respuesta([fila_revision(estado="procesando")])})
    assert api(base).get(f"/revisiones/{REV_1}/modelo").json()["geometria_url"] is None


# ------------------------------ comentarios ------------------------------

URL_COMENTARIOS = f"/proyectos/{PROYECTO_ID}/comentarios"


def comentario(**cambios) -> dict:
    fila = {
        "id": str(uuid4()),
        "proyecto_id": str(PROYECTO_ID),
        "propuesta_id": str(PROPUESTA_ID),
        "global_id": "g1",
        "autor_id": str(USUARIO_ID),
        "texto": "¿Se revisó la pendiente?",
        "respuesta_a": None,
        "creado_en": "2026-12-03T10:00:00Z",
    }
    return {**fila, **cambios}


def test_comentar_un_elemento_de_una_propuesta(api):
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta([{"id": str(PROPUESTA_ID)}]),
            ("comentarios", "insert"): respuesta([comentario()]),
        }
    )
    cuerpo = {
        "propuesta_id": str(PROPUESTA_ID),
        "global_id": "g1",
        "texto": "  ¿Se revisó la pendiente?  ",
    }
    r = api(base, Rol.COLABORADOR).post(URL_COMENTARIOS, json=cuerpo)
    assert r.status_code == 201
    insertado = base.llamadas_a("comentarios", "insert")[0].pasos[0][1][0]
    assert insertado["autor_id"] == str(USUARIO_ID)
    assert insertado["texto"] == "¿Se revisó la pendiente?"
    assert insertado["proyecto_id"] == str(PROYECTO_ID)


def test_comentar_una_propuesta_de_otro_proyecto_es_404(api):
    base = BaseFalsa({("propuestas", "select"): respuesta([])})
    r = api(base).post(URL_COMENTARIOS, json={"propuesta_id": str(uuid4()), "texto": "Hola"})
    assert r.status_code == 404
    assert base.llamadas_a("comentarios", "insert") == []


@pytest.mark.parametrize("cuerpo", [{"texto": "Sin ancla"}, {"global_id": "g1", "texto": "  "}])
def test_comentarios_invalidos_son_422(api, cuerpo):
    assert api(BaseFalsa()).post(URL_COMENTARIOS, json=cuerpo).status_code == 422


def test_el_lector_no_comenta(api):
    r = api(BaseFalsa(), Rol.LECTOR).post(
        URL_COMENTARIOS, json={"global_id": "g1", "texto": "Hola"}
    )
    assert r.status_code == 403


def test_listar_comentarios_de_un_elemento(api):
    base = BaseFalsa({("comentarios", "select"): respuesta([comentario()])})
    r = api(base, Rol.LECTOR).get(f"{URL_COMENTARIOS}?global_id=g1")
    assert r.status_code == 200 and len(r.json()) == 1
    assert ("eq", ("global_id", "g1")) in filtros(base, "comentarios")


# ------------------------------ avisos ------------------------------


def aviso(**cambios) -> dict:
    fila = {
        "id": str(uuid4()),
        "proyecto_id": str(PROYECTO_ID),
        "tipo": "decision",
        "titulo": "Aprobaron tu propuesta #1",
        "texto": None,
        "enlace": "/propuestas/x",
        "leido": False,
        "creado_en": "2026-12-03T10:00:00Z",
    }
    return {**fila, **cambios}


def test_mis_avisos_solo_trae_los_del_usuario_de_la_sesion(api):
    base = BaseFalsa({("avisos", "select"): respuesta([aviso()])})
    r = api(base).get("/avisos?solo_no_leidos=true")
    assert r.status_code == 200 and len(r.json()) == 1
    pasos = filtros(base, "avisos")
    assert ("eq", ("usuario_id", str(USUARIO_ID))) in pasos
    assert ("eq", ("leido", False)) in pasos


def test_marcar_avisos_leidos_solo_toca_los_propios(api):
    ids = [str(uuid4()), str(uuid4())]
    base = BaseFalsa({("avisos", "update"): respuesta([aviso(), aviso()])})
    r = api(base).post("/avisos/leer", json={"ids": ids})
    assert r.status_code == 200 and r.json() == {"marcados": 2}
    pasos = filtros(base, "avisos", "update")
    assert ("eq", ("usuario_id", str(USUARIO_ID))) in pasos
    assert ("in_", ("id", ids)) in pasos


def test_marcar_todos_los_avisos_leidos(api):
    base = BaseFalsa({("avisos", "update"): respuesta([aviso()])})
    r = api(base).post("/avisos/leer", json={})
    assert r.json() == {"marcados": 1}
    assert not any(n == "in_" for n, _ in filtros(base, "avisos", "update"))
