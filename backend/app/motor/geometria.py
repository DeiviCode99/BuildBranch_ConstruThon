"""geometria.json: el índice liviano que el visor 3D lee junto al IFC.

El visor dibuja el IFC con web-ifc; este archivo le dice qué pintar de cada color
(agregado, modificado), qué mostrar como fantasma (eliminado) y dónde marcar choques,
todo por GlobalId y con cajas en metros. También sirve de respaldo: con solo las cajas
se puede dibujar un modelo aproximado si el IFC no carga.
"""

from typing import Any

from app.motor.choques import Choque
from app.motor.diferencias import Cambio
from app.motor.modelo import ElementoIfc

VERSION_FORMATO = 1


def _caja(bbox) -> list[float] | None:
    return [round(v, 3) for v in bbox] if bbox else None


def _ficha(elemento: ElementoIfc, cambio: str | None = None) -> dict[str, Any]:
    return {
        "global_id": elemento.global_id,
        "tipo_ifc": elemento.tipo_ifc,
        "nombre": elemento.nombre,
        "nivel": elemento.nivel,
        "bbox": _caja(elemento.bbox),
        "cambio": cambio,
    }


def _con_anterior(ficha: dict, cambio: Cambio | None, base: dict[str, ElementoIfc]) -> dict:
    """Para lo modificado: qué clase de cambio fue y dónde estaba antes (la silueta del visor)."""
    if cambio is None or cambio.tipo != "modificado":
        return ficha
    anterior = base.get(cambio.global_id)
    clases = cambio.propiedades.get("clases", [])
    movio = anterior is not None and {"movido", "redimensionado"} & set(clases)
    return {**ficha, "clases": clases, "antes_bbox": _caja(anterior.bbox) if movio else None}


def _caja_total(elementos) -> list[float] | None:
    cajas = [e.bbox for e in elementos if e.bbox]
    if not cajas:
        return None
    minimos = [min(c[i] for c in cajas) for i in range(3)]
    maximos = [max(c[i + 3] for c in cajas) for i in range(3)]
    return _caja(minimos + maximos)


def armar_geometria(
    revision_id: str,
    nuevo: dict[str, ElementoIfc],
    base: dict[str, ElementoIfc],
    cambios: list[Cambio],
    choques: list[Choque],
) -> dict[str, Any]:
    tipo_de = {c.global_id: c.tipo for c in cambios}
    cambio_de = {c.global_id: c for c in cambios}
    eliminados = [base[c.global_id] for c in cambios if c.tipo == "eliminado"]
    return {
        "version": VERSION_FORMATO,
        "revision_id": revision_id,
        "unidades": "m",
        "caja": _caja_total(nuevo.values()),
        "elementos": [
            _con_anterior(_ficha(e, tipo_de.get(e.global_id)), cambio_de.get(e.global_id), base)
            for e in sorted(nuevo.values(), key=lambda e: e.global_id)
        ],
        "eliminados": [{k: v for k, v in _ficha(e).items() if k != "cambio"} for e in eliminados],
        "choques": [
            {
                "global_id": c.global_id,
                "con": c.propiedades.get("con"),
                "regla": c.regla,
                "severidad": c.severidad,
                "zona": c.propiedades.get("zona"),
                "explicacion": c.explicacion,
            }
            for c in choques
        ],
    }
