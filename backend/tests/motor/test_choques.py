"""Detección de choques por cajas envolventes (el 'merge conflict' físico de BuildBranch)."""

from app.motor.choques import entre_propuestas, interferencias
from app.motor.diferencias import comparar
from app.motor.modelo import ElementoIfc

# Cajas tomadas de los samples (en metros)
VIGA = (0.0, -0.15, 2.575, 5.0, 0.15, 3.025)
TUBO_BASE = (2.44, -1.5, 2.09, 2.56, 1.5, 2.21)  # 01: cota 2150, pasa por debajo
TUBO_ARRIBA = (2.44, -1.5, 2.29, 2.56, 1.5, 2.41)  # 02: cota 2350, sigue libre
TUBO_CHOCA = (2.44, -1.5, 2.74, 2.56, 1.5, 2.86)  # 03: cota 2800, atraviesa la viga


def viga() -> ElementoIfc:
    return ElementoIfc.crear(
        global_id="VIGA",
        tipo_ifc="IfcBeam",
        nombre="Viga V-12",
        codigo="V-12",
        nivel="Nivel 01",
        material="Concreto",
        propiedades={},
        bbox=VIGA,
    )


def tubo(bbox, global_id: str = "TUBO") -> ElementoIfc:
    return ElementoIfc.crear(
        global_id=global_id,
        tipo_ifc="IfcPipeSegment",
        nombre="Tuberia B-04",
        codigo="B-04",
        nivel="Nivel 01",
        material=None,
        propiedades={},
        bbox=bbox,
    )


def modelo(*elementos: ElementoIfc) -> dict[str, ElementoIfc]:
    return {e.global_id: e for e in elementos}


def choques_contra_base(base, nuevo):
    return interferencias(nuevo, base, comparar(base, nuevo))


def test_mover_el_tubo_sin_tocar_la_viga_no_genera_choques():
    base = modelo(viga(), tubo(TUBO_BASE))
    assert choques_contra_base(base, modelo(viga(), tubo(TUBO_ARRIBA))) == []


def test_mover_el_tubo_dentro_de_la_viga_genera_un_choque_alto():
    base = modelo(viga(), tubo(TUBO_BASE))
    (choque,) = choques_contra_base(base, modelo(viga(), tubo(TUBO_CHOCA)))

    assert (choque.global_id, choque.regla, choque.severidad) == ("TUBO", "interferencia", "alta")
    assert choque.propiedades["con"] == "VIGA"
    assert choque.propiedades["penetracion_mm"] == 120
    assert choque.propiedades["zona"] == [2.44, -0.15, 2.74, 2.56, 0.15, 2.86]
    assert "Tuberia B-04" in choque.explicacion and "Viga V-12" in choque.explicacion
    assert "120 mm" in choque.explicacion


def test_una_penetracion_pequena_es_severidad_media():
    roza = (2.44, -1.5, 2.545, 2.56, 1.5, 2.6)  # entra 25 mm en la viga
    base = modelo(viga(), tubo(TUBO_BASE))
    (choque,) = choques_contra_base(base, modelo(viga(), tubo(roza)))
    assert (choque.severidad, choque.propiedades["penetracion_mm"]) == ("media", 25)


def test_tocarse_o_rozar_menos_de_10_mm_no_es_choque():
    apoyado = (2.44, -1.5, 2.455, 2.56, 1.5, 2.575)  # justo debajo de la viga
    roce = (2.44, -1.5, 2.46, 2.56, 1.5, 2.58)  # entra 5 mm
    base = modelo(viga(), tubo(TUBO_BASE))
    assert choques_contra_base(base, modelo(viga(), tubo(apoyado))) == []
    assert choques_contra_base(base, modelo(viga(), tubo(roce))) == []


def test_un_choque_que_ya_existia_en_la_base_no_se_le_cobra_a_la_propuesta():
    base = modelo(viga(), tubo(TUBO_CHOCA))
    nuevo = modelo(viga(), tubo(TUBO_CHOCA, global_id="TUBO"), tubo(TUBO_ARRIBA, "OTRO"))
    assert choques_contra_base(base, nuevo) == []


def test_un_elemento_nuevo_que_choca_tambien_cuenta():
    base = modelo(viga())
    (choque,) = choques_contra_base(base, modelo(viga(), tubo(TUBO_CHOCA, "NUEVO")))
    assert (choque.global_id, choque.propiedades["con"]) == ("NUEVO", "VIGA")


def test_elementos_sin_geometria_se_ignoran():
    base = modelo(viga())
    assert choques_contra_base(base, modelo(viga(), tubo(None, "SIN_FORMA"))) == []


def test_dos_propuestas_que_cambian_el_mismo_elemento_chocan():
    base = modelo(viga(), tubo(TUBO_BASE))
    mia = modelo(viga(), tubo(TUBO_ARRIBA))
    otra = modelo(viga(), tubo(TUBO_CHOCA))

    (choque,) = entre_propuestas(mia, comparar(base, mia), otra, comparar(base, otra))

    assert (choque.global_id, choque.regla, choque.severidad) == ("TUBO", "mismo_elemento", "alta")
    assert "Tuberia B-04" in choque.explicacion


def test_cambios_de_dos_propuestas_que_se_cruzan_en_el_espacio_chocan():
    base = modelo(viga())
    tubo_mio = tubo(TUBO_CHOCA, "TUBO_MIO")
    ducto = ElementoIfc.crear(
        global_id="DUCTO",
        tipo_ifc="IfcDuctSegment",
        nombre="Ducto D-01",
        codigo="D-01",
        nivel="Nivel 01",
        material=None,
        propiedades={},
        bbox=(1.0, -0.2, 2.7, 4.0, 0.2, 2.9),
    )
    mia, otra = modelo(viga(), tubo_mio), modelo(viga(), ducto)

    (choque,) = entre_propuestas(mia, comparar(base, mia), otra, comparar(base, otra))

    assert (choque.global_id, choque.regla) == ("TUBO_MIO", "interferencia_entre_propuestas")
    assert choque.propiedades["con"] == "DUCTO"


def test_propuestas_que_no_se_tocan_no_chocan():
    base = modelo(viga(), tubo(TUBO_BASE))
    mia = modelo(viga(), tubo(TUBO_ARRIBA))
    otra = modelo(viga(), tubo(TUBO_BASE), tubo((8.0, 0, 0, 9.0, 1.0, 1.0), "LEJOS"))
    assert entre_propuestas(mia, comparar(base, mia), otra, comparar(base, otra)) == []


def test_choque_se_convierte_en_fila_de_la_tabla():
    base = modelo(viga(), tubo(TUBO_BASE))
    (choque,) = choques_contra_base(base, modelo(viga(), tubo(TUBO_CHOCA)))
    fila = choque.a_fila("proyecto", "rev-a", "rev-b")
    assert fila == {
        "proyecto_id": "proyecto",
        "revision_a": "rev-a",
        "revision_b": "rev-b",
        "global_id": "TUBO",
        "severidad": "alta",
        "regla": "interferencia",
        "propiedades": choque.propiedades,
        "explicacion": choque.explicacion,
    }
