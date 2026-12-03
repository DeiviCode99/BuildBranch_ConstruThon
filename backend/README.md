# Backend de BuildBranch

API en FastAPI (Python 3.12) sobre Supabase: cuentas, proyectos, miembros, propuestas,
diff de IFC, choques, decisiones, asistente y avisos.
La arquitectura completa está en [`docs/`](../docs/).

## Primer uso (Windows, PowerShell)

```powershell
cd backend
py -3.12 -m venv .venv            # o: conda create -n buildbranch python=3.12
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env            # y llenar las claves (nunca se sube)
uvicorn app.main:app --reload
```

Abrir http://localhost:8000/docs para probar las rutas.

## Antes de abrir un PR

```powershell
ruff check .
pytest
```

Son los mismos chequeos que corre el CI.

## Estructura

```
backend/
├── app/
│   ├── main.py          # crea la app, CORS, /health y registra las rutas
│   ├── config.py        # variables de entorno (.env)
│   ├── auth.py          # sesión (JWT de Supabase) y permisos por rol
│   ├── db.py            # cliente de Supabase (Postgres y Storage)
│   ├── routers/         # una ruta por área: proyectos, miembros, invitaciones,
│   │                    # versiones, propuestas, choques, avisos, asistente
│   ├── schemas/         # modelos Pydantic de entrada y salida
│   ├── servicios/       # reglas de negocio (rama protegida, avisos, actividad)
│   ├── motor/           # Motor IFC: procesar_revision(revision_id)
│   └── asistente/       # herramientas de lectura del asistente
├── supabase/migrations/ # SQL de tablas y políticas RLS
├── tests/
├── requirements.txt     # dependencias (las usa el CI)
├── requirements-dev.txt # + pytest y ruff
├── pyproject.toml       # configuración de ruff y pytest
└── .env.example         # variables necesarias, sin valores
```

## Quién trabaja dónde

| Carpeta | Responsable |
|---|---|
| `app/main.py`, `auth.py`, `db.py`, `routers/`, `servicios/`, `supabase/` | Backend y datos |
| `app/motor/` | Motor IFC |
| `app/asistente/` | Asistente y avisos |
