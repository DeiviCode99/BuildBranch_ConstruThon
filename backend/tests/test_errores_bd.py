"""Traducción de errores de las funciones de la base a respuestas HTTP."""

import pytest
from fastapi import HTTPException

from app.servicios.bd import llamar_funcion
from tests.conftest import BaseFalsa, error_bd, respuesta


def test_devuelve_los_datos_de_la_funcion():
    base = BaseFalsa({("rpc:sumar", "rpc"): respuesta({"total": 3})})
    assert llamar_funcion(base, "sumar", {"a": 1}) == {"total": 3}


@pytest.mark.parametrize(
    ("mensaje", "estado"),
    [("no_encontrado", 404), ("prohibido", 403), ("conflicto", 409)],
)
def test_errores_de_negocio_se_traducen_con_su_detalle(mensaje, estado):
    base = BaseFalsa({("rpc:f", "rpc"): error_bd(mensaje, "Explicación para la persona")})
    with pytest.raises(HTTPException) as error:
        llamar_funcion(base, "f", {})
    assert (error.value.status_code, error.value.detail) == (estado, "Explicación para la persona")


def test_un_duplicado_de_la_base_es_409():
    base = BaseFalsa({("rpc:f", "rpc"): error_bd("duplicate key", codigo="23505")})
    with pytest.raises(HTTPException) as error:
        llamar_funcion(base, "f", {})
    assert error.value.status_code == 409


def test_un_error_desconocido_no_se_oculta():
    base = BaseFalsa({("rpc:f", "rpc"): error_bd("se cayó algo", codigo="XX000")})
    with pytest.raises(Exception, match="se cayó algo"):
        llamar_funcion(base, "f", {})
