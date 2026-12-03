"""Datos de demo para el jurado: cuentas de prueba en un proyecto de ejemplo.

El criterio B de la hackathon pide que otra persona use la solución sin ayuda: el
frontend muestra un botón por cuenta. Se puede correr varias veces sin duplicar nada.
Se ejecuta con: python -m scripts.sembrar_demo (ver backend/README.md).
"""

from dataclasses import dataclass

from supabase import Client

from app.schemas.comunes import Rol
from app.servicios.bd import llamar_funcion

NOMBRE_PROYECTO = "Edificio demo BuildBranch"
DESCRIPCION_PROYECTO = "Proyecto de ejemplo para probar BuildBranch"
LARGO_MINIMO_CLAVE = 8


@dataclass(frozen=True)
class CuentaDemo:
    alias: str  # parte del correo antes de la @
    nombre: str
    rol: Rol
    disciplina: str


# La guía pide coordinador + colaborador de Arquitectura + colaborador de Instalaciones.
# El proyecto necesita además un propietario: es la cuenta que lo crea.
CUENTAS = (
    CuentaDemo("propietario", "Paula Propietaria", Rol.PROPIETARIO, "coordinacion"),
    CuentaDemo("coordinador", "Camilo Coordinador", Rol.COORDINADOR, "coordinacion"),
    CuentaDemo("arquitectura", "Ana Arquitecta", Rol.COLABORADOR, "arquitectura"),
    CuentaDemo("instalaciones", "Iván Instalaciones", Rol.COLABORADOR, "hidrosanitarias"),
)


def sembrar(db: Client, clave: str, dominio: str = "buildbranch.demo") -> dict:
    if len(clave) < LARGO_MINIMO_CLAVE:
        raise ValueError(f"La clave de demo debe tener al menos {LARGO_MINIMO_CLAVE} caracteres")

    existentes = {
        u.email.lower(): str(u.id) for u in db.auth.admin.list_users(page=1, per_page=1000)
    }
    ids = {
        c.alias: _asegurar_usuario(db, c, f"{c.alias}@{dominio}", clave, existentes)
        for c in CUENTAS
    }

    propietario = next(c for c in CUENTAS if c.rol == Rol.PROPIETARIO)
    proyecto_id = _asegurar_proyecto(db, ids[propietario.alias], propietario.disciplina)

    # crear_proyecto ya agregó al propietario; el resto entra o se actualiza
    db.table("miembros").upsert(
        [
            {
                "proyecto_id": proyecto_id,
                "usuario_id": ids[c.alias],
                "rol": c.rol,
                "disciplina": c.disciplina,
            }
            for c in CUENTAS
            if c.rol != Rol.PROPIETARIO
        ],
        on_conflict="proyecto_id,usuario_id",
    ).execute()

    return {
        "proyecto_id": proyecto_id,
        "cuentas": {f"{c.alias}@{dominio}": c.rol for c in CUENTAS},
    }


def _asegurar_usuario(
    db: Client, cuenta: CuentaDemo, correo: str, clave: str, existentes: dict[str, str]
) -> str:
    metadatos = {"nombre": cuenta.nombre, "empresa": "Demo BuildBranch"}
    if correo in existentes:
        # Ya existe: se restablece la clave para que siempre funcione la publicada
        db.auth.admin.update_user_by_id(
            existentes[correo], {"password": clave, "user_metadata": metadatos}
        )
        return existentes[correo]
    creado = db.auth.admin.create_user(
        {"email": correo, "password": clave, "email_confirm": True, "user_metadata": metadatos}
    )
    return str(creado.user.id)


def _asegurar_proyecto(db: Client, propietario_id: str, disciplina: str) -> str:
    encontrado = (
        db.table("proyectos")
        .select("id")
        .eq("nombre", NOMBRE_PROYECTO)
        .eq("propietario_id", propietario_id)
        .limit(1)
        .execute()
        .data
    )
    if encontrado:
        return encontrado[0]["id"]
    creado = llamar_funcion(
        db,
        "crear_proyecto",
        {
            "p_nombre": NOMBRE_PROYECTO,
            "p_descripcion": DESCRIPCION_PROYECTO,
            "p_propietario": propietario_id,
            "p_disciplina": disciplina,
        },
    )
    return creado["id"]
