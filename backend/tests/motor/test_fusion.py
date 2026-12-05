"""La fusión con IFC reales: lo que queda en el archivo es exactamente lo que se eligió."""

from pathlib import Path

import pytest

pytest.importorskip("ifcopenshell")

import ifcopenshell  # noqa: E402
import ifcopenshell.api  # noqa: E402
import ifcopenshell.util.element  # noqa: E402

from app.motor.conflictos import analizar, diferencias_con_lo_esperado, planear  # noqa: E402
from app.motor.fusion import FusionNoPosible, fusionar  # noqa: E402
from app.motor.lector import leer_elementos  # noqa: E402

MUESTRAS = Path(__file__).resolve().parents[3] / "samples"
CASOS = MUESTRAS / "conflictos"


def contenido(nombre: str) -> bytes:
    return (CASOS / f"{nombre}.ifc").read_bytes()


def leer(datos: bytes):
    return {e.global_id: e for e in leer_elementos(datos)}


def por_nombre(modelo, nombre):
    return next((e for e in modelo.values() if e.nombre == nombre), None)


def combinar(base: bytes, principal: bytes, rama: bytes, eleccion: str | None = None):
    """Analiza, elige lo mismo en todos los conflictos, fusiona y verifica el resultado."""
    m_base, m_principal, m_rama = leer(base), leer(principal), leer(rama)
    analisis = analizar(m_base, m_principal, m_rama)
    elecciones = {c.clave: eleccion for c in analisis.conflictos} if eleccion else {}
    plan = planear(m_base, m_principal, m_rama, analisis, elecciones)
    assert plan.pendientes == []
    salida = fusionar(principal, {"base": base, "rama": rama}, plan.operaciones)
    resultado = leer(salida)
    assert diferencias_con_lo_esperado(plan.esperado, resultado) == []
    return analisis, resultado, salida


def contra_estructuras(rama: str, eleccion: str | None = None):
    return combinar(
        contenido("00-base"), contenido("a-estructuras"), contenido(rama), eleccion
    )


def test_fusion_limpia_conserva_los_cambios_de_las_dos():
    analisis, resultado, _ = contra_estructuras("b-fusion-limpia")

    assert analisis.conflictos == []
    assert por_nombre(resultado, "Columna C-01")  # de estructuras
    assert por_nombre(resultado, "Viga V-12").material == "Acero"
    assert por_nombre(resultado, "Pared P-04")  # de la rama
    assert por_nombre(resultado, "Pared P-03").material == "Bloque"


@pytest.mark.parametrize(("eleccion", "x"), [("principal", 3.6), ("rama", 4.1)])
def test_mismo_objeto_queda_donde_se_eligio(eleccion, x):
    analisis, resultado, _ = contra_estructuras("c-mismo-objeto", eleccion)

    assert [c.tipo for c in analisis.conflictos] == ["mismo_elemento"]
    assert por_nombre(resultado, "Pared P-02").posicion[0] == pytest.approx(x)


@pytest.mark.parametrize(("eleccion", "queda"), [("principal", True), ("rama", False)])
def test_eliminado_contra_modificado(eleccion, queda):
    analisis, resultado, _ = contra_estructuras("d-eliminado", eleccion)

    assert [c.tipo for c in analisis.conflictos] == ["eliminado_modificado"]
    assert bool(por_nombre(resultado, "Viga V-12")) is queda


@pytest.mark.parametrize(
    ("eleccion", "columna", "ducto"),
    [("principal", True, False), ("rama", False, True), ("ambos", True, True)],
)
def test_colision(eleccion, columna, ducto):
    analisis, resultado, _ = contra_estructuras("e-colision", eleccion)

    assert [c.tipo for c in analisis.conflictos] == ["colision"]
    assert bool(por_nombre(resultado, "Columna C-01")) is columna
    assert bool(por_nombre(resultado, "Ducto D-01")) is ducto


def test_fusiona_los_modelos_originales_en_milimetros_y_con_propiedades():
    base = (MUESTRAS / "01-version-base.ifc").read_bytes()
    rama = (MUESTRAS / "03-propuesta-con-conflicto.ifc").read_bytes()

    _, resultado, _ = combinar(base, base, rama)

    tubo = por_nombre(resultado, "Tuberia B-04")
    assert tubo.propiedades["BuildBranch_Demo"]["CotaEjeMM"] == 2800


def con_ventana(datos: bytes) -> bytes:
    """Agrega a la pared P-03 un vano con una ventana, como haría una herramienta BIM."""
    modelo = ifcopenshell.file.from_string(datos.decode())
    muro = next(w for w in modelo.by_type("IfcWall") if w.Name == "Pared P-03")
    nivel = modelo.by_type("IfcBuildingStorey")[0]

    def run(accion, **datos):
        return ifcopenshell.api.run(accion, modelo, **datos)

    def caja(origen, tamano):
        """Un prisma de `tamano` metros ubicado en `origen` respecto al muro."""
        dx, dy, dz = tamano
        punto = modelo.createIfcCartesianPoint
        perfil = modelo.createIfcRectangleProfileDef(
            "AREA", None, modelo.createIfcAxis2Placement2D(punto([dx / 2, dy / 2])), dx, dy
        )
        solido = modelo.createIfcExtrudedAreaSolid(
            perfil,
            modelo.createIfcAxis2Placement3D(punto([0.0, 0.0, 0.0])),
            modelo.createIfcDirection([0.0, 0.0, 1.0]),
            dz,
        )
        contexto = muro.Representation.Representations[0].ContextOfItems
        forma = modelo.createIfcShapeRepresentation(contexto, "Body", "SweptSolid", [solido])
        lugar = modelo.createIfcLocalPlacement(
            muro.ObjectPlacement, modelo.createIfcAxis2Placement3D(punto(list(origen)))
        )
        return lugar, modelo.createIfcProductDefinitionShape(None, None, [forma])

    ventana = run("root.create_entity", ifc_class="IfcWindow", name="Ventana W-01")
    vano = run("root.create_entity", ifc_class="IfcOpeningElement", name="Vano")
    vano.ObjectPlacement, vano.Representation = caja((1.0, -0.05, 1.0), (1.0, 0.3, 1.0))
    ventana.ObjectPlacement, ventana.Representation = caja((1.0, 0.05, 1.0), (1.0, 0.1, 1.0))
    run("feature.add_feature", feature=vano, element=muro)
    run("feature.add_filling", opening=vano, element=ventana)
    run("spatial.assign_container", products=[ventana], relating_structure=nivel)
    pset = run("pset.add_pset", product=ventana, name="Pset_Prueba")
    run("pset.edit_pset", pset=pset, properties={"Fabricante": "Vidrios SA"})
    return modelo.to_string().encode()


def test_una_ventana_nueva_llega_con_su_vano_y_propiedades():
    base = contenido("00-base")
    principal = contenido("a-estructuras")

    _, resultado, salida = combinar(base, principal, con_ventana(base))

    ventana = por_nombre(resultado, "Ventana W-01")
    assert ventana.propiedades["Pset_Prueba"]["Fabricante"] == "Vidrios SA"
    fusionado = ifcopenshell.file.from_string(salida.decode())
    (puesta,) = fusionado.by_type("IfcWindow")
    vano = puesta.FillsVoids[0].RelatingOpeningElement
    assert vano.VoidsElements[0].RelatingBuildingElement.Name == "Pared P-03"
    assert ifcopenshell.util.element.get_container(puesta).Name == "Nivel 01"


def test_el_resultado_no_repite_identificadores():
    _, _, salida = contra_estructuras("b-fusion-limpia")
    fusionado = ifcopenshell.file.from_string(salida.decode())
    guids = [entidad.GlobalId for entidad in fusionado.by_type("IfcRoot")]
    assert len(guids) == len(set(guids))
    assert len(fusionado.by_type("IfcProject")) == 1
    assert len(fusionado.by_type("IfcBuildingStorey")) == 1


def test_unidades_distintas_no_se_mezclan():
    milimetros = (MUESTRAS / "01-version-base.ifc").read_bytes()
    with pytest.raises(FusionNoPosible, match="unidades"):
        fusionar(contenido("00-base"), {"rama": milimetros}, {"x": "rama"})
