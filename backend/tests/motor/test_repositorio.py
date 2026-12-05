"""Acceso a Supabase del motor: qué se lee, qué se escribe y en qué tandas."""

import json

from app.motor.diferencias import Cambio
from app.motor.modelo import ElementoIfc
from app.motor.repositorio import PAGINA, TANDA, Repositorio
from tests.conftest import BaseFalsa, respuesta


def elemento(global_id: str) -> ElementoIfc:
    return ElementoIfc.crear(
        global_id=global_id,
        tipo_ifc="IfcWall",
        nombre="Muro",
        codigo=None,
        nivel="Nivel 01",
        material=None,
        propiedades={},
        bbox=(0.0, 0.0, 0.0, 1.0, 1.0, 1.0),
    )


def filtros(llamada) -> list[tuple]:
    return [
        (n, a) for n, a, _ in llamada.pasos if n not in ("select", "insert", "update", "delete")
    ]


def test_lee_la_revision_o_none_si_no_existe():
    fila = {"id": "r1", "proyecto_id": "p", "propuesta_id": None}
    assert (
        Repositorio(BaseFalsa({("revisiones", "select"): respuesta([fila])})).revision("r1") == fila
    )
    assert Repositorio(BaseFalsa()).revision("r1") is None


def test_descarga_el_ifc_del_bucket_de_proyectos():
    base = BaseFalsa()
    base.subidos["proyectos/p/revisiones/r1/original.ifc"] = b"ISO-10303-21;"
    assert Repositorio(base).descargar("p/revisiones/r1/original.ifc") == b"ISO-10303-21;"


def test_la_revision_base_sale_de_la_version_base_de_la_propuesta():
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta([{"base_version_id": "v1"}]),
            ("versiones", "select"): respuesta([{"revision_id": "rev-v1"}]),
        }
    )
    assert Repositorio(base).revision_base("prop-1") == "rev-v1"
    (consulta,) = base.llamadas_a("versiones", "select")
    assert ("eq", ("id", "v1")) in filtros(consulta)


def test_los_elementos_se_leen_por_paginas_porque_supabase_corta_en_mil_filas():
    pagina = [elemento(f"E{i}").a_fila("r1") for i in range(PAGINA)]
    resto = [elemento(f"F{i}").a_fila("r1") for i in range(3)]
    base = BaseFalsa({("elementos", "select"): [respuesta(pagina), respuesta(resto)]})

    elementos = Repositorio(base).elementos("r1")

    assert len(elementos) == PAGINA + 3
    assert elementos["F0"] == elemento("F0")
    rangos = [
        a for c in base.llamadas_a("elementos", "select") for n, a, _ in c.pasos if n == "range"
    ]
    assert rangos == [(0, PAGINA - 1), (PAGINA, 2 * PAGINA - 1)]


def test_los_cambios_se_leen_como_objetos_cambio():
    fila = {"global_id": "A", "tipo": "agregado", "propiedades": {"antes": None, "despues": {}}}
    base = BaseFalsa({("cambios", "select"): respuesta([fila])})
    assert Repositorio(base).cambios("r1") == [Cambio("A", "agregado", fila["propiedades"])]


def test_los_elementos_se_guardan_en_tandas_con_su_caja():
    base = BaseFalsa()
    Repositorio(base).guardar_elementos("r1", [elemento(f"E{i}") for i in range(TANDA * 2 + 1)])

    tandas = [c.pasos[0][1][0] for c in base.llamadas_a("elementos", "insert")]
    assert [len(t) for t in tandas] == [TANDA, TANDA, 1]
    assert tandas[0][0]["bbox"] == [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
    assert tandas[0][0]["revision_id"] == "r1"


def test_guardar_una_lista_vacia_no_llama_a_la_base():
    base = BaseFalsa()
    repo = Repositorio(base)
    repo.guardar_elementos("r1", [])
    repo.guardar_cambios("r1", [])
    repo.guardar_choques([])
    repo.avisar([])
    assert base.llamadas == []


def test_limpiar_borra_elementos_cambios_y_choques_de_la_revision():
    base = BaseFalsa()
    Repositorio(base).limpiar("r1")
    borrados = {(c.tabla, filtros(c)[0]) for c in base.llamadas if c.accion == "delete"}
    assert borrados == {
        ("elementos", ("eq", ("revision_id", "r1"))),
        ("cambios", ("eq", ("revision_id", "r1"))),
        ("choques", ("eq", ("revision_a", "r1"))),
    }


def test_la_geometria_se_sube_como_json_reemplazando_la_anterior():
    base = BaseFalsa()
    Repositorio(base).guardar_geometria("p/revisiones/r1/geometria.json", {"caja": [0, 1]})

    ruta = "proyectos/p/revisiones/r1/geometria.json"
    assert json.loads(base.subidos[ruta]) == {"caja": [0, 1]}
    assert base.opciones_subida[ruta] == {"content-type": "application/json", "upsert": "true"}


def test_otras_propuestas_abiertas_usan_su_ultima_revision_lista():
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta(
                [
                    {"id": "prop-2", "numero": 2, "titulo": "Ducto", "autor_id": "eva"},
                    {"id": "prop-3", "numero": 3, "titulo": "Sin listas", "autor_id": "leo"},
                ]
            ),
            ("revisiones", "select"): respuesta(
                [
                    {"id": "rev-2b", "propuesta_id": "prop-2", "numero": 2},
                    {"id": "rev-2a", "propuesta_id": "prop-2", "numero": 1},
                ]
            ),
        }
    )

    otras = Repositorio(base).otras_propuestas("proy", "prop-1")

    assert otras == [
        {
            "propuesta_id": "prop-2",
            "numero": 2,
            "titulo": "Ducto",
            "autor_id": "eva",
            "revision_id": "rev-2b",
        }
    ]
    (consulta,) = base.llamadas_a("propuestas", "select")
    assert ("in_", ("estado", ["abierta", "ajustes"])) in filtros(consulta)
    assert ("neq", ("id", "prop-1")) in filtros(consulta)
    (revisiones,) = base.llamadas_a("revisiones", "select")
    assert ("eq", ("estado", "lista")) in filtros(revisiones)


def test_sin_otras_propuestas_no_se_consultan_revisiones():
    base = BaseFalsa()
    assert Repositorio(base).otras_propuestas("proy", "prop-1") == []
    assert base.llamadas_a("revisiones", "select") == []


def test_marcar_lista_limpia_el_error():
    base = BaseFalsa()
    Repositorio(base).marcar_lista("r1")
    (llamada,) = base.llamadas_a("revisiones", "update")
    assert llamada.pasos[0][1][0] == {"estado": "lista", "error": None}
    assert ("eq", ("id", "r1")) in filtros(llamada)
