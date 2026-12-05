"""Motor IFC: convierte un IFC subido en elementos, diff, choques y geometría para el visor.

Contrato con la API: cuando se sube un IFC, la API guarda el archivo en Storage,
crea la revisión en estado "procesando" y llama en segundo plano a
procesar_revision(revision_id, db) (desde app/servicios/procesamiento.py). El motor:

1. Lee elementos, nivel, material, propiedades y caja envolvente (IfcOpenShell) -> elementos.
2. Si la revisión es de una propuesta, la compara con la versión base por GlobalId -> cambios.
3. Busca choques: lo que la revisión agregó o movió contra el resto del modelo (revision_b
   = base) y contra la última revisión lista de cada otra propuesta abierta -> choques.
4. Sube geometria.json junto al IFC: {proyecto_id}/revisiones/{revision_id}/geometria.json
5. Avisa a quien subió el archivo (y al autor de la otra propuesta) si hay choques.
6. Deja la revisión en "lista".

Si algo falla lanza una excepción con un mensaje para personas; procesamiento.py deja la
revisión en "error" con ese texto y avisa. Reprocesar es seguro: primero se borran los
resultados anteriores de la revisión.

Piezas: modelo (ElementoIfc), lector (IfcOpenShell), diferencias, choques, geometria
(puras, sin base de datos) y repositorio (todo el acceso a Supabase).
"""

from collections.abc import Callable

from app.motor.choques import Choque, entre_propuestas, interferencias
from app.motor.diferencias import comparar
from app.motor.geometria import armar_geometria
from app.motor.lector import leer_elementos
from app.motor.modelo import ElementoIfc

SIN_BASE = (
    "La versión base de la propuesta todavía no tiene elementos procesados. "
    "Reprocesa la versión base y vuelve a subir o reprocesar esta revisión."
)
SIN_ELEMENTOS = "El IFC no tiene elementos constructivos (muros, vigas, tuberías...) para analizar."


def procesar_revision(
    revision_id: str,
    db=None,
    *,
    repo=None,
    leer: Callable[[bytes], list[ElementoIfc]] | None = None,
) -> None:
    if repo is None:
        from app.db import get_db
        from app.motor.repositorio import Repositorio

        repo = Repositorio(db if db is not None else get_db())
    leer = leer or leer_elementos

    revision = repo.revision(revision_id)
    if revision is None:
        raise ValueError("La revisión no existe")
    propuesta_id = revision["propuesta_id"]

    base_id, base = None, {}
    if propuesta_id:
        base_id = repo.revision_base(propuesta_id)
        base = repo.elementos(base_id) if base_id else {}
        if not base:
            raise ValueError(SIN_BASE)

    nuevo = {e.global_id: e for e in leer(repo.descargar(revision["archivo_ruta"]))}
    if not nuevo:
        raise ValueError(SIN_ELEMENTOS)

    repo.limpiar(revision_id)
    repo.guardar_elementos(revision_id, list(nuevo.values()))

    cambios, choques, avisos = [], [], []
    if base_id:
        cambios = comparar(base, nuevo)
        repo.guardar_cambios(revision_id, cambios)
        choques, avisos = _choques(repo, revision, base_id, base, nuevo, cambios)

    carpeta = revision["archivo_ruta"].rsplit("/", 1)[0]
    repo.guardar_geometria(
        f"{carpeta}/geometria.json",
        armar_geometria(revision_id, nuevo, base, cambios, [c for c, _ in choques]),
    )
    if avisos:
        repo.avisar(avisos)
    repo.marcar_lista(revision_id)


def _choques(repo, revision, base_id, base, nuevo, cambios):
    """Detecta y guarda los choques; devuelve [(choque, revision_b)] y los avisos a enviar."""
    proyecto_id, revision_id = revision["proyecto_id"], revision["id"]
    encontrados: list[tuple[Choque, str]] = [
        (c, base_id) for c in interferencias(nuevo, base, cambios)
    ]
    avisos: list[dict] = []

    for otra in repo.otras_propuestas(proyecto_id, revision["propuesta_id"]):
        suyos = entre_propuestas(
            nuevo, cambios, repo.elementos(otra["revision_id"]), repo.cambios(otra["revision_id"])
        )
        if suyos:
            encontrados.extend((c, otra["revision_id"]) for c in suyos)
            avisos.append(
                _aviso(
                    otra["autor_id"],
                    proyecto_id,
                    otra["propuesta_id"],
                    f"{_cuantos(suyos)} con otra propuesta abierta",
                    suyos,
                )
            )

    if encontrados:
        repo.guardar_choques(
            [c.a_fila(proyecto_id, revision_id, revision_b) for c, revision_b in encontrados]
        )
        todos = [c for c, _ in encontrados]
        avisos.insert(
            0,
            _aviso(
                revision["subida_por"],
                proyecto_id,
                revision["propuesta_id"],
                f"{_cuantos(todos)} en la revisión {revision['numero']}",
                todos,
            ),
        )
    return encontrados, avisos


def _cuantos(choques) -> str:
    """'2 conflictos potenciales' o, si nada cruza otra propuesta, '1 interferencia'."""
    potenciales = [c for c in choques if c.regla != "interferencia"]
    if potenciales:
        n = len(potenciales)
        return f"{n} conflicto potencial" if n == 1 else f"{n} conflictos potenciales"
    return f"{len(choques)} interferencia" + ("" if len(choques) == 1 else "s")


def _aviso(usuario_id, proyecto_id, propuesta_id, titulo, choques) -> dict:
    texto = choques[0].explicacion
    if len(choques) > 1:
        texto += f" Y {len(choques) - 1} más."
    return {
        "usuario_id": usuario_id,
        "proyecto_id": proyecto_id,
        "tipo": "choque_detectado",
        "titulo": titulo[0].upper() + titulo[1:],
        "texto": texto,
        "enlace": f"/propuestas/{propuesta_id}",
    }
