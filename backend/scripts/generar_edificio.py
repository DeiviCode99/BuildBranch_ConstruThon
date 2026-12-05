"""Genera samples/edificio/: un edificio de tres niveles para probar la fusión a mano.

    python -m scripts.generar_edificio

El Nivel 03 no tiene techo y su fachada es un antepecho bajo, así que todos los cambios se
ven desde el visor. Orden: subir `1-edificio-v1`, crear las propuestas 2, 3, 4 y 5, y
aprobar primero la 2.
"""

from pathlib import Path

from scripts.generar_ejemplos import Pieza, cambiar, escribir

CARPETA = Path(__file__).resolve().parents[2] / "samples" / "edificio"
ALTURA = 3.0  # de un nivel al siguiente
LOSA = 0.2


def _nivel(numero: int) -> list[Pieza]:
    nivel = f"Nivel 0{numero}"
    z = (numero - 1) * ALTURA
    arriba = z + LOSA
    alto = ALTURA - LOSA

    def pieza(clase, nombre, codigo, x, y, dx, dy, material, base=arriba, dz=alto):
        etiqueta = f"{codigo}{numero:02d}"
        return Pieza(
            clase, f"{nombre} {etiqueta}", etiqueta, (x, y, base), (dx, dy, dz), material, nivel
        )

    columnas = [
        Pieza(
            "IfcColumn",
            f"Columna C-{numero}{i:02d}",
            f"C-{numero}{i:02d}",
            (x, y, arriba),
            (0.4, 0.4, alto),
            "Concreto",
            nivel,
        )
        for i, (x, y) in enumerate(
            [(0.3, 0.3), (5.8, 0.3), (11.3, 0.3), (0.3, 7.3), (5.8, 7.3), (11.3, 7.3)], start=1
        )
    ]
    return [
        pieza("IfcSlab", "Losa", "L-", 0.0, 0.0, 12.0, 8.0, "Concreto", base=z, dz=LOSA),
        pieza("IfcWall", "Muro posterior", "MP-", 0.0, 7.8, 12.0, 0.2, "Ladrillo"),
        pieza("IfcWall", "Muro izquierdo", "MI-", 0.0, 0.2, 0.2, 7.6, "Ladrillo"),
        pieza("IfcWall", "Muro derecho", "MD-", 11.8, 0.2, 0.2, 7.6, "Ladrillo"),
        pieza("IfcWall", "Antepecho frontal", "AF-", 0.0, 0.0, 12.0, 0.15, "Concreto", dz=0.9),
        pieza("IfcWall", "Pared divisoria", "P-", 4.0, 1.5, 0.15, 4.0, "Drywall"),
        *columnas,
    ]


V1 = [pieza for numero in (1, 2, 3) for pieza in _nivel(numero)]

# Todo lo que cambia ocurre en el Nivel 03 (piso a los 6,2 m)
PISO = 2 * ALTURA + LOSA
COLUMNA_NUEVA = Pieza(
    "IfcColumn", "Columna C-310", "C-310", (8.0, 5.5, PISO), (0.4, 0.4, 2.8), "Concreto", "Nivel 03"
)
DUCTO = Pieza(
    "IfcDuctSegment",
    "Ducto D-301",
    "D-301",
    (7.0, 5.6, PISO + 2.2),
    (2.4, 0.2, 0.2),
    "Acero",
    "Nivel 03",
)
MESON = Pieza(
    "IfcWall", "Meson M-301", "M-301", (9.0, 2.0, PISO), (2.0, 0.6, 0.9), "Madera", "Nivel 03"
)


def _mover_divisoria(x: float) -> list[Pieza]:
    return cambiar(V1, "P-03", esquina=(x, 1.5, PISO))


def modelos() -> dict[str, list[Pieza]]:
    return {
        "1-edificio-v1": V1,
        "2-aprobar-primero": _mover_divisoria(5.0) + [COLUMNA_NUEVA],
        "3-conflicto-misma-pared": _mover_divisoria(2.5),
        "4-conflicto-colision": V1 + [DUCTO],
        "5-sin-conflicto": V1 + [MESON],
    }


def main() -> None:
    CARPETA.mkdir(parents=True, exist_ok=True)
    for nombre, piezas in modelos().items():
        escribir(piezas, CARPETA / f"{nombre}.ifc")
        print(f"{nombre}.ifc  ({len(piezas)} elementos)")


if __name__ == "__main__":
    main()
