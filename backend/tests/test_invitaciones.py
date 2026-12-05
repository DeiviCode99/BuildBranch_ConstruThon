"""Rutas de invitaciones (con la base falsa de conftest.py)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.schemas.comunes import Rol
from app.servicios.correo import CorreoNoConfigurado, CorreoNoEnviado
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, error_bd, respuesta

URL = f"/proyectos/{PROYECTO_ID}/invitaciones"
CODIGO = "a" * 32


def invitacion(**cambios) -> dict:
    fila = {
        "id": str(uuid4()),
        "proyecto_id": str(PROYECTO_ID),
        "correo": "eli@demo.co",
        "rol": "colaborador",
        "disciplina": "electricas",
        "codigo": CODIGO,
        "vence_en": (datetime.now(UTC) + timedelta(days=7)).isoformat(),
        "estado": "pendiente",
        "invitado_por": str(USUARIO_ID),
        "creado_en": datetime.now(UTC).isoformat(),
    }
    return {**fila, **cambios}


# ------------------------------ POST invitación ------------------------------


def test_invitar_llama_a_la_funcion_y_devuelve_el_enlace(api):
    base = BaseFalsa({("rpc:crear_invitacion", "rpc"): respuesta(invitacion())})
    r = api(base).post(
        URL, json={"correo": " Eli@Demo.co ", "rol": "colaborador", "disciplina": "Electricas"}
    )
    assert r.status_code == 201
    assert r.json()["enlace"] == f"http://localhost:5173/invitaciones/{CODIGO}"
    (parametros,) = base.llamadas_a("rpc:crear_invitacion", "rpc")[0].pasos[0][1]
    assert parametros == {
        "p_proyecto": str(PROYECTO_ID),
        "p_correo": "eli@demo.co",
        "p_rol": "colaborador",
        "p_disciplina": "electricas",
        "p_invitado_por": str(USUARIO_ID),
    }


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"correo": "no-es-correo", "rol": "lector", "disciplina": "x"},
        {"correo": "a@b.co", "rol": "propietario", "disciplina": "x"},
        {"correo": "a@b.co", "rol": "lector", "disciplina": "  "},
    ],
)
def test_invitaciones_invalidas_son_422(api, cuerpo):
    assert api(BaseFalsa()).post(URL, json=cuerpo).status_code == 422


def test_el_coordinador_invita_colaboradores_y_lectores(api):
    base = BaseFalsa({("rpc:crear_invitacion", "rpc"): respuesta(invitacion(rol="lector"))})
    cuerpo = {"correo": "a@b.co", "rol": "lector", "disciplina": "coordinacion"}
    assert api(base, Rol.COORDINADOR).post(URL, json=cuerpo).status_code == 201


def test_el_coordinador_no_puede_invitar_otro_coordinador(api):
    base = BaseFalsa()
    cuerpo = {"correo": "a@b.co", "rol": "coordinador", "disciplina": "coordinacion"}
    assert api(base, Rol.COORDINADOR).post(URL, json=cuerpo).status_code == 403
    assert base.llamadas == []


def test_colaboradores_y_lectores_no_invitan(api):
    cuerpo = {"correo": "a@b.co", "rol": "lector", "disciplina": "x"}
    assert api(BaseFalsa(), Rol.COLABORADOR).post(URL, json=cuerpo).status_code == 403


def test_invitar_a_un_miembro_actual_es_409(api):
    base = BaseFalsa(
        {("rpc:crear_invitacion", "rpc"): error_bd("conflicto", "Esa persona ya es miembro")}
    )
    cuerpo = {"correo": "a@b.co", "rol": "lector", "disciplina": "x"}
    r = api(base).post(URL, json=cuerpo)
    assert (r.status_code, r.json()["detail"]) == (409, "Esa persona ya es miembro")


# ------------------------------ GET invitaciones ------------------------------


def test_listar_muestra_solo_pendientes_sin_vencer(api):
    vencida = invitacion(
        correo="viejo@demo.co", vence_en=(datetime.now(UTC) - timedelta(days=1)).isoformat()
    )
    base = BaseFalsa({("invitaciones", "select"): respuesta([invitacion(), vencida])})
    r = api(base, Rol.COORDINADOR).get(URL)
    assert r.status_code == 200
    assert [i["correo"] for i in r.json()] == ["eli@demo.co"]
    assert r.json()[0]["enlace"].endswith(CODIGO)


def test_solo_administradores_ven_las_invitaciones(api):
    assert api(BaseFalsa(), Rol.LECTOR).get(URL).status_code == 403


# ------------------------------ aceptar ------------------------------


def test_aceptar_usa_el_usuario_y_correo_del_token(api):
    aceptada = {"proyecto_id": str(PROYECTO_ID), "rol": "colaborador", "disciplina": "electricas"}
    base = BaseFalsa({("rpc:aceptar_invitacion", "rpc"): respuesta(aceptada)})
    r = api(base).post(f"/invitaciones/{CODIGO}/aceptar")
    assert r.status_code == 200
    assert r.json() == aceptada
    (parametros,) = base.llamadas_a("rpc:aceptar_invitacion", "rpc")[0].pasos[0][1]
    assert parametros == {
        "p_codigo": CODIGO,
        "p_usuario": str(USUARIO_ID),
        "p_correo": "ana@demo.co",
    }


@pytest.mark.parametrize(
    ("tipo", "estado"),
    [("no_encontrado", 404), ("prohibido", 403), ("conflicto", 409)],
)
def test_aceptar_traduce_los_rechazos_de_la_base(api, tipo, estado):
    base = BaseFalsa({("rpc:aceptar_invitacion", "rpc"): error_bd(tipo, "motivo")})
    assert api(base).post(f"/invitaciones/{CODIGO}/aceptar").status_code == estado


# ------------------------------ envío por correo ------------------------------


def base_para_invitar(respuestas: dict | None = None) -> BaseFalsa:
    return BaseFalsa(
        {
            ("rpc:crear_invitacion", "rpc"): respuesta(invitacion()),
            ("proyectos", "select"): respuesta([{"nombre": "Torre Norte"}]),
            ("perfiles", "select"): respuesta([{"nombre": "Ana Pérez"}]),
            **(respuestas or {}),
        }
    )


def test_al_invitar_se_envia_el_correo_con_el_enlace(api, cartero):
    r = api(base_para_invitar()).post(
        URL, json={"correo": "eli@demo.co", "rol": "colaborador", "disciplina": "electricas"}
    )
    assert r.status_code == 201
    assert (r.json()["correo_enviado"], r.json()["motivo_correo"]) == (True, None)
    (mensaje,) = cartero.enviados
    assert mensaje.para == "eli@demo.co"
    assert f"http://localhost:5173/invitaciones/{CODIGO}" in mensaje.texto
    assert mensaje.asunto == "Ana Pérez te invitó a «Torre Norte» en BuildBranch"


def test_se_puede_crear_la_invitacion_sin_enviar_correo(api, cartero):
    r = api(base_para_invitar()).post(
        URL,
        json={
            "correo": "eli@demo.co",
            "rol": "colaborador",
            "disciplina": "electricas",
            "enviar_correo": False,
        },
    )
    assert r.status_code == 201
    assert r.json()["correo_enviado"] is None
    assert cartero.enviados == []


@pytest.mark.parametrize(
    ("falla", "motivo"),
    [
        (CorreoNoConfigurado(), "no está configurado"),
        (CorreoNoEnviado("Gmail rechazó el usuario o la clave"), "Gmail rechazó"),
    ],
)
def test_si_el_correo_no_sale_la_invitacion_igual_se_crea(api, cartero, falla, motivo):
    cartero.falla = falla
    r = api(base_para_invitar()).post(
        URL, json={"correo": "eli@demo.co", "rol": "colaborador", "disciplina": "electricas"}
    )
    assert r.status_code == 201
    assert r.json()["correo_enviado"] is False
    assert motivo in r.json()["motivo_correo"]
    assert r.json()["enlace"].endswith(CODIGO)


def url_enviar(invitacion_id) -> str:
    return f"{URL}/{invitacion_id}/enviar"


def test_reenviar_una_invitacion_pendiente(api, cartero):
    pendiente = invitacion()
    base = base_para_invitar({("invitaciones", "select"): respuesta([pendiente])})

    r = api(base).post(url_enviar(pendiente["id"]))

    assert r.status_code == 200
    assert r.json()["correo_enviado"] is True
    assert [m.para for m in cartero.enviados] == ["eli@demo.co"]
    (consulta,) = base.llamadas_a("invitaciones", "select")
    filtros = [(n, a) for n, a, _ in consulta.pasos]
    assert ("eq", ("estado", "pendiente")) in filtros
    assert ("eq", ("proyecto_id", str(PROYECTO_ID))) in filtros
    (actividad,) = base.llamadas_a("actividad", "insert")
    assert actividad.pasos[0][1][0]["accion"] == "enviar_invitacion"


def test_reenviar_algo_que_no_es_una_invitacion_pendiente_es_404(api, cartero):
    r = api(base_para_invitar()).post(url_enviar(uuid4()))
    assert r.status_code == 404
    assert cartero.enviados == []


def test_reenviar_una_invitacion_vencida_es_409(api, cartero):
    vencida = invitacion(vence_en=(datetime.now(UTC) - timedelta(days=1)).isoformat())
    base = base_para_invitar({("invitaciones", "select"): respuesta([vencida])})
    r = api(base).post(url_enviar(vencida["id"]))
    assert r.status_code == 409
    assert cartero.enviados == []


@pytest.mark.parametrize(
    ("falla", "estado"),
    [(CorreoNoConfigurado(), 503), (CorreoNoEnviado("Gmail rechazó el usuario o la clave"), 502)],
)
def test_reenviar_explica_por_que_no_salio_el_correo(api, cartero, falla, estado):
    cartero.falla = falla
    pendiente = invitacion()
    base = base_para_invitar({("invitaciones", "select"): respuesta([pendiente])})
    r = api(base).post(url_enviar(pendiente["id"]))
    assert r.status_code == estado
    assert r.json()["detail"]


def test_un_coordinador_solo_reenvia_lo_que_podria_haber_invitado(api, cartero):
    base = base_para_invitar()
    api(base, Rol.COORDINADOR).post(url_enviar(uuid4()))
    (consulta,) = base.llamadas_a("invitaciones", "select")
    assert ("in_", ("rol", ["colaborador", "lector"])) in [(n, a) for n, a, _ in consulta.pasos]


@pytest.mark.parametrize("rol", [Rol.COLABORADOR, Rol.LECTOR])
def test_colaboradores_y_lectores_no_reenvian(api, cartero, rol):
    assert api(base_para_invitar(), rol).post(url_enviar(uuid4())).status_code == 403
    assert cartero.enviados == []
