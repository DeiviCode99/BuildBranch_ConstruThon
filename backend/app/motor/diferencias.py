"""Diff entre la versión base y una revisión nueva, por GlobalId (el 'git diff' de BuildBranch)."""

from dataclasses import dataclass
from typing import Any

from app.motor.modelo import ElementoIfc

ORDEN_TIPOS = {"agregado": 0, "modificado": 1, "eliminado": 2}
MARGEN_M = 0.0011  # 1 mm, con holgura para el redondeo


@dataclass(frozen=True)
class Cambio:
    global_id: str
    tipo: str  # agregado · modificado · eliminado
    # {"antes": {...} | None, "despues": {...} | None, "campos": [...], "clases": [...]}
    propiedades: dict[str, Any]

    def a_fila(self, revision_id: str) -> dict:
        return {
            "revision_id": revision_id,
            "global_id": self.global_id,
            "tipo": self.tipo,
            "propiedades": self.propiedades,
        }


def clasificar(antes: dict, despues: dict, campos: list[str]) -> list[str]:
    """Qué le pasó a un elemento modificado: movido, redimensionado y/o datos."""
    clases = []
    posiciones = antes.get("posicion"), despues.get("posicion")
    medidas = antes.get("dimensiones"), despues.get("dimensiones")
    if all(posiciones):
        # Estirar un muro por un extremo corre su centro la mitad de lo que creció:
        # solo es "movido" si el centro se corrió más que eso.
        crecio = [0.0, 0.0, 0.0]
        if all(medidas):
            crecio = [abs(medidas[1][i] - medidas[0][i]) / 2 for i in range(3)]
        if any(abs(posiciones[1][i] - posiciones[0][i]) > crecio[i] + MARGEN_M for i in range(3)):
            clases.append("movido")
    if "dimensiones" in campos:
        clases.append("redimensionado")
    if set(campos) - {"posicion", "dimensiones"}:
        clases.append("datos")
    return clases or ["redimensionado"]


def comparar(base: dict[str, ElementoIfc], nuevo: dict[str, ElementoIfc]) -> list[Cambio]:
    """Qué se agregó, qué se eliminó y qué se modificó (con los campos que cambiaron)."""
    cambios: list[Cambio] = []
    for global_id in nuevo.keys() - base.keys():
        cambios.append(
            Cambio(global_id, "agregado", {"antes": None, "despues": nuevo[global_id].resumen()})
        )
    for global_id in base.keys() - nuevo.keys():
        cambios.append(
            Cambio(global_id, "eliminado", {"antes": base[global_id].resumen(), "despues": None})
        )
    for global_id in base.keys() & nuevo.keys():
        antes, despues = base[global_id].resumen(), nuevo[global_id].resumen()
        campos = sorted(clave for clave in despues if antes[clave] != despues[clave])
        if campos:
            cambios.append(
                Cambio(
                    global_id,
                    "modificado",
                    {
                        "antes": antes,
                        "despues": despues,
                        "campos": campos,
                        "clases": clasificar(antes, despues, campos),
                    },
                )
            )
    return sorted(cambios, key=lambda c: (ORDEN_TIPOS[c.tipo], c.global_id))
