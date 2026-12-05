"""El recorrido completo por la API: ver conflictos, elegir, previsualizar y aprobar.

Usa IFC reales y una base en memoria que sí filtra. Las reglas SQL de decidir_propuesta
no se ejecutan aquí: solo se revisa qué le pide la API.
"""

from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

pytest.importorskip("ifcopenshell")

from app.motor.lector import leer_elementos  # noqa: E402
from app.schemas.comunes import Rol  # noqa: E402
from tests.conftest import PROYECTO_ID, USUARIO_ID, BaseFalsa, respuesta  # noqa: E402

CASOS = Path(__file__).resolve().parents[2] / "samples" / "conflictos"
PROPUESTA = str(uuid4())
V1, V2 = str(uuid4()), str(uuid4())
AUTOR = str(uuid4())


class _Tabla:
    def __init__(self, base, nombre):
        self.base, self.nombre = base, nombre
        self.filtros, self.accion, self.datos = [], "select", None
        self.orden, self.corte = None, None

    def select(self, *_):
        return self

    def eq(self, campo, valor):
        self.filtros.append((campo, valor))
        return self

    def order(self, campo, desc=False):
        self.orden = (campo, desc)
        return self

    def limit(self, cuantos):
        self.corte = (0, cuantos)
        return self

    def range(self, desde, hasta):
        self.corte = (desde, hasta - desde + 1)
        return self

    def insert(self, datos):
        self.accion, self.datos = "insert", datos if isinstance(datos, list) else [datos]
        return self

    def upsert(self, datos, on_conflict):
        self.accion, self.datos, self.unicos = "upsert", datos, on_conflict.split(",")
        return self

    def delete(self):
        self.accion = "delete"
        return self

    def execute(self):
        filas = self.base.tablas.setdefault(self.nombre, [])
        if self.accion == "insert":
            filas.extend(dict(f) for f in self.datos)
            return respuesta(self.datos)
        if self.accion == "upsert":
            clave = [self.datos[c] for c in self.unicos]
            filas[:] = [f for f in filas if [f[c] for c in self.unicos] != clave]
            filas.append(dict(self.datos))
            return respuesta([self.datos])
        elegidas = [f for f in filas if all(f.get(c) == v for c, v in self.filtros)]
        if self.accion == "delete":
            filas[:] = [f for f in filas if f not in elegidas]
            return respuesta(elegidas)
        if self.orden:
            elegidas.sort(key=lambda f: f[self.orden[0]], reverse=self.orden[1])
        if self.corte:
            elegidas = elegidas[self.corte[0] : self.corte[0] + self.corte[1]]
        return respuesta([dict(f) for f in elegidas])


class BaseEnMemoria(BaseFalsa):
    def __init__(self):
        super().__init__()
        self.tablas: dict[str, list[dict]] = {}
        self.pedidos: list[dict] = []

    def table(self, nombre):
        return _Tabla(self, nombre)

    def rpc(self, funcion, parametros):
        self.pedidos.append(parametros)
        hecho = {
            "decision": {
                "id": str(uuid4()),
                "propuesta_id": PROPUESTA,
                "revision_id": str(uuid4()),
                "tipo": "aprobacion",
                "comentario": None,
                "decidido_por": str(USUARIO_ID),
                "fecha": "2026-12-05T10:00:00Z",
            },
            "propuesta": {**self.tablas["propuestas"][0], "estado": "aprobada"},
            "version_nueva": 3,
        }
        return SimpleNamespace(execute=lambda: respuesta(hecho))


def armar(rama: str) -> BaseEnMemoria:
    """v1 = modelo base, v2 = estructuras ya aprobada, y una propuesta nacida en v1."""
    base = BaseEnMemoria()
    revisiones = {}
    for nombre, archivo in (("base", "00-base"), ("principal", "a-estructuras"), ("rama", rama)):
        revision_id = str(uuid4())
        revisiones[nombre] = revision_id
        ruta = f"{PROYECTO_ID}/revisiones/{revision_id}/original.ifc"
        contenido = (CASOS / f"{archivo}.ifc").read_bytes()
        base.subidos[f"proyectos/{ruta}"] = contenido
        base.table("revisiones").insert(
            {
                "id": revision_id,
                "archivo_ruta": ruta,
                "estado": "lista",
                "numero": 1,
                "propuesta_id": PROPUESTA if nombre == "rama" else None,
            }
        ).execute()
        base.table("elementos").insert(
            [e.a_fila(revision_id) for e in leer_elementos(contenido)]
        ).execute()
    base.revisiones = revisiones
    base.tablas["proyectos"] = [{"id": str(PROYECTO_ID), "version_principal_id": V2}]
    base.tablas["versiones"] = [
        {"id": V1, "numero": 1, "revision_id": revisiones["base"]},
        {"id": V2, "numero": 2, "revision_id": revisiones["principal"]},
    ]
    base.tablas["propuestas"] = [
        {
            "id": PROPUESTA,
            "proyecto_id": str(PROYECTO_ID),
            "numero": 2,
            "titulo": "Rama",
            "autor_id": AUTOR,
            "disciplina": "arquitectura",
            "base_version_id": V1,
            "estado": "abierta",
            "desactualizada": True,
            "creado_en": "2026-12-05T09:00:00Z",
            "actualizado_en": "2026-12-05T09:00:00Z",
        }
    ]
    return base


FUSION = f"/propuestas/{PROPUESTA}/fusion"
DECISION = f"/propuestas/{PROPUESTA}/decision"


def elegir(cliente, estado, eleccion, motivo=None, **cambios):
    cuerpo = {
        "clave": estado["conflictos"][0]["clave"],
        "eleccion": eleccion,
        "motivo": motivo,
        "revision_id": estado["rama_revision_id"],
        "version_principal_id": estado["version_principal_id"],
    }
    return cliente.put(f"{FUSION}/resoluciones", json=cuerpo | cambios)


def test_muestra_el_conflicto_con_los_tres_estados(api):
    cliente = api(armar("c-mismo-objeto"), Rol.COORDINADOR)

    estado = cliente.get(FUSION).json()

    assert estado["requiere_fusion"] and estado["puede_resolver"]
    assert estado["pendientes"] == 1
    (conflicto,) = estado["conflictos"]
    assert conflicto["tipo"] == "mismo_elemento"
    assert len({str(conflicto[k]["posicion"]) for k in ("base", "principal", "rama")}) == 3


def test_no_se_aprueba_ni_se_previsualiza_con_conflictos_pendientes(api):
    base = armar("c-mismo-objeto")
    cliente = api(base, Rol.COORDINADOR)

    for respuesta_api in (
        cliente.post(DECISION, json={"tipo": "aprobacion"}),
        cliente.post(f"{FUSION}/vista-previa"),
    ):
        assert respuesta_api.status_code == 409
        assert "Falta elegir" in respuesta_api.json()["detail"]
    assert base.pedidos == []


def test_elegir_y_aprobar_publica_el_ifc_fusionado(api):
    base = armar("c-mismo-objeto")
    cliente = api(base, Rol.COORDINADOR)
    estado = cliente.get(FUSION).json()

    despues = elegir(cliente, estado, "rama").json()
    assert despues["pendientes"] == 0
    assert despues["conflictos"][0]["eleccion"] == "rama"
    previa = cliente.post(f"{FUSION}/vista-previa").json()
    assert previa["ifc_url"] and previa["geometria_url"]
    assert cliente.post(DECISION, json={"tipo": "aprobacion"}).status_code == 200

    (pedido,) = base.pedidos
    assert pedido["p_version_principal"] == V2
    assert pedido["p_revision_origen"] == base.revisiones["rama"]
    fusion = pedido["p_revision_fusion"]
    (fila,) = [r for r in base.tablas["revisiones"] if r["id"] == fusion]
    assert (fila["fusion_de"], fila["propuesta_id"], fila["numero"]) == (PROPUESTA, None, 3)
    publicado = base.subidos[f"proyectos/{fila['archivo_ruta']}"]
    elementos = {e.nombre: e for e in leer_elementos(publicado)}
    assert elementos["Columna C-01"], "lo aprobado antes no se pierde"
    assert elementos["Pared P-02"].posicion[0] == pytest.approx(4.1)
    assert [e for e in base.tablas["elementos"] if e["revision_id"] == fusion]


def test_si_la_base_rechaza_la_aprobacion_la_fusion_se_descarta(api):
    base = armar("b-fusion-limpia")

    def falla(*_):
        raise RuntimeError("caída")

    base.rpc = falla
    cliente = api(base, Rol.COORDINADOR)
    with pytest.raises(RuntimeError):
        cliente.post(DECISION, json={"tipo": "aprobacion"})
    assert len(base.tablas["revisiones"]) == 3
    assert len(base.borrados) == 2


def test_la_eleccion_caduca_si_llega_otra_revision_o_cambia_la_principal(api):
    cliente = api(armar("c-mismo-objeto"), Rol.COORDINADOR)
    estado = cliente.get(FUSION).json()

    assert elegir(cliente, estado, "rama", revision_id=str(uuid4())).status_code == 409
    assert elegir(cliente, estado, "rama", version_principal_id=V1).status_code == 409


def test_conservar_ambos_exige_motivo_y_solo_vale_en_colisiones(api):
    cliente = api(armar("e-colision"), Rol.COORDINADOR)
    estado = cliente.get(FUSION).json()
    assert elegir(cliente, estado, "ambos").status_code == 422
    assert elegir(cliente, estado, "ambos", "El ducto pasa por una camisa").status_code == 200

    cliente = api(armar("c-mismo-objeto"), Rol.COORDINADOR)
    estado = cliente.get(FUSION).json()
    assert elegir(cliente, estado, "ambos", "motivo").status_code == 422


@pytest.mark.parametrize("rol", [Rol.COLABORADOR, Rol.LECTOR])
def test_solo_propietario_o_coordinador_eligen(api, rol):
    cliente = api(armar("c-mismo-objeto"), rol)
    estado = cliente.get(FUSION).json()
    assert estado["puede_resolver"] is False
    assert elegir(cliente, estado, "rama").status_code == 403


def test_un_coordinador_no_elige_en_su_propia_propuesta(api):
    base = armar("c-mismo-objeto")
    base.tablas["propuestas"][0]["autor_id"] = str(USUARIO_ID)
    cliente = api(base, Rol.COORDINADOR)
    assert elegir(cliente, cliente.get(FUSION).json(), "rama").status_code == 403
