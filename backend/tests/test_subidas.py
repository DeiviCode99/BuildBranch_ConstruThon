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
        motor, "procesar_revision", lambda revision_id, db: procesadas.append(revision_id)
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
    monkeypatch.setattr(motor, "procesar_revision", lambda rid, db: None)
    base = BaseFalsa({("revisiones", "select"): respuesta([fila_revision(estado="procesando")])})
    procesar_en_segundo_plano(base, revision_id)
    (actualizacion,) = base.llamadas_a("revisiones", "update")
    assert actualizacion.pasos[0][1][0] == {"estado": "lista"}
    assert base.llamadas_a("avisos", "insert") == []


def test_si_el_motor_ya_marco_la_revision_no_se_toca(monkeypatch):
    monkeypatch.setattr(motor, "procesar_revision", lambda rid, db: None)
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
    def motor_que_falla(revision_id, db):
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
    base = BaseFalsa({("rpc:registrar_version_inicial", "rpc"): respuesta(fila_revision())})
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


def test_el_motor_recibe_la_misma_conexion_a_la_base(monkeypatch):
    recibidas = []
    monkeypatch.setattr(motor, "procesar_revision", lambda rid, db: recibidas.append((rid, db)))
    base = BaseFalsa({("revisiones", "select"): respuesta([fila_revision(estado="lista")])})
    revision_id = uuid4()
    procesar_en_segundo_plano(base, revision_id)
    assert recibidas == [(str(revision_id), base)]


def test_no_se_procesan_mas_ifc_a_la_vez_que_el_limite(monkeypatch):
    """Procesar un IFC usa mucha CPU y memoria: los demás esperan su turno."""
    import threading
    import time

    from app.servicios import procesamiento

    monkeypatch.setattr(procesamiento, "_turnos", threading.BoundedSemaphore(2))
    en_curso, maximo, candado = [0], [0], threading.Lock()

    def motor_lento(revision_id, db):
        with candado:
            en_curso[0] += 1
            maximo[0] = max(maximo[0], en_curso[0])
        time.sleep(0.05)
        with candado:
            en_curso[0] -= 1

    monkeypatch.setattr(motor, "procesar_revision", motor_lento)
    base = BaseFalsa({("revisiones", "select"): respuesta([fila_revision(estado="lista")])})
    hilos = [
        threading.Thread(target=procesar_en_segundo_plano, args=(base, uuid4())) for _ in range(5)
    ]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()
    assert maximo[0] == 2


# ------------------------- POST reprocesar revisión -------------------------


def url_procesar(revision_id) -> str:
    return f"/revisiones/{revision_id}/procesar"


def test_un_administrador_reprocesa_una_revision_con_error(api, motor_espia):
    fila = fila_revision(estado="error", error="falló", subida_por=str(uuid4()))
    base = BaseFalsa(
        {
            ("revisiones", "select"): respuesta([fila]),
            ("revisiones", "update"): respuesta([{**fila, "estado": "procesando", "error": None}]),
        }
    )
    r = api(base, Rol.COORDINADOR).post(url_procesar(fila["id"]))

    assert r.status_code == 202
    assert r.json()["estado"] == "procesando"
    (actualizacion,) = base.llamadas_a("revisiones", "update")
    assert actualizacion.pasos[0][1][0] == {"estado": "procesando", "error": None}
    assert ("neq", ("estado", "procesando"), {}) in actualizacion.pasos
    assert motor_espia == [fila["id"]]


def test_quien_subio_la_revision_puede_reprocesarla(api, motor_espia):
    fila = fila_revision(estado="error", error="falló")
    base = BaseFalsa(
        {
            ("revisiones", "select"): respuesta([fila]),
            ("revisiones", "update"): respuesta([{**fila, "estado": "procesando", "error": None}]),
        }
    )
    assert api(base, Rol.COLABORADOR).post(url_procesar(fila["id"])).status_code == 202


def test_otro_colaborador_no_puede_reprocesar(api, motor_espia):
    fila = fila_revision(estado="error", error="falló", subida_por=str(uuid4()))
    base = BaseFalsa({("revisiones", "select"): respuesta([fila])})
    r = api(base, Rol.COLABORADOR).post(url_procesar(fila["id"]))
    assert r.status_code == 403
    assert base.llamadas_a("revisiones", "update") == []
    assert motor_espia == []


def test_no_se_reprocesa_una_revision_que_ya_se_esta_procesando(api, motor_espia):
    fila = fila_revision(estado="procesando")
    base = BaseFalsa(
        {("revisiones", "select"): respuesta([fila]), ("revisiones", "update"): respuesta([])}
    )
    r = api(base, Rol.PROPIETARIO).post(url_procesar(fila["id"]))
    assert r.status_code == 409
    assert motor_espia == []


def test_reprocesar_una_revision_ajena_al_usuario_es_404(api, motor_espia):
    assert api(BaseFalsa(), rol=None).post(url_procesar(uuid4())).status_code == 404
