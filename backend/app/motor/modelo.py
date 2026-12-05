"""Un elemento de un modelo IFC, tal como lo usa el motor (sin depender de IfcOpenShell)."""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

# Caja envolvente en metros, coordenadas globales: (min_x, min_y, min_z, max_x, max_y, max_z)
Caja = tuple[float, float, float, float, float, float]

DECIMALES_MM = 3  # 3 decimales en metros = 1 mm


def _redondear(valores) -> list[float]:
    return [round(v, DECIMALES_MM) for v in valores]

# Cómo se dice cada tipo IFC cuando el objeto no trae nombre
TIPOS = {
    "IfcWall": "Pared",
    "IfcWallStandardCase": "Pared",
    "IfcColumn": "Columna",
    "IfcBeam": "Viga",
    "IfcSlab": "Losa",
    "IfcDoor": "Puerta",
    "IfcWindow": "Ventana",
    "IfcRoof": "Cubierta",
    "IfcStair": "Escalera",
    "IfcPipeSegment": "Tubería",
    "IfcDuctSegment": "Ducto",
}


def nombre_visible(nombre: str | None, codigo: str | None, tipo_ifc: str | None) -> str:
    """Cómo se nombra un objeto ante una persona: sin GlobalId ni nombres de clase IFC."""
    return nombre or codigo or f"{TIPOS.get(tipo_ifc or '', 'Elemento')} sin nombre"


def distancia(metros: float) -> str:
    """'1,5 m' o '20 cm'."""
    if metros >= 0.995:
        return f"{metros:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " m"
    return f"{round(metros * 100)} cm"


@dataclass(frozen=True)
class ElementoIfc:
    global_id: str
    tipo_ifc: str
    nombre: str | None
    codigo: str | None
    nivel: str | None
    material: str | None
    propiedades: dict[str, Any]
    bbox: Caja | None
    huella: str = field(default="", compare=False)

    @classmethod
    def crear(cls, **datos) -> "ElementoIfc":
        """Crea el elemento y calcula su huella (cambia si cambia cualquier dato relevante)."""
        provisional = cls(**datos)
        return cls(**datos, huella=provisional._calcular_huella())

    @classmethod
    def desde_fila(cls, fila: dict) -> "ElementoIfc":
        bbox = fila.get("bbox")
        return cls(
            global_id=fila["global_id"],
            tipo_ifc=fila["tipo_ifc"],
            nombre=fila.get("nombre"),
            codigo=fila.get("codigo"),
            nivel=fila.get("nivel"),
            material=fila.get("material"),
            propiedades=fila.get("propiedades") or {},
            bbox=tuple(bbox) if bbox else None,
            huella=fila.get("huella") or "",
        )

    def a_fila(self, revision_id: str) -> dict:
        return {
            "revision_id": revision_id,
            "global_id": self.global_id,
            "tipo_ifc": self.tipo_ifc,
            "nombre": self.nombre,
            "codigo": self.codigo,
            "nivel": self.nivel,
            "material": self.material,
            "propiedades": self.propiedades,
            "huella": self.huella,
            "bbox": list(self.bbox) if self.bbox else None,
        }

    @property
    def posicion(self) -> list[float] | None:
        """Centro de la caja, en metros y redondeado al milímetro."""
        if self.bbox is None:
            return None
        return _redondear((self.bbox[i] + self.bbox[i + 3]) / 2 for i in range(3))

    @property
    def dimensiones(self) -> list[float] | None:
        """Largo de la caja en x, y, z, en metros y redondeado al milímetro."""
        if self.bbox is None:
            return None
        return _redondear(self.bbox[i + 3] - self.bbox[i] for i in range(3))

    @property
    def etiqueta(self) -> str:
        """Cómo se nombra el elemento ante una persona: 'Viga V-12'."""
        return nombre_visible(self.nombre, self.codigo, self.tipo_ifc)

    def resumen(self) -> dict[str, Any]:
        """Datos que se muestran en el antes/después de un cambio."""
        return {
            "tipo_ifc": self.tipo_ifc,
            "nombre": self.nombre,
            "codigo": self.codigo,
            "nivel": self.nivel,
            "material": self.material,
            "propiedades": self.propiedades,
            "posicion": self.posicion,
            "dimensiones": self.dimensiones,
        }

    def _calcular_huella(self) -> str:
        datos = self.resumen()
        texto = json.dumps(datos, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha1(texto.encode("utf-8")).hexdigest()
