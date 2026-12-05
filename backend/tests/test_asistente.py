from copy import deepcopy
from uuid import uuid4

import httpx

from app.asistente import claude, gemini, protocolo
from app.asistente.herramientas import ConsultasAsistente
from app.config import Settings, get_settings
from app.schemas.comunes import Miembro, Rol
from app.schemas.propuestas import EstadoPropuesta
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, respuesta
from tests.test_consultas import REV_1, REV_2, choque, filtros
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
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta([fila_propuesta(base_version_id=version_id)]),
            ("versiones", "select"): respuesta([version]),
        }
    )
    asistente = herramientas(base)
    (propuesta,) = asistente.listar_propuestas(EstadoPropuesta.ABIERTA)
    (publicada,) = asistente.consultar_versiones()
    assert propuesta["id"] == str(PROPUESTA_ID)
    assert propuesta["base_version_id"] == publicada["id"]
    assert publicada["numero"] == 1
    assert "autor_id" not in propuesta and "aprobada_por" not in publicada
    for tabla in ("propuestas", "versiones"):
        assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, tabla)
    assert ("eq", ("estado", "abierta")) in filtros(base, "propuestas")


def test_asistente_devuelve_estado_de_revision_sin_ruta_privada():
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta([fila_propuesta()]),
            ("revisiones", "select"): respuesta([fila_revision(estado="procesando")]),
        }
    )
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


URL = f"/proyectos/{PROYECTO_ID}/asistente"


def test_endpoint_asistente_consulta_propuestas_y_devuelve_referencias(api, monkeypatch):
    base = BaseFalsa({("propuestas", "select"): respuesta([fila_propuesta()])})
    cliente = api(base, Rol.LECTOR)
    cliente.app.dependency_overrides[get_settings] = lambda: Settings(
        llm_provider="claude", llm_api_key="prueba"
    )
    peticiones = []
    mensajes = iter(
        [
            {
                "stop_reason": "tool_use",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "toolu_1",
                        "name": "listar_propuestas",
                        "input": {"estado": "abierta"},
                    }
                ],
            },
            {
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "Hay una propuesta."}],
            },
        ]
    )

    def post(self, url, *, json):
        peticiones.append(deepcopy(json))
        return httpx.Response(200, json=next(mensajes), request=httpx.Request("POST", url))

    monkeypatch.setattr(claude.httpx.Client, "post", post)
    resultado = cliente.request("POST", URL, json={"mensaje": "¿Qué propuestas están abiertas?"})
    assert resultado.status_code == 200
    assert resultado.json()["respuesta"] == "Hay una propuesta."
    assert resultado.json()["referencias"][0]["id"] == str(PROPUESTA_ID)
    (herramienta,) = peticiones[1]["messages"][-1]["content"]
    assert herramienta["tool_use_id"] == "toolu_1"
    assert str(PROPUESTA_ID) in herramienta["content"]
    assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, "propuestas")


def test_endpoint_asistente_rechaza_usuario_ajeno(api, monkeypatch):
    def fallar(*args):
        raise AssertionError("Una solicitud ajena no debe llegar a Claude")

    monkeypatch.setattr(claude, "responder", fallar)
    assert api(BaseFalsa(), rol=None).post(URL, json={"mensaje": "Hola"}).status_code == 404


def test_endpoint_asistente_maneja_error_de_claude(api, monkeypatch):
    cliente = api(BaseFalsa())
    cliente.app.dependency_overrides[get_settings] = lambda: Settings(
        llm_provider="claude", llm_api_key="prueba"
    )

    def post(self, url, *, json):
        return httpx.Response(401, text="detalle privado", request=httpx.Request("POST", url))

    monkeypatch.setattr(claude.httpx.Client, "post", post)
    resultado = cliente.request("POST", URL, json={"mensaje": "Hola"})
    assert resultado.status_code == 502
    assert resultado.json() == {"detail": "Claude no pudo responder en este momento"}


def test_gemini_reintenta_con_la_misma_firma_y_devuelve_referencias(api, monkeypatch):
    base = BaseFalsa({("propuestas", "select"): respuesta([fila_propuesta()])})
    cliente = api(base, Rol.LECTOR)
    cliente.app.dependency_overrides[get_settings] = lambda: Settings(gemini_api_key="prueba")
    turno = {
        "role": "model",
        "parts": [
            {
                "functionCall": {
                    "id": "fc_1",
                    "name": "listar_propuestas",
                    "args": {"estado": "abierta"},
                },
                "thoughtSignature": "firma-de-prueba",
            }
        ],
    }
    respuestas = iter([turno, {"role": "model", "parts": [{"text": "Hay una propuesta."}]}])
    peticiones = []

    def post(self, url, *, json):
        peticiones.append(deepcopy(json))
        if len(peticiones) == 2:
            return httpx.Response(503, request=httpx.Request("POST", url))
        cuerpo = {"candidates": [{"finishReason": "STOP", "content": next(respuestas)}]}
        return httpx.Response(200, json=cuerpo, request=httpx.Request("POST", url))

    monkeypatch.setattr(gemini.httpx.Client, "post", post)
    monkeypatch.setattr(gemini, "sleep", lambda _: None)
    resultado = cliente.request("POST", URL, json={"mensaje": "¿Qué propuestas están abiertas?"})
    assert resultado.status_code == 200
    assert resultado.json()["referencias"][0]["id"] == str(PROPUESTA_ID)
    assert peticiones[1]["contents"][-2] == turno
    assert peticiones[1] == peticiones[2]
    consulta = peticiones[1]["contents"][-1]["parts"][0]["functionResponse"]
    assert consulta["id"] == "fc_1"
    assert consulta["response"]["output"]["registros"][0]["id"] == str(PROPUESTA_ID)
    assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, "propuestas")


def test_gemini_devuelve_error_de_cuota(api, monkeypatch):
    base = BaseFalsa()
    cliente = api(base)
    cliente.app.dependency_overrides[get_settings] = lambda: Settings(gemini_api_key="prueba")

    def post(self, url, *, json):
        return httpx.Response(429, request=httpx.Request("POST", url))

    monkeypatch.setattr(gemini.httpx.Client, "post", post)
    resultado = cliente.request("POST", URL, json={"mensaje": "Hola"})
    assert resultado.status_code == 429
    assert base.llamadas_a("mensajes_asistente", "insert") == []


def test_gemini_indica_indisponibilidad_si_el_reintento_falla(api, monkeypatch):
    base = BaseFalsa()
    cliente = api(base)
    cliente.app.dependency_overrides[get_settings] = lambda: Settings(gemini_api_key="prueba")
    intentos = []

    def post(self, url, *, json):
        intentos.append(url)
        return httpx.Response(503, request=httpx.Request("POST", url))

    monkeypatch.setattr(gemini.httpx.Client, "post", post)
    monkeypatch.setattr(gemini, "sleep", lambda _: None)
    resultado = cliente.request("POST", URL, json={"mensaje": "Hola"})
    assert resultado.status_code == 503
    assert "Vuelve a enviar" in resultado.json()["detail"]
    assert len(intentos) == 2
    assert base.llamadas_a("mensajes_asistente", "insert") == []


def test_gemini_verifica_versiones_antes_de_responder_sobre_conflictos(api, monkeypatch):
    cliente = api(BaseFalsa())
    cliente.app.dependency_overrides[get_settings] = lambda: Settings(gemini_api_key="prueba")
    turnos = iter(
        [
            {"functionCall": {"name": "consultar_versiones", "args": {}}},
            {"text": "No hay dos versiones publicadas para comparar."},
        ]
    )
    configuraciones = []

    def post(self, url, *, json):
        configuraciones.append(json["toolConfig"]["functionCallingConfig"])
        cuerpo = {
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {"role": "model", "parts": [next(turnos)]},
                }
            ]
        }
        return httpx.Response(200, json=cuerpo, request=httpx.Request("POST", url))

    monkeypatch.setattr(gemini.httpx.Client, "post", post)
    resultado = cliente.request("POST", URL, json={"mensaje": "¿Hay conflicto entre versiones?"})
    assert resultado.status_code == 200
    assert configuraciones == [
        {"mode": "ANY", "allowedFunctionNames": ["consultar_versiones"]},
        {"mode": "AUTO"},
    ]


def test_historial_privado_y_contexto_en_pregunta_de_seguimiento(api, monkeypatch):
    usuario = uuid4()
    texto = "¿Cuál es la versión actual?"
    fecha = "2026-12-03T12:00:00Z"
    referencia = {"tipo": "version", "id": str(uuid4()), "numero": 2, "titulo": "Versión 2"}
    pregunta = {
        "id": str(uuid4()),
        "rol": "usuario",
        "texto": texto,
        "creado_en": fecha,
        "herramientas": [],
    }
    anterior = {
        **pregunta,
        "id": str(uuid4()),
        "rol": "asistente",
        "texto": (
            'La versión actual es v2.\nReferencias del turno: [{"tipo":"version","id":"demo"}]'
        ),
        "herramientas": {"referencias": [referencia]},
    }
    base = BaseFalsa({("mensajes_asistente", "select"): respuesta([anterior, pregunta])})
    cliente = api(base, Rol.LECTOR, usuario_id=usuario)
    cliente.app.dependency_overrides[get_settings] = lambda: Settings(gemini_api_key="prueba")

    historial = cliente.get(URL).json()
    assert [mensaje["rol"] for mensaje in historial] == ["usuario", "asistente"]
    assert historial[-1]["referencias"] == [referencia]
    assert historial[-1]["texto"] == "La versión actual es v2."
    assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, "mensajes_asistente")
    assert ("eq", ("usuario_id", str(usuario))) in filtros(base, "mensajes_asistente")

    def post(self, url, *, json):
        anterior_usuario, anterior_modelo, actual = json["contents"]
        assert anterior_usuario["parts"][0]["text"] == texto
        assert anterior_modelo["role"] == "model"
        assert anterior_modelo["parts"][0]["text"] == "La versión actual es v2."
        assert actual["parts"][0]["text"] == "¿Y cuál era su número?"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {"role": "model", "parts": [{"text": "El número es 2."}]},
                    }
                ]
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(gemini.httpx.Client, "post", post)
    resultado = cliente.request("POST", URL, json={"mensaje": "¿Y cuál era su número?"})
    assert resultado.status_code == 200
    assert resultado.json()["respuesta"] == "El número es 2."
    lectura_contexto = base.llamadas_a("mensajes_asistente", "select")[1]
    assert ("eq", ("proyecto_id", str(PROYECTO_ID)), {}) in lectura_contexto.pasos
    assert ("eq", ("usuario_id", str(usuario)), {}) in lectura_contexto.pasos
    (insercion,) = base.llamadas_a("mensajes_asistente", "insert")
    (filas,) = insercion.pasos[0][1]
    assert [fila["rol"] for fila in filas] == ["usuario", "asistente"]
    assert all(fila["usuario_id"] == str(usuario) for fila in filas)
    assert all(fila["proyecto_id"] == str(PROYECTO_ID) for fila in filas)


def test_historial_rechaza_usuario_ajeno_antes_de_leer(api):
    base = BaseFalsa()
    assert api(base, rol=None).get(URL).status_code == 404
    assert base.llamadas_a("mensajes_asistente", "select") == []


def test_asistente_consulta_choques_con_referencias_del_proyecto():
    fila = choque(propiedades={"elemento": "Viga V-12"})
    base = BaseFalsa(
        {
            ("choques", "select"): respuesta([fila]),
            ("revisiones", "select"): respuesta(
                [
                    {
                        "id": REV_1,
                        "numero": 1,
                        "estado": "lista",
                        "propuestas": {
                            "id": str(PROPUESTA_ID),
                            "numero": 1,
                            "titulo": "Refuerzo",
                            "proyecto_id": str(PROYECTO_ID),
                        },
                    },
                    {
                        "id": REV_2,
                        "numero": 1,
                        "estado": "lista",
                        "propuestas": {
                            "id": str(uuid4()),
                            "numero": 2,
                            "titulo": "Proyecto ajeno",
                            "proyecto_id": str(uuid4()),
                        },
                    },
                ]
            ),
        }
    )
    contenido, tipo, filas = protocolo.ejecutar(
        herramientas(base), "listar_choques", {"estado": "abierto"}
    )
    (registro,) = contenido["registros"]
    assert registro["revision_a"]["propuesta"]["titulo"] == "Refuerzo"
    assert "propuesta" not in registro["revision_b"]
    assert "propuestas" not in registro["revision_b"]
    for tabla in ("choques", "revisiones"):
        assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros(base, tabla)
    referencias = {}
    protocolo.registrar_referencias(referencias, tipo, filas)
    assert referencias[("choque", fila["id"])].titulo == "Conflicto potencial en Viga V-12"


def test_asistente_distingue_cambios_pendientes_de_resultados_vacios():
    base = BaseFalsa(
        {
            ("propuestas", "select"): respuesta([fila_propuesta()]),
            ("revisiones", "select"): [
                respuesta([fila_revision(estado="procesando")]),
                respuesta([fila_revision(estado="lista")]),
            ],
        }
    )
    asistente = herramientas(base)
    pendiente = asistente.consultar_cambios(PROPUESTA_ID, limite=50)
    assert pendiente["revision"]["estado"] == "procesando"
    assert base.llamadas_a("cambios", "select") == []
    completada = asistente.consultar_cambios(PROPUESTA_ID, limite=50)
    assert completada["revision"]["estado"] == "lista"
    assert completada["cambios"] == []
    assert ("eq", ("revision_id", completada["revision"]["id"])) in filtros(base, "cambios")
