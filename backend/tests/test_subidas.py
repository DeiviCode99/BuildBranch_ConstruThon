"""Subida de IFC: validación del archivo, rutas de v1/propuestas/revisiones y procesamiento."""

import io
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException, UploadFile

from app import motor
from app.schemas.comunes import Rol
from app.servicios.archivos import leer_ifc
from app.servicios.procesamiento import procesar_en_segundo_plano
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, error_bd, respuesta

IFC = b"ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition'),'2;1');\nENDSEC;\n"
PROPUESTA_ID = uuid4()


def archivo(nombre: str = "modelo.ifc", contenido: bytes = IFC) -> dict:
    return {"archivo": (nombre, contenido, "application/octet-stream")}


@pytest.fixture
def motor_espia(monkeypatch):
    """Reemplaza al Motor IFC: anota qué revisiones se mandaron a procesar."""
    procesadas: list[str] = []
    monkeypatch.setattr(
        motor, "procesar_revision", lambda revision_id: procesadas.append(revision_id)
    )
    return procesadas


def fila_revision(**cambios) -> dict:
    fila = {
        "id": str(uuid4()),
        "proyecto_id": str(PROYECTO_ID),
        "propuesta_id": None,
        "numero": 1,
        "archivo_ruta": "x/original.ifc",
        "mensaje": None,
        "subida_por": str(USUARIO_ID),
        "estado": "procesando",
        "error": None,
        "creado_en": "2026-12-03T10:00:00Z",
    }
    return {**fila, **cambios}


def fila_propuesta(**cambios) -> dict:
    fila = {
        "id": str(PROPUESTA_ID),
        "proyecto_id": str(PROYECTO_ID),
        "numero": 1,
        "titulo": "Reubicar bajante",
        "autor_id": str(USUARIO_ID),
        "disciplina": "hidrosanitarias",
        "base_version_id": str(uuid4()),
        "estado": "abierta",
        "desactualizada": False,
        "creado_en": "2026-12-03T10:00:00Z",
        "actualizado_en": "2026-12-03T10:00:00Z",
    }
    return {**fila, **cambios}


def parametros_de(base: BaseFalsa, funcion: str) -> dict:
    (parametros,) = base.llamadas_a(f"rpc:{funcion}", "rpc")[0].pasos[0][1]
    return parametros


# ------------------------------ leer_ifc ------------------------------


def subida(nombre: str, contenido: bytes) -> UploadFile:
    return UploadFile(file=io.BytesIO(contenido), filename=nombre)


def test_leer_ifc_acepta_un_archivo_step_valido():
    assert leer_ifc(subida("Modelo.IFC", IFC), max_mb=1) == IFC


@pytest.mark.parametrize(
    ("nombre", "contenido", "estado"),
    [
        ("modelo.rvt", IFC, 422),
        ("modelo.ifc", b"PK\x03\x04 esto es un zip", 422),
        ("modelo.ifc", b"", 422),
        ("modelo.ifc", IFC + b"x" * 1024 * 1024, 413),
    ],
)
def test_leer_ifc_rechaza_lo_que_no_es_ifc_o_es_muy_grande(nombre, contenido, estado):
    with pytest.raises(HTTPException) as error:
        leer_ifc(subida(nombre, contenido), max_mb=1)
    assert error.value.status_code == estado


# ------------------------------ procesamiento ------------------------------


def test_procesamiento_exitoso_deja_la_revision_lista(monkeypatch):
    revision_id = uuid4()
    monkeypatch.setattr(motor, "procesar_revision", lambda rid: None)
    base = BaseFalsa({("revisiones", "select"): respuesta([fila_revision(estado="procesando")])})
    procesar_en_segundo_plano(base, revision_id)
    (actualizacion,) = base.llamadas_a("revisiones", "update")
    assert actualizacion.pasos[0][1][0] == {"estado": "lista"}
    assert base.llamadas_a("avisos", "insert") == []


def test_si_el_motor_ya_marco_la_revision_no_se_toca(monkeypatch):
    monkeypatch.setattr(motor, "procesar_revision", lambda rid: None)
    base = BaseFalsa({("revisiones", "select"): respuesta([fila_revision(estado="lista")])})
    procesar_en_segundo_plano(base, uuid4())
    assert base.llamadas_a("revisiones", "update") == []


@pytest.mark.parametrize(
    ("excepcion", "texto"),
    [
        (NotImplementedError("Motor IFC pendiente"), "todavía no está disponible"),
        (ValueError("el archivo no tiene IfcProject"), "el archivo no tiene IfcProject"),
    ],
)
def test_si_el_motor_falla_la_revision_queda_en_error_y_se_avisa(monkeypatch, excepcion, texto):
    def motor_que_falla(revision_id):
        raise excepcion

    monkeypatch.setattr(motor, "procesar_revision", motor_que_falla)
    base = BaseFalsa({("revisiones", "select"): respuesta([fila_revision()])})
    procesar_en_segundo_plano(base, uuid4())
    actualizacion = base.llamadas_a("revisiones", "update")[0].pasos[0][1][0]
    assert actualizacion["estado"] == "error"
    assert texto in actualizacion["error"]
    aviso = base.llamadas_a("avisos", "insert")[0].pasos[0][1][0]
    assert (aviso["tipo"], aviso["usuario_id"]) == ("revision_error", str(USUARIO_ID))


# ------------------------- POST versión inicial (v1) -------------------------

URL_V1 = f"/proyectos/{PROYECTO_ID}/versiones"


def test_subir_v1_guarda_el_archivo_registra_y_manda_a_procesar(api, motor_espia):
    base = BaseFalsa(
        {("rpc:registrar_version_inicial", "rpc"): respuesta(fila_revision())}
    )
    r = api(base, Rol.COORDINADOR).post(URL_V1, files=archivo(), data={"mensaje": "Modelo base"})
    assert r.status_code == 201
    parametros = parametros_de(base, "registrar_version_inicial")
    ruta = f"{PROYECTO_ID}/revisiones/{parametros['p_revision']}/original.ifc"
    assert base.subidos == {f"proyectos/{ruta}": IFC}
    assert parametros == {
        "p_proyecto": str(PROYECTO_ID),
        "p_revision": parametros["p_revision"],
        "p_archivo": ruta,
        "p_mensaje": "Modelo base",
        "p_usuario": str(USUARIO_ID),
    }
    assert motor_espia == [parametros["p_revision"]]


def test_solo_administradores_suben_la_v1(api, motor_espia):
    base = BaseFalsa()
    assert api(base, Rol.COLABORADOR).post(URL_V1, files=archivo()).status_code == 403
    assert base.subidos == {}


def test_un_archivo_invalido_no_se_sube(api, motor_espia):
    base = BaseFalsa()
    assert api(base).post(URL_V1, files=archivo("planos.pdf")).status_code == 422
    assert base.subidos == {} and base.llamadas == []


def test_si_la_base_rechaza_la_v1_se_borra_el_archivo_subido(api, motor_espia):
    base = BaseFalsa(
        {
            ("rpc:registrar_version_inicial", "rpc"): error_bd(
                "conflicto", "Ya hay versión principal"
            )
        }
    )
    r = api(base).post(URL_V1, files=archivo())
    assert r.status_code == 409
    assert base.borrados == list(base.subidos)
    assert motor_espia == []


# ------------------------------ POST propuesta ------------------------------

URL_PROPUESTAS = f"/proyectos/{PROYECTO_ID}/propuestas"


def test_colaborador_crea_propuesta_a_nombre_de_su_disciplina(api, motor_espia):
    creada = {"propuesta": fila_propuesta(), "revision": fila_revision()}
    base = BaseFalsa({("rpc:crear_propuesta", "rpc"): respuesta(creada)})
    cliente = api(base, Rol.COLABORADOR, disciplina="hidrosanitarias")
    r = cliente.post(URL_PROPUESTAS, files=archivo(), data={"titulo": "  Reubicar bajante  "})
    assert r.status_code == 201
    assert r.json()["propuesta"]["titulo"] == "Reubicar bajante"
    parametros = parametros_de(base, "crear_propuesta")
    assert parametros["p_titulo"] == "Reubicar bajante"
    assert parametros["p_autor"] == str(USUARIO_ID)
    assert parametros["p_disciplina"] == "hidrosanitarias"
    assert parametros["p_archivo"] in {k.removeprefix("proyectos/") for k in base.subidos}
    assert motor_espia == [parametros["p_revision"]]


def test_el_lector_no_crea_propuestas(api, motor_espia):
    r = api(BaseFalsa(), Rol.LECTOR).post(URL_PROPUESTAS, files=archivo(), data={"titulo": "X"})
    assert r.status_code == 403


def test_propuesta_sin_titulo_es_422(api, motor_espia):
    base = BaseFalsa()
    assert api(base).post(URL_PROPUESTAS, files=archivo(), data={"titulo": "  "}).status_code == 422
    assert base.subidos == {}


# ------------------------------ POST revisión ------------------------------

URL_REVISIONES = f"/propuestas/{PROPUESTA_ID}/revisiones"


def test_el_autor_sube_una_revision_nueva(api, motor_espia):
    base = BaseFalsa({("rpc:agregar_revision", "rpc"): respuesta(fila_revision(numero=2))})
    r = api(base, Rol.COLABORADOR).post(URL_REVISIONES, files=archivo(), data={"mensaje": "Ajuste"})
    assert r.status_code == 201
    parametros = parametros_de(base, "agregar_revision")
    assert parametros["p_propuesta"] == str(PROPUESTA_ID)
    assert parametros["p_usuario"] == str(USUARIO_ID)
    assert parametros["p_mensaje"] == "Ajuste"
    assert UUID(parametros["p_revision"]) and motor_espia == [parametros["p_revision"]]


def test_si_no_es_el_autor_la_base_lo_rechaza_y_se_borra_el_archivo(api, motor_espia):
    base = BaseFalsa(
        {("rpc:agregar_revision", "rpc"): error_bd("prohibido", "Solo el autor sube revisiones")}
    )
    r = api(base, Rol.COORDINADOR).post(URL_REVISIONES, files=archivo())
    assert r.status_code == 403
    assert base.borrados == list(base.subidos) and motor_espia == []


def test_revision_de_una_propuesta_ajena_es_404(api, motor_espia):
    base = BaseFalsa()
    assert api(base, rol=None).post(URL_REVISIONES, files=archivo()).status_code == 404
    assert base.subidos == {}
