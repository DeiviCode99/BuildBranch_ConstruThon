"""Lectura de IFC reales (samples del repo). Requiere IfcOpenShell; si no está, se saltan."""

from pathlib import Path

import pytest

pytest.importorskip("ifcopenshell")

from app.motor.choques import interferencias  # noqa: E402
from app.motor.diferencias import comparar  # noqa: E402
from app.motor.lector import IfcInvalido, leer_elementos  # noqa: E402

SAMPLES = Path(__file__).resolve().parents[3] / "samples"
VIGA = "0eNPjkaTzRmO$jHQWptJdB"
TUBO = "26RorGZHrLZxaELmVVg75_"


def leer(nombre: str):
    return {e.global_id: e for e in leer_elementos((SAMPLES / nombre).read_bytes())}


def test_lee_los_elementos_con_sus_datos():
    modelo = leer("01-version-base.ifc")
    assert set(modelo) == {VIGA, TUBO}

    viga = modelo[VIGA]
    assert (viga.tipo_ifc, viga.nombre, viga.codigo, viga.nivel) == (
        "IfcBeam",
        "Viga V-12",
        "V-12",
        "Nivel 01",
    )
    assert modelo[TUBO].propiedades == {"BuildBranch_Demo": {"CotaEjeMM": 2150}}
    assert viga.huella


def test_la_caja_esta_en_metros_y_en_coordenadas_globales():
    viga = leer("01-version-base.ifc")[VIGA]
    assert viga.bbox == pytest.approx((0.0, -0.15, 2.575, 5.0, 0.15, 3.025), abs=0.002)

    tubo = leer("03-propuesta-con-conflicto.ifc")[TUBO]
    assert tubo.bbox == pytest.approx((2.44, -1.5, 2.74, 2.56, 1.5, 2.86), abs=0.002)


def test_un_archivo_que_no_es_ifc_se_rechaza_con_un_mensaje_claro():
    with pytest.raises(IfcInvalido):
        leer_elementos(b"esto no es un IFC")


def test_con_los_samples_la_propuesta_sin_conflicto_no_choca():
    base, nuevo = leer("01-version-base.ifc"), leer("02-propuesta-sin-conflicto.ifc")
    cambios = comparar(base, nuevo)
    assert [(c.global_id, c.tipo) for c in cambios] == [(TUBO, "modificado")]
    assert interferencias(nuevo, base, cambios) == []


def test_con_los_samples_la_propuesta_con_conflicto_choca_con_la_viga():
    base, nuevo = leer("01-version-base.ifc"), leer("03-propuesta-con-conflicto.ifc")
    (choque,) = interferencias(nuevo, base, comparar(base, nuevo))
    assert (choque.global_id, choque.propiedades["con"], choque.severidad) == (TUBO, VIGA, "alta")
