"""Flujo completo del motor: leer, guardar, comparar, detectar choques, geometría y avisos."""

import pytest

from app.motor import procesar_revision
from app.motor.diferencias import Cambio, comparar
from app.motor.modelo import ElementoIfc

VIGA = (0.0, -0.15, 2.575, 5.0, 0.15, 3.025)
TUBO_BASE = (2.44, -1.5, 2.09, 2.56, 1.5, 2.21)
TUBO_ARRIBA = (2.44, -1.5, 2.29, 2.56, 1.5, 2.41)
TUBO_CHOCA = (2.44, -1.5, 2.74, 2.56, 1.5, 2.86)


def elemento(global_id, tipo, nombre, bbox) -> ElementoIfc:
    return ElementoIfc.crear(
        global_id=global_id,
        tipo_ifc=tipo,
        nombre=nombre,
        codigo=None,
        nivel="Nivel 01",
        material=None,
        propiedades={},
        bbox=bbox,
    )


def viga():
    return elemento("VIGA", "IfcBeam", "Viga V-12", VIGA)


def tubo(bbox):
    return elemento("TUBO", "IfcPipeSegment", "Tuberia B-04", bbox)


def modelo(*elementos):
    return {e.global_id: e for e in elementos}


class RepositorioEnMemoria:
    """Mismo contrato que app.motor.repositorio.Repositorio, sin base de datos."""

    def __init__(self):
        self.revisiones: dict[str, dict] = {}
        self.archivos: dict[str, bytes] = {}
        self.bases: dict[str, str] = {}  # propuesta_id -> revisión de su versión base
        self.abiertas: list[dict] = []
        self.elementos_de: dict[str, dict[str, ElementoIfc]] = {}
        self.cambios_de: dict[str, list[Cambio]] = {}
        self.choques: list[dict] = []
        self.geometrias: dict[str, dict] = {}
        self.avisos: list[dict] = []
        self.listas: list[str] = []
        self.limpiadas: list[str] = []

    def revision(self, revision_id):
        return self.revisiones.get(revision_id)

    def descargar(self, ruta):
        return self.archivos[ruta]

    def revision_base(self, propuesta_id):
        return self.bases.get(propuesta_id)

    def elementos(self, revision_id):
        return dict(self.elementos_de.get(revision_id, {}))

    def cambios(self, revision_id):
        return list(self.cambios_de.get(revision_id, []))

    def otras_propuestas(self, proyecto_id, propuesta_id):
        return [p for p in self.abiertas if p["propuesta_id"] != propuesta_id]

    def limpiar(self, revision_id):
        self.limpiadas.append(revision_id)
        self.elementos_de.pop(revision_id, None)
        self.cambios_de.pop(revision_id, None)
        self.choques = [c for c in self.choques if c["revision_a"] != revision_id]

    def guardar_elementos(self, revision_id, elementos):
        self.elementos_de[revision_id] = {e.global_id: e for e in elementos}

    def guardar_cambios(self, revision_id, cambios):
        self.cambios_de[revision_id] = list(cambios)

    def guardar_choques(self, filas):
        self.choques.extend(filas)

    def guardar_geometria(self, ruta, datos):
        self.geometrias[ruta] = datos

    def avisar(self, filas):
        self.avisos.extend(filas)

    def marcar_lista(self, revision_id):
        self.listas.append(revision_id)


def subir(repo, revision_id, nuevo, propuesta_id=None, subida_por="ana"):
    ruta = f"proy/revisiones/{revision_id}/original.ifc"
    repo.revisiones[revision_id] = {
        "id": revision_id,
        "proyecto_id": "proy",
        "propuesta_id": propuesta_id,
        "numero": 1,
        "archivo_ruta": ruta,
        "subida_por": subida_por,
    }
    repo.archivos[ruta] = revision_id.encode()
    return nuevo


@pytest.fixture
def repo():
    repo = RepositorioEnMemoria()
    repo.elementos_de["rev-v1"] = modelo(viga(), tubo(TUBO_BASE))
    repo.bases["prop-1"] = "rev-v1"
    return repo


def procesar(repo, revision_id, nuevo):
    procesar_revision(revision_id, repo=repo, leer=lambda contenido: list(nuevo.values()))


def test_la_v1_guarda_elementos_y_geometria_y_queda_lista():
    repo = RepositorioEnMemoria()
    nuevo = subir(repo, "rev-v1", modelo(viga(), tubo(TUBO_BASE)))

    procesar(repo, "rev-v1", nuevo)

    assert set(repo.elementos_de["rev-v1"]) == {"VIGA", "TUBO"}
    assert repo.cambios_de.get("rev-v1", []) == []
    assert repo.choques == []
    assert "proy/revisiones/rev-v1/geometria.json" in repo.geometrias
    assert repo.listas == ["rev-v1"]


def test_el_lector_recibe_el_archivo_de_la_revision(repo):
    recibido = []
    subir(repo, "rev-2", {}, "prop-1")
    procesar_revision(
        "rev-2", repo=repo, leer=lambda contenido: recibido.append(contenido) or [viga()]
    )
    assert recibido == [b"rev-2"]


def test_una_propuesta_sin_conflicto_guarda_el_diff_y_no_choques(repo):
    nuevo = subir(repo, "rev-2", modelo(viga(), tubo(TUBO_ARRIBA)), "prop-1")

    procesar(repo, "rev-2", nuevo)

    assert [(c.global_id, c.tipo) for c in repo.cambios_de["rev-2"]] == [("TUBO", "modificado")]
    assert repo.choques == []
    assert repo.avisos == []
    assert repo.listas == ["rev-2"]


def test_una_propuesta_que_choca_guarda_el_choque_contra_la_base_y_avisa(repo):
    nuevo = subir(repo, "rev-3", modelo(viga(), tubo(TUBO_CHOCA)), "prop-1", subida_por="luis")

    procesar(repo, "rev-3", nuevo)

    (choque,) = repo.choques
    assert (choque["revision_a"], choque["revision_b"], choque["proyecto_id"]) == (
        "rev-3",
        "rev-v1",
        "proy",
    )
    assert (choque["global_id"], choque["regla"], choque["severidad"]) == (
        "TUBO",
        "interferencia",
        "alta",
    )
    (aviso,) = repo.avisos
    assert (aviso["usuario_id"], aviso["tipo"], aviso["enlace"]) == (
        "luis",
        "choque_detectado",
        "/propuestas/prop-1",
    )
    assert "1 cruce por revisar" in aviso["titulo"]


def test_dos_propuestas_sobre_el_mismo_elemento_chocan_y_se_avisa_a_ambas(repo):
    otra = modelo(viga(), tubo(TUBO_ARRIBA))
    repo.elementos_de["rev-otra"] = otra
    repo.cambios_de["rev-otra"] = comparar(repo.elementos_de["rev-v1"], otra)
    repo.abiertas = [
        {
            "propuesta_id": "prop-2",
            "numero": 2,
            "titulo": "Subir tubería",
            "autor_id": "eva",
            "revision_id": "rev-otra",
        },
    ]
    nuevo = subir(repo, "rev-3", modelo(viga(), tubo(TUBO_CHOCA)), "prop-1", subida_por="luis")

    procesar(repo, "rev-3", nuevo)

    entre = [c for c in repo.choques if c["revision_b"] == "rev-otra"]
    assert [(c["global_id"], c["regla"]) for c in entre] == [("TUBO", "mismo_elemento")]
    assert {a["usuario_id"] for a in repo.avisos} == {"luis", "eva"}
    aviso_eva = next(a for a in repo.avisos if a["usuario_id"] == "eva")
    assert aviso_eva["enlace"] == "/propuestas/prop-2"


def test_sin_choques_con_otras_propuestas_no_se_avisa_a_sus_autores(repo):
    lejos = elemento("LEJOS", "IfcWall", "Muro", (8.0, 0.0, 0.0, 9.0, 1.0, 1.0))
    otra = modelo(viga(), tubo(TUBO_BASE), lejos)
    repo.elementos_de["rev-otra"] = otra
    repo.cambios_de["rev-otra"] = comparar(repo.elementos_de["rev-v1"], otra)
    repo.abiertas = [
        {
            "propuesta_id": "prop-2",
            "numero": 2,
            "titulo": "Muro",
            "autor_id": "eva",
            "revision_id": "rev-otra",
        },
    ]
    nuevo = subir(repo, "rev-2", modelo(viga(), tubo(TUBO_ARRIBA)), "prop-1")

    procesar(repo, "rev-2", nuevo)

    assert repo.choques == [] and repo.avisos == []


def test_la_geometria_le_dice_al_visor_que_cambio_y_donde_choca(repo):
    nuevo = subir(repo, "rev-3", modelo(viga(), tubo(TUBO_CHOCA)), "prop-1")

    procesar(repo, "rev-3", nuevo)

    geometria = repo.geometrias["proy/revisiones/rev-3/geometria.json"]
    assert geometria["revision_id"] == "rev-3"
    assert geometria["unidades"] == "m"
    assert geometria["caja"] == [0.0, -1.5, 2.575, 5.0, 1.5, 3.025]
    por_id = {e["global_id"]: e for e in geometria["elementos"]}
    assert por_id["TUBO"]["cambio"] == "modificado"
    assert por_id["VIGA"]["cambio"] is None
    assert por_id["TUBO"]["bbox"] == list(TUBO_CHOCA)
    (choque,) = geometria["choques"]
    assert (choque["global_id"], choque["con"], choque["severidad"]) == ("TUBO", "VIGA", "alta")
    assert choque["zona"] == [2.44, -0.15, 2.74, 2.56, 0.15, 2.86]


def test_los_elementos_eliminados_van_en_la_geometria_para_dibujarlos_como_fantasma(repo):
    nuevo = subir(repo, "rev-2", modelo(viga()), "prop-1")

    procesar(repo, "rev-2", nuevo)

    geometria = repo.geometrias["proy/revisiones/rev-2/geometria.json"]
    assert [(e["global_id"], e["bbox"]) for e in geometria["eliminados"]] == [
        ("TUBO", list(TUBO_BASE))
    ]


def test_reprocesar_limpia_los_resultados_anteriores_antes_de_guardar(repo):
    nuevo = subir(repo, "rev-3", modelo(viga(), tubo(TUBO_CHOCA)), "prop-1")
    procesar(repo, "rev-3", nuevo)
    procesar(repo, "rev-3", nuevo)

    assert repo.limpiadas == ["rev-3", "rev-3"]
    assert len([c for c in repo.choques if c["revision_a"] == "rev-3"]) == 1


def test_si_la_version_base_no_esta_procesada_falla_con_un_mensaje_claro(repo):
    repo.elementos_de["rev-v1"] = {}
    nuevo = subir(repo, "rev-2", modelo(viga()), "prop-1")

    with pytest.raises(ValueError, match="versión base"):
        procesar(repo, "rev-2", nuevo)

    assert repo.listas == [] and "rev-2" not in repo.elementos_de


def test_un_ifc_sin_elementos_constructivos_falla_con_un_mensaje_claro(repo):
    subir(repo, "rev-2", {}, "prop-1")
    with pytest.raises(ValueError, match="no tiene elementos"):
        procesar(repo, "rev-2", {})
    assert repo.listas == []


def test_una_revision_que_no_existe_falla():
    with pytest.raises(ValueError, match="no existe"):
        procesar(RepositorioEnMemoria(), "nada", {})
