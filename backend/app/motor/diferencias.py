"""Diff entre la versión base y una revisión nueva, por GlobalId (el 'git diff' de BuildBranch)."""

from dataclasses import dataclass
from typing import Any

from app.motor.modelo import ElementoIfc

ORDEN_TIPOS = {"agregado": 0, "modificado": 1, "eliminado": 2}


@dataclass(frozen=True)
class Cambio:
    global_id: str
    tipo: str  # agregado · modificado · eliminado
    propiedades: dict[str, Any]  # {"antes": {...} | None, "despues": {...} | None, "campos": [...]}

    def a_fila(self, revision_id: str) -> dict:
        return {
            "revision_id": revision_id,
            "global_id": self.global_id,
            "tipo": self.tipo,
            "propiedades": self.propiedades,
        }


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
                    {"antes": antes, "despues": despues, "campos": campos},
                )
            )
    return sorted(cambios, key=lambda c: (ORDEN_TIPOS[c.tipo], c.global_id))
