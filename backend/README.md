# Backend de BuildBranch

API en FastAPI (Python 3.12) sobre Supabase: cuentas, proyectos, miembros, invitaciones,
propuestas, revisiones, decisiones, choques, comentarios y avisos.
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

Abrir http://localhost:8000/docs para probar las rutas (botón **Authorize** con el token
de Supabase, sin la palabra `Bearer`).

## Antes de abrir un PR

```powershell
ruff check --fix .
pytest
```

Son los mismos chequeos que corre el CI. Los tests no usan Supabase real: la base se
reemplaza por `BaseFalsa` (`tests/conftest.py`).

## Base de datos

Las migraciones están en `supabase/migrations/` y se aplican con la CLI de Supabase:

```powershell
npx supabase link --project-ref <ref-del-proyecto>
npx supabase db push --remote
```

Para crear una migración nueva: `npx supabase migration new <nombre>` (la CLI le pone la fecha).

Las reglas que dependen del estado (crear proyecto, invitar, aceptar, subir, decidir) viven
en funciones SQL que corren en una sola transacción. Solo la API (`service_role`) puede
ejecutarlas. Cuando una regla no se cumple, la función hace
`raise exception using errcode = 'P0001', message = '<tipo>', detail = '<texto>'`
y `app/servicios/bd.py` lo traduce a HTTP: `no_encontrado` → 404, `prohibido` → 403,
`conflicto` → 409.

## Rutas

Todas exigen sesión (token de Supabase Auth). Errores: 401 sin sesión, 403 sin permiso,
404 si no existe o no eres miembro (no se revela que existe), 409 si choca con el estado,
422 si los datos no son válidos, 413 si el IFC supera `MAX_IFC_MB`.

| Ruta | Quién |
|---|---|
| `GET /yo` | Cualquier usuario |
| `POST /proyectos` · `GET /proyectos` | Cualquier usuario |
| `GET /proyectos/{proyecto_id}` | Miembros |
| `PATCH /proyectos/{proyecto_id}` | Propietario |
| `GET /proyectos/{proyecto_id}/miembros` | Miembros |
| `PATCH` · `DELETE /proyectos/{proyecto_id}/miembros/{usuario_id}` | Propietario |
| `POST` · `GET /proyectos/{proyecto_id}/invitaciones` | Propietario; coordinador solo invita colaboradores y lectores |
| `POST /invitaciones/{codigo}/aceptar` | La persona invitada (mismo correo) |
| `POST /proyectos/{proyecto_id}/versiones` (v1) | Propietario, coordinador |
| `GET /proyectos/{proyecto_id}/versiones` | Miembros |
| `POST /proyectos/{proyecto_id}/propuestas` | Propietario, coordinador, colaborador |
| `GET /proyectos/{proyecto_id}/propuestas` | Miembros |
| `GET /propuestas/{propuesta_id}` | Miembros |
| `POST /propuestas/{propuesta_id}/revisiones` | El autor |
| `POST /propuestas/{propuesta_id}/decision` | Propietario, o coordinador que no sea el autor |
| `DELETE /proyectos/{proyecto_id}/invitaciones/{invitacion_id}` | Propietario; coordinador solo colaboradores y lectores |
| `GET /propuestas/{propuesta_id}/fusion` · `POST .../fusion/vista-previa` | Miembros |
| `PUT /propuestas/{propuesta_id}/fusion/resoluciones` | Propietario, o coordinador que no sea el autor |
| `GET /proyectos/{proyecto_id}/choques` | Miembros |
| `GET /revisiones/{revision_id}/modelo` | Miembros |
| `POST` · `GET /proyectos/{proyecto_id}/comentarios` | Comentar: todos menos el lector |
| `GET /avisos` · `POST /avisos/leer` | Cada usuario, solo los suyos |

Las subidas (`versiones`, `propuestas`, `revisiones`) son `multipart/form-data` con el campo
`archivo` (.ifc) y, según la ruta, `titulo` y `mensaje`. La API responde apenas guarda el
archivo; el Motor IFC procesa en segundo plano y la revisión pasa a `lista` o a `error`.

## Demo para el jurado

Crea 4 cuentas confirmadas (propietario, coordinador, colaborador de Arquitectura y de
Instalaciones) en el proyecto "Edificio demo BuildBranch". Se puede correr varias veces.

```powershell
$env:DEMO_CLAVE = "<clave para el jurado>"   # no se guarda en el repo
python -m scripts.sembrar_demo
```

Las cuentas son `propietario@`, `coordinador@`, `arquitectura@` e `instalaciones@`
`buildbranch.demo` (cambia el dominio con `DEMO_DOMINIO`).

## Despliegue (Render)

1. En Render: **New → Blueprint** y elegir este repositorio (usa `render.yaml` de la raíz).
2. Llenar las variables que pide: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`,
   `LLM_API_KEY`, `CORS_ORIGENES` y `FRONTEND_URL` (la URL del frontend en Vercel).
3. Comprobar `https://<servicio>.onrender.com/health` → `{"estado": "ok"}`.

En el plan gratis el servicio se duerme tras unos minutos sin uso y la primera petición tarda.
Antes de presentar, abre `/health` para despertarlo.

## Estructura

```
backend/
├── app/
│   ├── main.py          # crea la app, CORS, /health y registra las rutas
│   ├── config.py        # variables de entorno (.env)
│   ├── auth.py          # sesión (JWT de Supabase) y permisos por rol
│   ├── db.py            # cliente de Supabase (Postgres y Storage)
│   ├── routers/         # una ruta por área
│   ├── schemas/         # modelos Pydantic de entrada y salida
│   ├── servicios/       # bd (funciones SQL), archivos, procesamiento, actividad, demo
│   ├── motor/           # Motor IFC: procesar_revision(revision_id)
│   └── asistente/       # herramientas de lectura del asistente
├── scripts/             # sembrar_demo
├── supabase/migrations/ # SQL de tablas, RLS y funciones
├── tests/
├── requirements.txt     # dependencias (las usa el CI)
├── requirements-dev.txt # + pytest y ruff
└── .env.example         # variables necesarias, sin valores
```

## Quién trabaja dónde

| Carpeta | Responsable |
|---|---|
| `app/main.py`, `auth.py`, `db.py`, `routers/`, `servicios/`, `supabase/` | Backend y datos |
| `app/motor/` | Motor IFC |
| `app/asistente/`, `routers/asistente.py` | Asistente y avisos |
