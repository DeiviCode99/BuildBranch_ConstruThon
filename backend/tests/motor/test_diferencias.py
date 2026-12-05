"""Diferencias entre la versión base y la revisión nueva, elemento por elemento (GlobalId)."""

from app.motor.diferencias import comparar
from app.motor.modelo import ElementoIfc


def elemento(global_id: str, **cambios) -> ElementoIfc:
    datos = {
        "global_id": global_id,
        "tipo_ifc": "IfcPipeSegment",
        "nombre": "Tuberia B-04",
        "codigo": "B-04",
        "nivel": "Nivel 01",
        "material": None,
        "propiedades": {"BuildBranch_Demo": {"CotaEjeMM": 2150}},
        "bbox": (2.44, -1.5, 2.09, 2.56, 1.5, 2.21),
    }
    datos.update(cambios)
    return ElementoIfc.crear(**datos)


def por_id(*elementos: ElementoIfc) -> dict[str, ElementoIfc]:
    return {e.global_id: e for e in elementos}


def test_sin_cambios_no_hay_diferencias():
    assert comparar(por_id(elemento("A")), por_id(elemento("A"))) == []


def test_un_elemento_nuevo_es_agregado():
    (cambio,) = comparar(por_id(), por_id(elemento("A")))
    assert (cambio.global_id, cambio.tipo) == ("A", "agregado")
    assert cambio.propiedades["antes"] is None
    assert cambio.propiedades["despues"]["nombre"] == "Tuberia B-04"


def test_un_elemento_que_ya_no_esta_es_eliminado():
    (cambio,) = comparar(por_id(elemento("A")), por_id())
    assert (cambio.tipo, cambio.propiedades["despues"]) == ("eliminado", None)


def test_mover_un_elemento_es_modificado_y_dice_que_cambio():
    antes = elemento("A")
    despues = elemento(
        "A",
        propiedades={"BuildBranch_Demo": {"CotaEjeMM": 2800}},
        bbox=(2.44, -1.5, 2.74, 2.56, 1.5, 2.86),
    )
    (cambio,) = comparar(por_id(antes), por_id(despues))
    assert cambio.tipo == "modificado"
    assert set(cambio.propiedades["campos"]) == {"propiedades", "posicion"}
    assert cambio.propiedades["antes"]["propiedades"]["BuildBranch_Demo"]["CotaEjeMM"] == 2150
    assert cambio.propiedades["despues"]["propiedades"]["BuildBranch_Demo"]["CotaEjeMM"] == 2800


def test_diferencias_menores_a_un_milimetro_no_cuentan_como_movimiento():
    antes = elemento("A")
    despues = elemento("A", bbox=(2.4400001, -1.5, 2.09, 2.56, 1.5, 2.2100004))
    assert comparar(por_id(antes), por_id(despues)) == []


def test_los_cambios_salen_ordenados_por_tipo_y_global_id():
    base = por_id(elemento("B"), elemento("C"))
    nuevo = por_id(elemento("C", nombre="Otra"), elemento("A"))
    assert [(c.tipo, c.global_id) for c in comparar(base, nuevo)] == [
        ("agregado", "A"),
        ("modificado", "C"),
        ("eliminado", "B"),
    ]
