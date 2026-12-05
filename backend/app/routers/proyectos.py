"""Proyectos: el "repositorio".

Rutas de la guía:
- POST /proyectos
- GET /proyectos
- GET /proyectos/{id}
- PATCH /proyectos/{id}
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.auth import EsMiembro, EsPropietario, UsuarioActual
from app.db import Db
from app.schemas.proyectos import (
    Proyecto,
    ProyectoConMiRol,
    ProyectoCrear,
    ProyectoEditar,
    ProyectoEliminado,
    ProyectoResumen,
)
from app.servicios.actividad import registrar_actividad
from app.servicios.archivos import limpiar_archivos_proyecto, rutas_archivos_proyecto
from app.servicios.bd import llamar_funcion

router = APIRouter(tags=["proyectos"])


@router.post("/proyectos", response_model=Proyecto, status_code=status.HTTP_201_CREATED)
def crear_proyecto(datos: ProyectoCrear, usuario: UsuarioActual, db: Db) -> Proyecto:
    creado = llamar_funcion(
        db,
        "crear_proyecto",
        {
            "p_nombre": datos.nombre,
            "p_descripcion": datos.descripcion,
            "p_propietario": str(usuario.id),
            "p_disciplina": datos.disciplina,
        },
    )
    return Proyecto.model_validate(creado)


@router.get("/proyectos", response_model=list[ProyectoConMiRol])
def listar_mis_proyectos(
    usuario: UsuarioActual, db: Db, incluir_archivados: bool = False
) -> list[ProyectoConMiRol]:
    respuesta = (
        db.table("miembros")
        .select("rol, disciplina, proyectos(*)")
        .eq("usuario_id", str(usuario.id))
        .execute()
    )
    proyectos = [
        ProyectoConMiRol(**fila["proyectos"], mi_rol=fila["rol"], mi_disciplina=fila["disciplina"])
        for fila in respuesta.data
    ]
    if not incluir_archivados:
        proyectos = [p for p in proyectos if not p.archivado]
    return sorted(proyectos, key=lambda p: p.creado_en, reverse=True)


@router.get("/proyectos/{proyecto_id}", response_model=ProyectoResumen)
def ver_proyecto(proyecto_id: UUID, miembro: EsMiembro, db: Db) -> ProyectoResumen:
    proyecto = db.table("proyectos").select("*").eq("id", str(proyecto_id)).execute().data[0]
    propuestas = (
        db.table("propuestas")
        .select("id", count="exact", head=True)
        .eq("proyecto_id", str(proyecto_id))
        .in_("estado", ["abierta", "ajustes"])
        .execute()
    )
    choques = (
        db.table("choques")
        .select("id", count="exact", head=True)
        .eq("proyecto_id", str(proyecto_id))
        .eq("estado", "abierto")
        .execute()
    )
    return ProyectoResumen(
        **proyecto,
        mi_rol=miembro.rol,
        mi_disciplina=miembro.disciplina,
        propuestas_abiertas=propuestas.count or 0,
        choques_abiertos=choques.count or 0,
    )


@router.patch("/proyectos/{proyecto_id}", response_model=Proyecto)
def editar_proyecto(
    proyecto_id: UUID, datos: ProyectoEditar, miembro: EsPropietario, db: Db
) -> Proyecto:
    cambios = datos.model_dump(exclude_unset=True)
    respuesta = db.table("proyectos").update(cambios).eq("id", str(proyecto_id)).execute()
    accion = {True: "archivar_proyecto", False: "desarchivar_proyecto"}.get(
        cambios.get("archivado"), "editar_proyecto"
    )
    registrar_actividad(db, proyecto_id, miembro.usuario_id, accion, cambios)
    return Proyecto.model_validate(respuesta.data[0])


@router.delete("/proyectos/{proyecto_id}", response_model=ProyectoEliminado)
def eliminar_proyecto(proyecto_id: UUID, miembro: EsPropietario, db: Db) -> ProyectoEliminado:
    rutas = rutas_archivos_proyecto(db, proyecto_id)
    eliminados = (
        db.table("proyectos")
        .delete()
        .eq("id", str(proyecto_id))
        .eq("propietario_id", str(miembro.usuario_id))
        .execute()
        .data
    )
    if not eliminados:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado")
    return ProyectoEliminado(archivos_pendientes=limpiar_archivos_proyecto(db, rutas))
