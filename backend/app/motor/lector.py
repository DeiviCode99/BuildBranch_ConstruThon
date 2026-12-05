"""Lee un IFC con IfcOpenShell y lo convierte en ElementoIfc (datos + caja envolvente).

IfcOpenShell se importa dentro de la función: así la API arranca y el resto del motor
se prueba aunque la librería no esté instalada en la máquina.
"""

import logging
import multiprocessing
from typing import Any

from app.motor.modelo import Caja, ElementoIfc

log = logging.getLogger(__name__)

TIPOS_EXCLUIDOS = ("IfcFeatureElement", "IfcVirtualElement")  # vanos, elementos virtuales


class IfcInvalido(ValueError):
    """El archivo no se pudo abrir como IFC."""


def _a_json(valor: Any) -> Any:
    if isinstance(valor, dict):
        return {str(k): _a_json(v) for k, v in valor.items() if k != "id"}
    if isinstance(valor, list | tuple):
        return [_a_json(v) for v in valor]
    if valor is None or isinstance(valor, bool | int | float | str):
        return valor
    return str(valor)


def _material(elemento) -> str | None:
    import ifcopenshell.util.element as util

    material = util.get_material(elemento, should_skip_usage=True)
    if material is None:
        return None
    for atributo in ("Name", "LayerSetName", "MaterialSetName"):
        nombre = getattr(material, atributo, None)
        if nombre:
            return nombre
    return material.is_a()


def _nivel(elemento) -> str | None:
    import ifcopenshell.util.element as util

    contenedor = util.get_container(elemento)
    return getattr(contenedor, "Name", None) if contenedor else None


def _cajas(modelo, elementos) -> dict[str, Caja]:
    """Caja de cada elemento en metros y coordenadas globales, con el iterador de geometría."""
    import ifcopenshell.geom
    import numpy as np

    if not elementos:
        return {}
    ajustes = ifcopenshell.geom.settings()
    ajustes.set("use-world-coords", True)
    hilos = max(1, min(4, multiprocessing.cpu_count()))
    iterador = ifcopenshell.geom.iterator(ajustes, modelo, hilos, include=elementos)

    cajas: dict[str, Caja] = {}
    if not iterador.initialize():
        return cajas
    while True:
        forma = iterador.get()
        vertices = np.asarray(forma.geometry.verts, dtype=float).reshape(-1, 3)
        if len(vertices):
            minimos, maximos = vertices.min(axis=0), vertices.max(axis=0)
            cajas[forma.guid] = tuple(float(v) for v in (*minimos, *maximos))
        if not iterador.next():
            break
    return cajas


def leer_elementos(contenido: bytes) -> list[ElementoIfc]:
    import ifcopenshell
    import ifcopenshell.util.element as util

    # Con un archivo que no es IFC, from_string no siempre falla: devuelve un modelo sin
    # esquema y el error ("No schema loaded") aparece al consultarlo. Por eso by_type
    # va dentro del mismo try.
    try:
        modelo = ifcopenshell.file.from_string(contenido.decode("utf-8", errors="replace"))
        todos = modelo.by_type("IfcElement")
    except Exception as error:  # IfcOpenShell lanza RuntimeError/OSError según la versión
        raise IfcInvalido("El archivo no es un IFC válido (formato STEP .ifc).") from error

    elementos = [e for e in todos if not any(e.is_a(tipo) for tipo in TIPOS_EXCLUIDOS)]
    try:
        cajas = _cajas(modelo, elementos)
    except Exception:  # sin geometría el diff por datos sigue sirviendo
        log.exception("No se pudo calcular la geometría del IFC")
        cajas = {}

    return [
        ElementoIfc.crear(
            global_id=e.GlobalId,
            tipo_ifc=e.is_a(),
            nombre=e.Name,
            codigo=getattr(e, "Tag", None),
            nivel=_nivel(e),
            material=_material(e),
            propiedades=_a_json(util.get_psets(e)),
            bbox=cajas.get(e.GlobalId),
        )
        for e in elementos
    ]
