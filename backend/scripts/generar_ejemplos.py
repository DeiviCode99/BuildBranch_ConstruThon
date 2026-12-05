"""Genera los IFC de samples/conflictos/: un modelo base y una rama por cada caso.

    python -m scripts.generar_ejemplos

Orden sugerido para la demo: aprobar primero `a-estructuras` y después abrir las demás:
- b-fusion-limpia      -> se fusiona sola
- c-mismo-objeto       -> conflicto: las dos mueven la pared P-02
- d-eliminado          -> conflicto: elimina la viga V-12 que A cambió de material
- e-colision           -> conflicto: su ducto D-01 cruza la columna C-01 que A agregó

Los GlobalId salen del nombre de cada objeto, así que regenerar no cambia la identidad.
"""

import hashlib
from dataclasses import dataclass, replace
from pathlib import Path

import ifcopenshell
import ifcopenshell.guid

CARPETA = Path(__file__).resolve().parents[2] / "samples" / "conflictos"


@dataclass(frozen=True)
class Pieza:
    clase: str
    nombre: str
    codigo: str
    esquina: tuple[float, float, float]  # metros: esquina mínima
    tamano: tuple[float, float, float]  # metros: largo en x, y, z
    material: str
    nivel: str = "Nivel 01"


BASE = [
    Pieza("IfcWall", "Pared P-01", "P-01", (0.0, 0.0, 0.0), (6.0, 0.2, 2.5), "Ladrillo"),
    Pieza("IfcWall", "Pared P-02", "P-02", (3.0, 1.0, 0.0), (0.2, 3.0, 2.5), "Ladrillo"),
    Pieza("IfcWall", "Pared P-03", "P-03", (0.0, 5.0, 0.0), (6.0, 0.2, 2.5), "Ladrillo"),
    Pieza("IfcBeam", "Viga V-12", "V-12", (0.0, 2.35, 2.575), (6.0, 0.3, 0.45), "Concreto"),
    Pieza("IfcPipeSegment", "Tuberia B-04", "B-04", (2.2, 1.0, 2.1), (0.12, 3.0, 0.12), "PVC"),
]


def _guid(texto: str) -> str:
    return ifcopenshell.guid.compress(hashlib.md5(texto.encode()).hexdigest())


def escribir(piezas: list[Pieza], ruta: Path) -> None:
    f = ifcopenshell.file(schema="IFC4")

    def punto(*xyz):
        return f.createIfcCartesianPoint([float(v) for v in xyz])

    def lugar(origen=(0.0, 0.0, 0.0), relativo=None):
        return f.createIfcLocalPlacement(relativo, f.createIfcAxis2Placement3D(punto(*origen)))

    def raiz(clase, clave, nombre=None, **datos):
        return f.create_entity(clase, GlobalId=_guid(clave), Name=nombre, **datos)

    metro = f.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE")
    contexto = f.createIfcGeometricRepresentationContext(
        None, "Model", 3, 1e-5, f.createIfcAxis2Placement3D(punto(0, 0, 0)), None
    )
    cuerpo = f.createIfcGeometricRepresentationSubContext(
        "Body", "Model", None, None, None, None, contexto, None, "MODEL_VIEW", None
    )
    proyecto = raiz(
        "IfcProject",
        "proyecto",
        "BuildBranch - Conflictos",
        UnitsInContext=f.createIfcUnitAssignment([metro]),
        RepresentationContexts=[contexto],
    )
    sitio = raiz("IfcSite", "sitio", "Sitio", ObjectPlacement=lugar())
    edificio = raiz(
        "IfcBuilding",
        "edificio",
        "Edificio",
        ObjectPlacement=lugar((0, 0, 0), sitio.ObjectPlacement),
    )
    raiz("IfcRelAggregates", "agrega-Sitio", RelatingObject=proyecto, RelatedObjects=[sitio])
    raiz("IfcRelAggregates", "agrega-Edificio", RelatingObject=sitio, RelatedObjects=[edificio])
    niveles = {
        nombre: raiz(
            "IfcBuildingStorey",
            "nivel" if nombre == "Nivel 01" else nombre,
            nombre,
            ObjectPlacement=lugar((0, 0, 0), edificio.ObjectPlacement),
        )
        for nombre in dict.fromkeys(p.nivel for p in piezas)
    }
    raiz(
        "IfcRelAggregates",
        "agrega-Nivel 01",
        RelatingObject=edificio,
        RelatedObjects=list(niveles.values()),
    )

    materiales: dict[str, list] = {}
    elementos: dict[str, list] = {nombre: [] for nombre in niveles}
    for pieza in piezas:
        dx, dy, dz = pieza.tamano
        perfil = f.createIfcRectangleProfileDef(
            "AREA",
            None,
            f.createIfcAxis2Placement2D(f.createIfcCartesianPoint([dx / 2, dy / 2])),
            dx,
            dy,
        )
        solido = f.createIfcExtrudedAreaSolid(
            perfil,
            f.createIfcAxis2Placement3D(punto(0, 0, 0)),
            f.createIfcDirection([0.0, 0.0, 1.0]),
            dz,
        )
        forma = f.createIfcShapeRepresentation(cuerpo, "Body", "SweptSolid", [solido])
        elemento = raiz(
            pieza.clase,
            pieza.codigo,
            pieza.nombre,
            ObjectPlacement=lugar(pieza.esquina, niveles[pieza.nivel].ObjectPlacement),
            Representation=f.createIfcProductDefinitionShape(None, None, [forma]),
            Tag=pieza.codigo,
        )
        elementos[pieza.nivel].append(elemento)
        materiales.setdefault(pieza.material, []).append(elemento)

    for nombre, nivel in niveles.items():
        raiz(
            "IfcRelContainedInSpatialStructure",
            "contenidos" if nombre == "Nivel 01" else f"contenidos-{nombre}",
            RelatingStructure=nivel,
            RelatedElements=elementos[nombre],
        )
    for nombre, usados in materiales.items():
        raiz(
            "IfcRelAssociatesMaterial",
            f"material-{nombre}",
            RelatedObjects=usados,
            RelatingMaterial=f.createIfcMaterial(nombre),
        )
    ruta.write_text(f.to_string(), encoding="utf-8")


def cambiar(piezas: list[Pieza], codigo: str, **datos) -> list[Pieza]:
    return [replace(p, **datos) if p.codigo == codigo else p for p in piezas]


def quitar(piezas: list[Pieza], codigo: str) -> list[Pieza]:
    return [p for p in piezas if p.codigo != codigo]


COLUMNA = Pieza("IfcColumn", "Columna C-01", "C-01", (0.8, 3.8, 0.0), (0.4, 0.4, 2.5), "Concreto")
DUCTO = Pieza("IfcDuctSegment", "Ducto D-01", "D-01", (0.9, 3.0, 1.4), (0.2, 1.8, 0.2), "Acero")
ANTEPECHO = Pieza("IfcWall", "Pared P-04", "P-04", (4.5, 1.0, 0.0), (0.2, 3.0, 1.0), "Drywall")


def modelos() -> dict[str, list[Pieza]]:
    estructuras = cambiar(BASE, "P-02", esquina=(3.5, 1.0, 0.0))
    estructuras = cambiar(estructuras, "V-12", material="Acero") + [COLUMNA]
    return {
        "00-base": BASE,
        "a-estructuras": estructuras,
        "b-fusion-limpia": cambiar(BASE, "P-03", material="Bloque") + [ANTEPECHO],
        "c-mismo-objeto": cambiar(BASE, "P-02", esquina=(4.0, 1.0, 0.0)),
        "d-eliminado": quitar(BASE, "V-12"),
        "e-colision": BASE + [DUCTO],
    }


def main() -> None:
    CARPETA.mkdir(parents=True, exist_ok=True)
    for nombre, piezas in modelos().items():
        escribir(piezas, CARPETA / f"{nombre}.ifc")
        print(f"{nombre}.ifc  ({len(piezas)} elementos)")


if __name__ == "__main__":
    main()
