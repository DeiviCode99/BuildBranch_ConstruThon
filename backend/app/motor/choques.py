"""Choques entre elementos, con cajas envolventes alineadas a los ejes (AABB).

Es una detección gruesa a propósito: rápida, explicable y suficiente para la demo.
Solo se revisan los elementos que la revisión cambió: un choque que ya estaba en la
versión base no es culpa de la propuesta.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from app.motor.diferencias import Cambio
from app.motor.modelo import Caja, ElementoIfc, distancia, nombre_visible

TOLERANCIA_M = 0.010  # menos de 10 mm de solape se considera contacto, no choque
GRAVE_M = 0.050  # más de 50 mm de penetración es severidad alta
TIPOS_CON_GEOMETRIA_NUEVA = {"agregado", "modificado"}


@dataclass(frozen=True)
class Choque:
    global_id: str
    regla: str  # interferencia · mismo_elemento · interferencia_entre_propuestas
    severidad: str  # baja · media · alta
    propiedades: dict[str, Any]
    explicacion: str

    def a_fila(self, proyecto_id: str, revision_a: str, revision_b: str) -> dict:
        return {
            "proyecto_id": proyecto_id,
            "revision_a": revision_a,
            "revision_b": revision_b,
            "global_id": self.global_id,
            "severidad": self.severidad,
            "regla": self.regla,
            "propiedades": self.propiedades,
            "explicacion": self.explicacion,
        }


def penetracion(a: Caja | None, b: Caja | None) -> float:
    """Cuánto se meten dos cajas una en la otra (el menor solape de los tres ejes), en metros."""
    if a is None or b is None:
        return 0.0
    return min(min(a[i + 3], b[i + 3]) - max(a[i], b[i]) for i in range(3))


def _zona(a: Caja, b: Caja) -> list[float]:
    minimos = [max(a[i], b[i]) for i in range(3)]
    maximos = [min(a[i + 3], b[i + 3]) for i in range(3)]
    return [round(v, 3) for v in minimos + maximos]


def _chocan(a: ElementoIfc | None, b: ElementoIfc | None) -> bool:
    return a is not None and b is not None and penetracion(a.bbox, b.bbox) > TOLERANCIA_M


def _choque_espacial(
    elemento: ElementoIfc, otro: ElementoIfc, regla: str, explicacion: str
) -> Choque:
    metros = penetracion(elemento.bbox, otro.bbox)
    mm = round(metros * 1000)
    return Choque(
        global_id=elemento.global_id,
        regla=regla,
        severidad="alta" if metros > GRAVE_M else "media",
        propiedades={
            "elemento": elemento.etiqueta,
            "con": otro.global_id,
            "con_etiqueta": otro.etiqueta,
            "penetracion_mm": mm,
            "zona": _zona(elemento.bbox, otro.bbox),
        },
        explicacion=explicacion.format(
            elemento=elemento.etiqueta, otro=otro.etiqueta, cuanto=distancia(metros)
        ),
    )


def _con_geometria_nueva(cambios: Iterable[Cambio], modelo: dict[str, ElementoIfc]):
    for cambio in cambios:
        elemento = modelo.get(cambio.global_id)
        if cambio.tipo in TIPOS_CON_GEOMETRIA_NUEVA and elemento and elemento.bbox:
            yield elemento


def interferencias(
    nuevo: dict[str, ElementoIfc], base: dict[str, ElementoIfc], cambios: list[Cambio]
) -> list[Choque]:
    """Elementos que la revisión agregó o movió y que ahora atraviesan a otro del modelo."""
    choques: list[Choque] = []
    vistos: set[frozenset[str]] = set()
    for elemento in _con_geometria_nueva(cambios, nuevo):
        for otro in nuevo.values():
            par = frozenset((elemento.global_id, otro.global_id))
            if otro is elemento or par in vistos or not _chocan(elemento, otro):
                continue
            vistos.add(par)
            if _chocan(base.get(elemento.global_id), base.get(otro.global_id)):
                continue  # ya chocaban en la versión base
            choques.append(
                _choque_espacial(
                    elemento,
                    otro,
                    "interferencia",
                    "{elemento} se cruza con {otro} (se meten {cuanto}).",
                )
            )
    return sorted(choques, key=lambda c: (c.global_id, c.propiedades["con"]))


def _etiqueta_de(cambio: Cambio) -> str:
    datos = cambio.propiedades["despues"] or cambio.propiedades["antes"]
    return nombre_visible(datos.get("nombre"), datos.get("codigo"), datos.get("tipo_ifc"))


def cambia_geometria(cambio: Cambio) -> bool:
    """Si el cambio puede crear una colisión: algo nuevo, movido o redimensionado."""
    if cambio.tipo == "agregado":
        return True
    campos = cambio.propiedades.get("campos", [])
    return cambio.tipo == "modificado" and bool({"posicion", "dimensiones"} & set(campos))


def _geometria_nueva(cambios: list[Cambio], modelo: dict[str, ElementoIfc]) -> list[ElementoIfc]:
    return [modelo[c.global_id] for c in cambios if cambia_geometria(c) and c.global_id in modelo]


def entre_propuestas(
    mio: dict[str, ElementoIfc],
    mis_cambios: list[Cambio],
    otro: dict[str, ElementoIfc],
    otros_cambios: list[Cambio],
) -> list[Choque]:
    """Conflictos potenciales con otra propuesta abierta.

    Hacer exactamente el mismo cambio no es conflicto, y solo colisiona lo que alguna
    de las dos agregó o movió.
    """
    suyos = {c.global_id: c for c in otros_cambios}
    choques: list[Choque] = []

    for cambio in mis_cambios:
        ajeno = suyos.get(cambio.global_id)
        if ajeno is None or cambio.propiedades["despues"] == ajeno.propiedades["despues"]:
            continue
        borrado = "eliminado" in (cambio.tipo, ajeno.tipo)
        choques.append(
            Choque(
                global_id=cambio.global_id,
                regla="eliminado_modificado" if borrado else "mismo_elemento",
                severidad="alta",
                propiedades={
                    "elemento": _etiqueta_de(cambio),
                    "mi_cambio": cambio.tipo,
                    "su_cambio": ajeno.tipo,
                },
                explicacion=(
                    f"Otra propuesta también cambió {_etiqueta_de(cambio)}. Cuando se "
                    "publique una de las dos, habrá que elegir cuál queda."
                ),
            )
        )

    compartidos = {c.global_id for c in mis_cambios} & suyos.keys()
    mis_nuevos = _geometria_nueva(mis_cambios, mio)
    sus_nuevos = _geometria_nueva(otros_cambios, otro)
    for elemento in mis_nuevos:
        for ajeno in sus_nuevos:
            if {elemento.global_id, ajeno.global_id} & compartidos or not _chocan(elemento, ajeno):
                continue
            choques.append(
                _choque_espacial(
                    elemento,
                    ajeno,
                    "interferencia_entre_propuestas",
                    "{elemento} se cruza con {otro}, que viene en otra propuesta "
                    "(se meten {cuanto}).",
                )
            )
    return sorted(choques, key=lambda c: (c.regla, c.global_id, c.propiedades.get("con", "")))
