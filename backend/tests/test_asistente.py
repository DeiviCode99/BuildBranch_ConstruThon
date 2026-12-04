from uuid import uuid4

from app.asistente.herramientas import ConsultasAsistente
from app.schemas.comunes import Miembro, Rol
from app.schemas.propuestas import EstadoPropuesta
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, respuesta
from tests.test_consultas import filtros
from tests.test_subidas import PROPUESTA_ID, fila_propuesta, fila_revision


def herramientas(base: BaseFalsa) -> ConsultasAsistente:
    miembro = Miembro(
        proyecto_id=PROYECTO_ID, usuario_id=USUARIO_ID, rol=Rol.LECTOR, disciplina="coordinacion"
    )
    return ConsultasAsistente(base, miembro)


def test_asistente_lista_propuestas_y_versiones_del_proyecto():
    version_id = str(uuid4())
    version = {
        "id": version_id,
        "numero": 1,
        "revision_id": str(uuid4()),
        "aprobada_por": str(USUARIO_ID),
        "aprobada_en": "2026-12-03T12:00:00Z",
    }
    base = BaseFalsa({
        ("propuestas", "select"): respuesta([fila_propuesta(base_version_id=version_id)]),
        ("versiones", "select"): respuesta([version]),
    })
    asistente = herramientas(base)
    propuesta, = asistente.listar_propuestas(EstadoPropuesta.ABIERTA)
    publicada, = asistente.consultar_versiones()
    assert propuesta["id"] == str(PROPUESTA_ID)
    assert propuesta["base_version_id"] == publicada["id"]
    assert publicada["numero"] == 1
    assert "autor_id" not in propuesta and "aprobada_por" not in publicada
    for tabla in ("propuestas", "versiones"):
        assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, tabla)
    assert ("eq", ("estado", "abierta")) in filtros(base, "propuestas")


def test_asistente_devuelve_estado_de_revision_sin_ruta_privada():
    base = BaseFalsa({
        ("propuestas", "select"): respuesta([fila_propuesta()]),
        ("revisiones", "select"): respuesta([fila_revision(estado="procesando")]),
    })
    resumen = herramientas(base).resumir_propuesta(PROPUESTA_ID)
    assert resumen["ultima_revision"]["estado"] == "procesando"
    assert "archivo_ruta" not in resumen["ultima_revision"]
    assert resumen["ultima_decision"] is None
    assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, "revisiones")


def test_asistente_rechaza_propuesta_ajena_sin_leer_su_detalle():
    base = BaseFalsa()
    ajena = uuid4()
    assert herramientas(base).resumir_propuesta(ajena) is None
    assert ("eq", ("id", str(ajena))) in filtros(base, "propuestas")
    assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, "propuestas")
    assert [llamada.tabla for llamada in base.llamadas] == ["propuestas"]
