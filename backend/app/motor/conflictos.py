"""Comparación de tres estados: base, versión principal y rama (la propuesta).

Conflicto es lo que impide juntar dos ramas sin preguntar:
- mismo_elemento: las dos cambiaron el mismo objeto de forma distinta.
- eliminado_modificado: una lo eliminó y la otra lo modificó.
- colision: un objeto que movió o agregó la rama cruza uno que movió o agregó la principal.

Todo es puro (sin base de datos ni IfcOpenShell). Cada conflicto tiene una clave estable
con la que se guarda la elección de la persona.
"""

from dataclasses import dataclass
from math import dist
from typing import Any

from app.motor.choques import TOLERANCIA_M, _zona, cambia_geometria, penetracion
from app.motor.diferencias import Cambio, comparar
from app.motor.modelo import ElementoIfc, distancia

Modelo = dict[str, ElementoIfc]

PRINCIPAL = "principal"
RAMA = "rama"
AMBOS = "ambos"


def _resumen(modelo: Modelo, global_id: str) -> dict[str, Any] | None:
    elemento = modelo.get(global_id)
    return elemento.resumen() if elemento else None


@dataclass(frozen=True)
class Conflicto:
    clave: str
    tipo: str  # mismo_elemento · eliminado_modificado · colision
    global_id: str  # el objeto de la rama (o el compartido)
    otro_global_id: str | None  # en una colisión, el objeto de la principal
    titulo: str
    explicacion: str
    opciones: tuple[str, ...]
    base: dict[str, Any] | None
    principal: dict[str, Any] | None
    rama: dict[str, Any] | None
    penetracion_mm: int | None = None
    zona: list[float] | None = None


@dataclass(frozen=True)
class Analisis:
    conflictos: list[Conflicto]
    mios: list[Cambio]  # lo que cambió la rama respecto a la base
    suyos: list[Cambio]  # lo que cambió la principal respecto a la base


_VERBOS = {
    "agregado": "se agregó",
    "eliminado": "se eliminó",
    "movido": "se movió",
    "redimensionado": "cambió de tamaño",
    "datos": "cambió de datos",
}


def _que_hizo(cambio: Cambio) -> str:
    claves = cambio.propiedades.get("clases") or [cambio.tipo]
    frases = []
    for clave in claves:
        frase = _VERBOS[clave]
        if clave == "movido":
            antes, despues = (cambio.propiedades[k]["posicion"] for k in ("antes", "despues"))
            frase += f" {distancia(dist(antes, despues))}"
        frases.append(frase)
    return " y ".join(frases)


def _nombre(*elementos: ElementoIfc | None) -> str:
    return next((e.etiqueta for e in elementos if e is not None), "Elemento")


def _directos(base: Modelo, principal: Modelo, rama: Modelo, mios, suyos) -> list[Conflicto]:
    de_principal = {c.global_id: c for c in suyos}
    conflictos = []
    for mio in mios:
        suyo = de_principal.get(mio.global_id)
        gid = mio.global_id
        if suyo is None or _resumen(principal, gid) == _resumen(rama, gid):
            continue
        borrado = "eliminado" in (mio.tipo, suyo.tipo)
        tipo = "eliminado_modificado" if borrado else "mismo_elemento"
        nombre = _nombre(rama.get(gid), principal.get(gid), base.get(gid))
        conflictos.append(
            Conflicto(
                clave=f"{tipo}:{gid}",
                tipo=tipo,
                global_id=gid,
                otro_global_id=None,
                titulo=nombre,
                explicacion=(
                    f"En el modelo oficial ya {_que_hizo(suyo)}. "
                    f"En esta propuesta {_que_hizo(mio)}."
                ),
                opciones=(PRINCIPAL, RAMA),
                base=_resumen(base, gid),
                principal=_resumen(principal, gid),
                rama=_resumen(rama, gid),
            )
        )
    return conflictos


def _colisiones(base, principal, rama, mios, suyos, compartidos: set[str]) -> list[Conflicto]:
    mis_nuevos = [rama[c.global_id] for c in mios if cambia_geometria(c)]
    sus_nuevos = [principal[c.global_id] for c in suyos if cambia_geometria(c)]
    conflictos = []
    for mio in mis_nuevos:
        for suyo in sus_nuevos:
            a, b = mio.global_id, suyo.global_id
            if a == b or {a, b} & compartidos:
                continue
            metros = penetracion(mio.bbox, suyo.bbox)
            if metros <= TOLERANCIA_M:
                continue
            en_base = base.get(a), base.get(b)
            if all(en_base) and penetracion(en_base[0].bbox, en_base[1].bbox) > TOLERANCIA_M:
                continue  # ya se cruzaban antes de que existieran las ramas
            mm = round(metros * 1000)
            conflictos.append(
                Conflicto(
                    clave=f"colision:{a}:{b}",
                    tipo="colision",
                    global_id=a,
                    otro_global_id=b,
                    titulo=f"{mio.etiqueta} contra {suyo.etiqueta}",
                    explicacion=(
                        f"{mio.etiqueta} atraviesa {suyo.etiqueta}, que ya está en el "
                        f"modelo oficial (se meten {distancia(metros)})."
                    ),
                    opciones=(PRINCIPAL, RAMA, AMBOS),
                    base=_resumen(base, a),
                    principal=suyo.resumen(),
                    rama=mio.resumen(),
                    penetracion_mm=mm,
                    zona=_zona(mio.bbox, suyo.bbox),
                )
            )
    return conflictos


def analizar(base: Modelo, principal: Modelo, rama: Modelo) -> Analisis:
    mios, suyos = comparar(base, rama), comparar(base, principal)
    directos = _directos(base, principal, rama, mios, suyos)
    compartidos = {c.global_id for c in mios} & {c.global_id for c in suyos}
    colisiones = _colisiones(base, principal, rama, mios, suyos, compartidos)
    conflictos = sorted(directos, key=lambda c: c.clave) + sorted(colisiones, key=lambda c: c.clave)
    return Analisis(conflictos, mios, suyos)


@dataclass(frozen=True)
class Plan:
    operaciones: dict[str, str | None]  # global_id -> "rama", "base" o None (eliminar)
    esperado: Modelo  # cómo debe quedar el modelo fusionado
    pendientes: list[str]  # claves de conflictos sin elegir


def planear(
    base: Modelo, principal: Modelo, rama: Modelo, analisis: Analisis, elecciones: dict[str, str]
) -> Plan:
    """Convierte las elecciones en operaciones sobre la versión principal."""
    pendientes = [c.clave for c in analisis.conflictos if elecciones.get(c.clave) not in c.opciones]

    descartados: set[str] = set()  # cambios de la rama que no se aplican
    for conflicto in analisis.conflictos:
        if elecciones.get(conflicto.clave) == PRINCIPAL:
            descartados.add(conflicto.global_id)

    de_principal = {c.global_id for c in analisis.suyos}
    operaciones: dict[str, str | None] = {}
    for cambio in analisis.mios:
        gid = cambio.global_id
        if gid in descartados:
            continue
        # Si las dos hicieron lo mismo, la principal ya lo tiene.
        if gid in de_principal and _resumen(principal, gid) == _resumen(rama, gid):
            continue
        operaciones[gid] = None if gid not in rama else RAMA

    # "Quedarnos con la propuesta" en una colisión devuelve el objeto de la principal
    # a como estaba en la base (o lo quita si era nuevo).
    for conflicto in analisis.conflictos:
        if (
            conflicto.tipo == "colision"
            and elecciones.get(conflicto.clave) == RAMA
            and conflicto.global_id not in descartados
        ):
            otro = conflicto.otro_global_id
            operaciones[otro] = "base" if otro in base else None

    esperado = dict(principal)
    for gid, fuente in operaciones.items():
        if fuente is None:
            esperado.pop(gid, None)
        else:
            esperado[gid] = rama[gid] if fuente == RAMA else base[gid]
    return Plan(operaciones, esperado, pendientes)


def _igual(a: ElementoIfc | None, b: ElementoIfc | None) -> bool:
    if a is None or b is None:
        return a is b
    uno, otro = a.resumen(), b.resumen()
    for clave in ("posicion", "dimensiones"):
        x, y = uno.pop(clave), otro.pop(clave)
        if x is None or y is None:
            if x != y:
                return False
        elif any(abs(i - j) > 0.0015 for i, j in zip(x, y, strict=True)):
            return False  # más de 1 mm: no es redondeo
    return uno == otro


def diferencias_con_lo_esperado(esperado: Modelo, obtenido: Modelo) -> list[str]:
    """Verificación del IFC fusionado: GlobalIds que no quedaron como se eligió."""
    return sorted(
        gid
        for gid in esperado.keys() | obtenido.keys()
        if not _igual(esperado.get(gid), obtenido.get(gid))
    )
