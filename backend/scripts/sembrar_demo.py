"""Crea (o actualiza) las cuentas de demo y el proyecto de ejemplo en Supabase.

Uso, desde backend/ con el entorno activado y el .env con las claves de Supabase:

    $env:DEMO_CLAVE = "una-clave-para-el-jurado"   # PowerShell
    python -m scripts.sembrar_demo

La clave NO se guarda en el repositorio: se pasa por variable de entorno.
Opcional: DEMO_DOMINIO (por defecto buildbranch.demo).
"""

import os
import sys

from app.db import get_db
from app.servicios.demo import sembrar


def main() -> int:
    clave = os.environ.get("DEMO_CLAVE", "")
    if not clave:
        print("Falta la variable DEMO_CLAVE con la clave para las cuentas del jurado.")
        return 1
    resultado = sembrar(get_db(), clave, os.environ.get("DEMO_DOMINIO", "buildbranch.demo"))
    print(f"Proyecto de ejemplo: {resultado['proyecto_id']}")
    for correo, rol in resultado["cuentas"].items():
        print(f"  {rol:<12} {correo}")
    print("Todas con la clave de DEMO_CLAVE.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
