"""Une los conflictos (motor.conflictos), las elecciones guardadas y el IFC fusionado.

Los conflictos no se guardan: se calculan cada vez comparando base, principal y la última
revisión. Así nunca quedan viejos. Solo se guardan las elecciones, atadas a la revisión y
a la versión principal que la persona vio.
"""

import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from supabase import Client

from app.motor import conflictos as motor_conflictos
from app.motor.choques import interferencias
from app.motor.diferencias import Cambio, comparar
from app.motor.fusion import FusionNoPosible, fusionar
from app.motor.geometria import armar_geometria
from app.motor.lector import leer_elementos
from app.motor.modelo import ElementoIfc
from app.motor.repositorio import Repositorio
from app.schemas.comunes import Miembro, Rol
from app.schemas.fusion import (
    CambioResumen,
    ConflictoDetalle,
    EstadoFusion,
    ResolucionCrear,
    VistaPrevia,
)
from app.servicios.actividad import registrar_actividad
from app.servicios.archivos import CUBETA, ruta_ifc
from app.servicios.procesamiento import _turnos

logger = logging.getLogger("buildbranch.fusion")

VIGENCIA_ENLACE = 600
ESTADOS_ACTIVOS = ("abierta", "ajustes")


@dataclass
class _Contexto:
    propuesta: dict
    version_principal: dict
    revisiones: dict[str, dict]  # "base", "principal", "rama" -> fila de revisiones
    modelos: dict[str, dict[str, ElementoIfc]]
    analisis: motor_conflictos.Analisis
    resoluciones: dict[str, dict]

    @property
    def requiere_fusion(self) -> bool:
        return self.propuesta["base_version_id"] != self.version_principal["id"]

    def plan(self) -> motor_conflictos.Plan:
        elecciones = {clave: r["eleccion"] for clave, r in self.resoluciones.items()}
        m = self.modelos
        return motor_conflictos.planear(
            m["base"], m["principal"], m["rama"], self.analisis, elecciones
        )


def _una(consulta) -> dict | None:
    filas = consulta.limit(1).execute().data
    return filas[0] if filas else None


def _conflicto(detalle: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detalle)


def _cargar(db: Client, proyecto_id: UUID, propuesta_id: UUID) -> _Contexto:
    propuesta = _una(
        db.table("propuestas")
        .select("*")
        .eq("id", str(propuesta_id))
        .eq("proyecto_id", str(proyecto_id))
    )
    if propuesta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Propuesta no encontrada")
    proyecto = _una(
        db.table("proyectos").select("version_principal_id").eq("id", str(proyecto_id))
    )
    rama = _una(
        db.table("revisiones")
        .select("id, archivo_ruta, estado, numero")
        .eq("propuesta_id", str(propuesta_id))
        .order("numero", desc=True)
    )
    if rama is None or rama["estado"] != "lista":
        raise _conflicto("Todavía estamos revisando el último archivo entregado")

    def version(version_id: str) -> dict:
        fila = _una(db.table("versiones").select("id, numero, revision_id").eq("id", version_id))
        if fila is None:
            raise _conflicto("No se encontró una de las versiones del modelo oficial")
        return fila

    principal = version(proyecto["version_principal_id"])
    base = version(propuesta["base_version_id"])

    def revision(revision_id: str) -> dict:
        return _una(db.table("revisiones").select("id, archivo_ruta").eq("id", revision_id))

    revisiones = {
        "base": revision(base["revision_id"]),
        "principal": revision(principal["revision_id"]),
        "rama": rama,
    }
    repo = Repositorio(db)
    modelos = {nombre: repo.elementos(fila["id"]) for nombre, fila in revisiones.items()}
    if not all(modelos.values()):
        raise _conflicto(
            "Hay un archivo que no se terminó de leer; vuelve a procesarlo e intenta de nuevo"
        )

    resoluciones = (
        db.table("resoluciones")
        .select("clave, eleccion, motivo")
        .eq("revision_id", rama["id"])
        .eq("version_principal_id", principal["id"])
        .execute()
        .data
    )
    return _Contexto(
        propuesta=propuesta,
        version_principal=principal,
        revisiones=revisiones,
        modelos=modelos,
        analisis=motor_conflictos.analizar(
            modelos["base"], modelos["principal"], modelos["rama"]
        ),
        resoluciones={r["clave"]: r for r in resoluciones},
    )


def _puede_decidir(miembro: Miembro, propuesta: dict) -> bool:
    if miembro.rol == Rol.PROPIETARIO:
        return True
    return miembro.rol == Rol.COORDINADOR and propuesta["autor_id"] != str(miembro.usuario_id)


def _resumir(cambios: list[Cambio]) -> list[CambioResumen]:
    def nombre(cambio: Cambio) -> str:
        datos = cambio.propiedades["despues"] or cambio.propiedades["antes"]
        return datos.get("nombre") or datos.get("codigo") or cambio.global_id

    return [
        CambioResumen(
            global_id=c.global_id,
            tipo=c.tipo,
            clases=c.propiedades.get("clases", []),
            nombre=nombre(c),
        )
        for c in cambios
    ]


def estado(db: Client, miembro: Miembro, propuesta_id: UUID) -> EstadoFusion:
    contexto = _cargar(db, miembro.proyecto_id, propuesta_id)
    detalles = []
    for conflicto in contexto.analisis.conflictos:
        elegido = contexto.resoluciones.get(conflicto.clave, {})
        detalles.append(
            ConflictoDetalle(
                **asdict(conflicto),
                eleccion=elegido.get("eleccion"),
                motivo=elegido.get("motivo"),
            )
        )
    return EstadoFusion(
        propuesta_id=propuesta_id,
        version_principal_id=contexto.version_principal["id"],
        version_principal_numero=contexto.version_principal["numero"],
        base_revision_id=contexto.revisiones["base"]["id"],
        principal_revision_id=contexto.revisiones["principal"]["id"],
        rama_revision_id=contexto.revisiones["rama"]["id"],
        requiere_fusion=contexto.requiere_fusion,
        conflictos=detalles,
        pendientes=len(contexto.plan().pendientes),
        cambios_rama=_resumir(contexto.analisis.mios),
        cambios_principal=_resumir(contexto.analisis.suyos),
        puede_resolver=contexto.propuesta["estado"] in ESTADOS_ACTIVOS
        and _puede_decidir(miembro, contexto.propuesta),
    )


def resolver(db: Client, miembro: Miembro, propuesta_id: UUID, datos: ResolucionCrear) -> None:
    contexto = _cargar(db, miembro.proyecto_id, propuesta_id)
    if not _puede_decidir(miembro, contexto.propuesta):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Solo el propietario o un coordinador (que no sea el autor) eligen qué se queda",
        )
    if contexto.propuesta["estado"] not in ESTADOS_ACTIVOS:
        raise _conflicto("La propuesta ya fue decidida")
    visto = (str(datos.revision_id), str(datos.version_principal_id))
    if visto != (contexto.revisiones["rama"]["id"], contexto.version_principal["id"]):
        raise _conflicto("La propuesta o el modelo oficial cambiaron; vuelve a revisarlos")
    conflicto = next((c for c in contexto.analisis.conflictos if c.clave == datos.clave), None)
    if conflicto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esa decisión ya no hace falta")
    if datos.eleccion not in conflicto.opciones:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Esa opción no aplica en este caso"
        )

    db.table("resoluciones").upsert(
        {
            "proyecto_id": str(miembro.proyecto_id),
            "propuesta_id": str(propuesta_id),
            "revision_id": visto[0],
            "version_principal_id": visto[1],
            "clave": datos.clave,
            "eleccion": datos.eleccion,
            "motivo": datos.motivo or None,
            "decidido_por": str(miembro.usuario_id),
        },
        on_conflict="revision_id,version_principal_id,clave",
    ).execute()
    registrar_actividad(
        db,
        miembro.proyecto_id,
        miembro.usuario_id,
        "resolver_conflicto",
        {"propuesta_id": str(propuesta_id), "clave": datos.clave, "eleccion": datos.eleccion},
    )


@dataclass
class _Fusionado:
    ifc: bytes
    elementos: dict[str, ElementoIfc]
    cambios: list[Cambio]  # frente a la versión principal


def _generar(
    db: Client,
    contexto: _Contexto,
    leer: Callable[[bytes], list[ElementoIfc]] = leer_elementos,
) -> _Fusionado:
    plan = contexto.plan()
    if plan.pendientes:
        cuantos = len(plan.pendientes)
        raise _conflicto(
            f"Falta elegir qué se queda en {cuantos} "
            + ("punto" if cuantos == 1 else "puntos")
        )
    cubeta = db.storage.from_(CUBETA)
    archivos = {
        nombre: cubeta.download(fila["archivo_ruta"])
        for nombre, fila in contexto.revisiones.items()
    }
    try:
        with _turnos:
            ifc = fusionar(
                archivos["principal"],
                {"rama": archivos["rama"], "base": archivos["base"]},
                plan.operaciones,
            )
            elementos = {e.global_id: e for e in leer(ifc)}
    except FusionNoPosible as error:
        raise _conflicto(str(error)) from error
    except Exception as error:
        logger.exception("Falló la fusión de la propuesta %s", contexto.propuesta["id"])
        raise _conflicto(
            "No se pudo juntar la propuesta con el modelo oficial. Entrega un archivo hecho "
            "sobre la versión oficial actual."
        ) from error

    distintos = motor_conflictos.diferencias_con_lo_esperado(plan.esperado, elementos)
    if distintos:
        nombres = [
            (plan.esperado.get(g) or elementos[g]).etiqueta for g in distintos[:3]
        ]
        raise _conflicto(
            "El resultado no quedó como se eligió en: " + ", ".join(nombres) + ". "
            "Entrega un archivo hecho sobre la versión oficial actual."
        )
    return _Fusionado(ifc, elementos, comparar(contexto.modelos["principal"], elementos))


def _geometria(revision_id: str, contexto: _Contexto, fusionado: _Fusionado) -> dict:
    principal = contexto.modelos["principal"]
    choques = interferencias(fusionado.elementos, principal, fusionado.cambios)
    return armar_geometria(
        revision_id, fusionado.elementos, principal, fusionado.cambios, choques
    )


def vista_previa(db: Client, miembro: Miembro, propuesta_id: UUID) -> VistaPrevia:
    """El modelo que quedaría si se aprobara ahora, sin crear ninguna versión."""
    contexto = _cargar(db, miembro.proyecto_id, propuesta_id)
    fusionado = _generar(db, contexto)
    carpeta = contexto.revisiones["rama"]["archivo_ruta"].rsplit("/", 1)[0]
    repo = Repositorio(db)
    cubeta = db.storage.from_(CUBETA)
    cubeta.upload(
        f"{carpeta}/previa.ifc",
        fusionado.ifc,
        {"content-type": "application/x-step", "upsert": "true"},
    )
    repo.guardar_geometria(
        f"{carpeta}/previa.json",
        _geometria(contexto.revisiones["rama"]["id"], contexto, fusionado),
    )

    def enlace(nombre: str) -> str:
        return cubeta.create_signed_url(f"{carpeta}/{nombre}", VIGENCIA_ENLACE)["signedURL"]

    return VistaPrevia(
        ifc_url=enlace("previa.ifc"),
        geometria_url=enlace("previa.json"),
        vence_en_segundos=VIGENCIA_ENLACE,
    )


def preparar_aprobacion(db: Client, miembro: Miembro, propuesta_id: UUID) -> dict | None:
    """Si aprobar exige fusionar, genera y guarda el IFC fusionado.

    Devuelve los parámetros extra para decidir_propuesta, o None si no hay que fusionar
    (en ese caso las demás reglas las revisa la base de datos).
    """
    propuesta = _una(
        db.table("propuestas")
        .select("base_version_id, estado, autor_id")
        .eq("id", str(propuesta_id))
        .eq("proyecto_id", str(miembro.proyecto_id))
    )
    if propuesta is None or propuesta["estado"] != "abierta":
        return None
    proyecto = _una(
        db.table("proyectos").select("version_principal_id").eq("id", str(miembro.proyecto_id))
    )
    if proyecto is None or propuesta["base_version_id"] == proyecto["version_principal_id"]:
        return None
    if not _puede_decidir(miembro, propuesta):
        return None  # la base responde con el error de permisos

    contexto = _cargar(db, miembro.proyecto_id, propuesta_id)
    fusionado = _generar(db, contexto)

    revision_id = str(uuid4())
    ruta = ruta_ifc(miembro.proyecto_id, revision_id)
    db.storage.from_(CUBETA).upload(
        ruta, fusionado.ifc, {"content-type": "application/x-step", "upsert": "false"}
    )
    try:
        db.table("revisiones").insert(
            {
                "id": revision_id,
                "proyecto_id": str(miembro.proyecto_id),
                "propuesta_id": None,
                "numero": contexto.version_principal["numero"] + 1,
                "archivo_ruta": ruta,
                "mensaje": f"Fusión de la propuesta #{contexto.propuesta['numero']}",
                "subida_por": str(miembro.usuario_id),
                "estado": "lista",
                "fusion_de": str(propuesta_id),
            }
        ).execute()
        repo = Repositorio(db)
        repo.guardar_elementos(revision_id, list(fusionado.elementos.values()))
        repo.guardar_cambios(revision_id, fusionado.cambios)
        repo.guardar_geometria(
            ruta.rsplit("/", 1)[0] + "/geometria.json",
            _geometria(revision_id, contexto, fusionado),
        )
    except Exception:
        descartar(db, revision_id)
        raise
    return {
        "p_revision_fusion": revision_id,
        "p_revision_origen": contexto.revisiones["rama"]["id"],
        "p_version_principal": contexto.version_principal["id"],
    }


def descartar(db: Client, revision_id: str) -> None:
    """Borra una fusión que no llegó a aprobarse."""
    try:
        fila = _una(db.table("revisiones").select("archivo_ruta").eq("id", revision_id))
        db.table("revisiones").delete().eq("id", revision_id).execute()
        if fila:
            carpeta = fila["archivo_ruta"].rsplit("/", 1)[0]
            db.storage.from_(CUBETA).remove(
                [fila["archivo_ruta"], f"{carpeta}/geometria.json"]
            )
    except Exception:
        logger.exception("No se pudo descartar la fusión %s", revision_id)
