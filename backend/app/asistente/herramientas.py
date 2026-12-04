"""Consultas que el asistente ejecuta dentro de la membresía validada por la API."""

from uuid import UUID

from supabase import Client

from app.schemas.comunes import Miembro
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
                if revisiones else None
            ),
            "ultima_decision": (
                decisiones[0].model_dump(mode="json", exclude={"decidido_por"})
                if decisiones else None
            ),
        }

    def consultar_versiones(self) -> list[dict]:
        versiones = consultas.consultar_versiones(self._db, self._proyecto_id)
        return [version.model_dump(mode="json", exclude={"aprobada_por"}) for version in versiones]
