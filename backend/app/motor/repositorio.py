"""Todo lo que el motor lee y escribe en Supabase (base de datos y Storage).

Corre con la clave service_role, así que RLS no aplica: cada consulta filtra por la
revisión o el proyecto que se está procesando.
"""

import json

from supabase import Client

from app.motor.diferencias import Cambio
from app.motor.modelo import ElementoIfc
from app.servicios.archivos import CUBETA

PAGINA = 1000  # Supabase devuelve como máximo 1000 filas por consulta
TANDA = 500  # filas por insert: evita peticiones enormes con modelos grandes
PROPUESTAS_ABIERTAS = ["abierta", "ajustes"]
COLUMNAS_ELEMENTO = (
    "global_id, tipo_ifc, nombre, codigo, nivel, material, propiedades, huella, bbox"
)


class Repositorio:
    def __init__(self, db: Client):
        self.db = db

    # ------------------------------ lecturas ------------------------------

    def revision(self, revision_id: str) -> dict | None:
        filas = (
            self.db.table("revisiones")
            .select("id, proyecto_id, propuesta_id, numero, archivo_ruta, subida_por")
            .eq("id", revision_id)
            .limit(1)
            .execute()
            .data
        )
        return filas[0] if filas else None

    def descargar(self, ruta: str) -> bytes:
        return self.db.storage.from_(CUBETA).download(ruta)

    def revision_base(self, propuesta_id: str) -> str | None:
        propuestas = (
            self.db.table("propuestas")
            .select("base_version_id")
            .eq("id", propuesta_id)
            .limit(1)
            .execute()
            .data
        )
        if not propuestas:
            return None
        versiones = (
            self.db.table("versiones")
            .select("revision_id")
            .eq("id", propuestas[0]["base_version_id"])
            .limit(1)
            .execute()
            .data
        )
        return versiones[0]["revision_id"] if versiones else None

    def elementos(self, revision_id: str) -> dict[str, ElementoIfc]:
        filas = self._todas("elementos", COLUMNAS_ELEMENTO, revision_id)
        return {f["global_id"]: ElementoIfc.desde_fila(f) for f in filas}

    def cambios(self, revision_id: str) -> list[Cambio]:
        filas = self._todas("cambios", "global_id, tipo, propiedades", revision_id)
        return [Cambio(f["global_id"], f["tipo"], f["propiedades"]) for f in filas]

    def otras_propuestas(self, proyecto_id: str, propuesta_id: str) -> list[dict]:
        """Las demás propuestas abiertas que ya tienen una revisión lista (la más reciente)."""
        propuestas = (
            self.db.table("propuestas")
            .select("id, numero, titulo, autor_id")
            .eq("proyecto_id", proyecto_id)
            .in_("estado", PROPUESTAS_ABIERTAS)
            .neq("id", propuesta_id)
            .execute()
            .data
        )
        if not propuestas:
            return []
        revisiones = (
            self.db.table("revisiones")
            .select("id, propuesta_id, numero")
            .in_("propuesta_id", [p["id"] for p in propuestas])
            .eq("estado", "lista")
            .order("numero", desc=True)
            .execute()
            .data
        )
        ultima: dict[str, str] = {}
        for revision in revisiones:  # vienen de la más nueva a la más vieja
            ultima.setdefault(revision["propuesta_id"], revision["id"])
        return [
            {
                "propuesta_id": p["id"],
                "numero": p["numero"],
                "titulo": p["titulo"],
                "autor_id": p["autor_id"],
                "revision_id": ultima[p["id"]],
            }
            for p in propuestas
            if p["id"] in ultima
        ]

    # ------------------------------ escrituras ------------------------------

    def limpiar(self, revision_id: str) -> None:
        """Borra lo que dejó un procesamiento anterior: reprocesar no duplica nada."""
        self.db.table("choques").delete().eq("revision_a", revision_id).execute()
        self.db.table("cambios").delete().eq("revision_id", revision_id).execute()
        self.db.table("elementos").delete().eq("revision_id", revision_id).execute()

    def guardar_elementos(self, revision_id: str, elementos: list[ElementoIfc]) -> None:
        self._insertar("elementos", [e.a_fila(revision_id) for e in elementos])

    def guardar_cambios(self, revision_id: str, cambios: list[Cambio]) -> None:
        self._insertar("cambios", [c.a_fila(revision_id) for c in cambios])

    def guardar_choques(self, filas: list[dict]) -> None:
        self._insertar("choques", filas)

    def avisar(self, filas: list[dict]) -> None:
        self._insertar("avisos", filas)

    def guardar_geometria(self, ruta: str, datos: dict) -> None:
        contenido = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.db.storage.from_(CUBETA).upload(
            ruta, contenido, {"content-type": "application/json", "upsert": "true"}
        )

    def marcar_lista(self, revision_id: str) -> None:
        self.db.table("revisiones").update({"estado": "lista", "error": None}).eq(
            "id", revision_id
        ).execute()

    # ------------------------------ ayudas ------------------------------

    def _todas(self, tabla: str, columnas: str, revision_id: str) -> list[dict]:
        filas: list[dict] = []
        desde = 0
        while True:
            pagina = (
                self.db.table(tabla)
                .select(columnas)
                .eq("revision_id", revision_id)
                .order("global_id")
                .range(desde, desde + PAGINA - 1)
                .execute()
                .data
            )
            filas.extend(pagina)
            if len(pagina) < PAGINA:
                return filas
            desde += PAGINA

    def _insertar(self, tabla: str, filas: list[dict]) -> None:
        for inicio in range(0, len(filas), TANDA):
            self.db.table(tabla).insert(filas[inicio : inicio + TANDA]).execute()
