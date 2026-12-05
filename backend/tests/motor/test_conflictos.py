"""Comparación de tres estados y plan de fusión (sin IFC ni base de datos)."""

from app.motor.conflictos import analizar, diferencias_con_lo_esperado, planear
from app.motor.diferencias import comparar
from app.motor.modelo import ElementoIfc


def elemento(global_id, x=0.0, material="Ladrillo", ancho=1.0, nombre=None) -> ElementoIfc:
    return ElementoIfc.crear(
        global_id=global_id,
        tipo_ifc="IfcWall",
        nombre=nombre or global_id,
        codigo=None,
        nivel="Nivel 01",
        material=material,
        propiedades={},
        bbox=(x, 0.0, 0.0, x + ancho, 1.0, 1.0),
    )


def modelo(*elementos):
    return {e.global_id: e for e in elementos}


# Objetos separados 10 m para que no se crucen salvo que la prueba lo busque
BASE = modelo(elemento("A", 0), elemento("B", 10), elemento("C", 20))


def con(base, *cambiados, sin=()):
    nuevo = {**base, **modelo(*cambiados)}
    for global_id in sin:
        nuevo.pop(global_id)
    return nuevo


def fusionar(principal, rama, elecciones=None, base=BASE):
    analisis = analizar(base, principal, rama)
    return analisis, planear(base, principal, rama, analisis, elecciones or {})


def test_cambios_en_objetos_distintos_se_fusionan_solos_y_conservan_ambos():
    principal = con(BASE, elemento("A", 3))
    rama = con(BASE, elemento("B", 13))

    analisis, plan = fusionar(principal, rama)

    assert analisis.conflictos == [] and plan.pendientes == []
    assert plan.operaciones == {"B": "rama"}
    assert plan.esperado["A"] == principal["A"]
    assert plan.esperado["B"] == rama["B"]


def test_una_rama_vieja_no_borra_lo_que_ya_se_aprobo():
    """El fallo que motivó el cambio: B no tiene el objeto que A agregó ni su movimiento."""
    principal = con(BASE, elemento("A", 3), elemento("NUEVO", 30))
    rama = con(BASE, elemento("C", material="Bloque", x=20))

    _, plan = fusionar(principal, rama)

    assert plan.esperado["NUEVO"] == principal["NUEVO"]
    assert plan.esperado["A"] == principal["A"]
    assert plan.esperado["C"].material == "Bloque"


def test_hacer_el_mismo_cambio_no_es_conflicto():
    movido = con(BASE, elemento("A", 3))
    analisis, plan = fusionar(movido, movido)
    assert analisis.conflictos == [] and plan.operaciones == {}


def test_mismo_objeto_con_cambios_distintos_exige_elegir():
    principal = con(BASE, elemento("A", 3))
    rama = con(BASE, elemento("A", 5))

    analisis, plan = fusionar(principal, rama)

    (conflicto,) = analisis.conflictos
    assert (conflicto.tipo, conflicto.clave) == ("mismo_elemento", "mismo_elemento:A")
    assert conflicto.opciones == ("principal", "rama")
    assert conflicto.base["posicion"] != conflicto.principal["posicion"]
    assert conflicto.explicacion == (
        "La versión principal lo movió 300 cm y esta propuesta lo movió 500 cm."
    )
    assert plan.pendientes == ["mismo_elemento:A"]

    _, queda_principal = fusionar(principal, rama, {"mismo_elemento:A": "principal"})
    _, queda_rama = fusionar(principal, rama, {"mismo_elemento:A": "rama"})
    assert queda_principal.operaciones == {} and queda_principal.pendientes == []
    assert queda_principal.esperado["A"] == principal["A"]
    assert queda_rama.operaciones == {"A": "rama"}
    assert queda_rama.esperado["A"] == rama["A"]


def test_eliminar_contra_modificar_en_ambos_sentidos():
    modificado = con(BASE, elemento("A", 0, material="Acero"))
    sin_a = con(BASE, sin=("A",))

    analisis, plan = fusionar(modificado, sin_a, {"eliminado_modificado:A": "rama"})
    assert [c.tipo for c in analisis.conflictos] == ["eliminado_modificado"]
    assert plan.operaciones == {"A": None} and "A" not in plan.esperado

    _, plan = fusionar(sin_a, modificado, {"eliminado_modificado:A": "rama"})
    assert plan.operaciones == {"A": "rama"} and plan.esperado["A"].material == "Acero"

    _, plan = fusionar(sin_a, modificado, {"eliminado_modificado:A": "principal"})
    assert plan.operaciones == {} and "A" not in plan.esperado


def test_colision_entre_lo_nuevo_de_cada_lado():
    principal = con(BASE, elemento("P", 30, nombre="Columna"))
    rama = con(BASE, elemento("R", 30.5, nombre="Ducto"))
    clave = "colision:R:P"

    analisis, plan = fusionar(principal, rama)

    (conflicto,) = analisis.conflictos
    assert (conflicto.clave, conflicto.penetracion_mm) == (clave, 500)
    assert conflicto.opciones == ("principal", "rama", "ambos")
    assert "Ducto" in conflicto.explicacion and "Columna" in conflicto.explicacion
    assert plan.pendientes == [clave]

    _, queda_principal = fusionar(principal, rama, {clave: "principal"})
    assert set(queda_principal.esperado) == {"A", "B", "C", "P"}

    _, queda_rama = fusionar(principal, rama, {clave: "rama"})
    assert queda_rama.operaciones == {"R": "rama", "P": None}
    assert set(queda_rama.esperado) == {"A", "B", "C", "R"}

    _, quedan_ambos = fusionar(principal, rama, {clave: "ambos"})
    assert set(quedan_ambos.esperado) == {"A", "B", "C", "P", "R"}


def test_quedarse_con_la_propuesta_devuelve_el_objeto_movido_a_su_sitio_anterior():
    principal = con(BASE, elemento("A", 30))  # la principal movió A
    rama = con(BASE, elemento("B", 30.5))  # la rama movió B al mismo sitio

    _, plan = fusionar(principal, rama, {"colision:B:A": "rama"})

    assert plan.operaciones == {"B": "rama", "A": "base"}
    assert plan.esperado["A"] == BASE["A"]


def test_un_cambio_de_datos_no_provoca_colisiones():
    cruzados = modelo(elemento("A", 0), elemento("B", 0.5))
    principal = con(cruzados, elemento("A", 0, material="Acero"))
    rama = con(cruzados, elemento("B", 0.5, material="Bloque"))
    assert analizar(cruzados, principal, rama).conflictos == []


def test_las_clases_distinguen_movido_redimensionado_y_datos():
    def clases(despues):
        (cambio,) = comparar(modelo(elemento("A")), modelo(despues))
        return cambio.propiedades["clases"]

    assert clases(elemento("A", 2)) == ["movido"]
    assert clases(elemento("A", ancho=3)) == ["redimensionado"]
    assert clases(elemento("A", material="Acero")) == ["datos"]
    assert clases(elemento("A", 9, material="Acero", ancho=2)) == [
        "movido",
        "redimensionado",
        "datos",
    ]


def test_la_verificacion_tolera_redondeos_pero_no_cambios():
    esperado = modelo(elemento("A"))
    assert diferencias_con_lo_esperado(esperado, modelo(elemento("A", 0.001))) == []
    assert diferencias_con_lo_esperado(esperado, modelo(elemento("A", 0.01))) == ["A"]
    assert diferencias_con_lo_esperado(esperado, {}) == ["A"]
