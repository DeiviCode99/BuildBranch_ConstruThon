"""Consultas que el asistente ejecuta dentro de la membresía validada por la API."""

from uuid import UUID

from supabase import Client

from app.schemas.comunes import Miembro
from app.schemas.consultas import EstadoChoque
from app.schemas.propuestas import EstadoPropuesta
from app.servicios import consultas


class ConsultasAsistente:
    def __init__(self, db: Client, miembro: Miembro) -> None:
        self._db = db
        self._proyecto_id = miembro.proyecto_id

    def listar_propuestas(
        self, estado: EstadoPropuesta | None = None, disciplina: str | None = None
    ) -> list[dict]:
        propuestas = consultas.listar_propuestas(self._db, self._proyecto_id, estado, disciplina)
        return [
            propuesta.model_dump(mode="json", exclude={"autor_id", "proyecto_id"})
            for propuesta in propuestas
        ]

    def resumir_propuesta(self, propuesta_id: UUID) -> dict | None:
        propuesta = consultas.buscar_propuesta(self._db, self._proyecto_id, propuesta_id)
        if propuesta is None:
            return None

        revisiones = consultas.listar_revisiones(
            self._db, self._proyecto_id, propuesta.id, limite=1
        )
        decisiones = consultas.listar_decisiones(self._db, propuesta.id, limite=1)
        return {
            "propuesta": propuesta.model_dump(mode="json", exclude={"autor_id", "proyecto_id"}),
            "ultima_revision": (
                revisiones[0].model_dump(
                    mode="json", include={"id", "numero", "estado", "mensaje", "creado_en"}
                )
                if revisiones
                else None
            ),
            "ultima_decision": (
                decisiones[0].model_dump(mode="json", exclude={"decidido_por"})
                if decisiones
                else None
            ),
        }

    def consultar_versiones(self) -> list[dict]:
        versiones = consultas.consultar_versiones(self._db, self._proyecto_id)
        return [version.model_dump(mode="json", exclude={"aprobada_por"}) for version in versiones]

    def listar_choques(self, estado: EstadoChoque | None, limite: int) -> list[dict]:
        choques = consultas.listar_choques(self._db, self._proyecto_id, estado, limite)
        if not choques:
            return []

        ids = {
            str(revision)
            for choque in choques
            for revision in (choque.revision_a, choque.revision_b)
        }
        revisiones = (
            self._db.table("revisiones")
            .select("id, numero, estado, propuestas(id, numero, titulo, proyecto_id)")
            .eq("proyecto_id", str(self._proyecto_id))
            .in_("id", sorted(ids))
            .execute()
            .data
        )
        por_id = {}
        for revision in revisiones:
            propuesta = revision.pop("propuestas")
            if propuesta and propuesta["proyecto_id"] == str(self._proyecto_id):
                revision["propuesta"] = {
                    campo: propuesta[campo] for campo in ("id", "numero", "titulo")
                }
            por_id[revision["id"]] = revision

        return [
            {
                **choque.model_dump(mode="json"),
                "titulo": f"Choque en {choque.propiedades.get('elemento') or choque.global_id}",
                "revision_a": por_id.get(str(choque.revision_a)),
                "revision_b": por_id.get(str(choque.revision_b)),
            }
            for choque in choques
        ]

    def consultar_cambios(self, propuesta_id: UUID, limite: int) -> dict | None:
        propuesta = consultas.buscar_propuesta(self._db, self._proyecto_id, propuesta_id)
        if propuesta is None:
            return None
        revisiones = consultas.listar_revisiones(
            self._db, self._proyecto_id, propuesta.id, limite=1
        )
        revision = revisiones[0] if revisiones else None
        cambios = (
            consultas.listar_cambios(self._db, revision.id, limite + 1)
            if (revision and revision.estado == "lista")
            else []
        )
        return {
            "propuesta": propuesta.model_dump(mode="json", include={"id", "numero", "titulo"}),
            "revision": revision.model_dump(mode="json", include={"id", "numero", "estado"})
            if revision
            else None,
            "cambios": [cambio.model_dump(mode="json") for cambio in cambios[:limite]],
            "hay_mas": len(cambios) > limite,
        }
