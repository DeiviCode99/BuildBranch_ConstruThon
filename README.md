<div align="center">

<a href="https://github.com/DeiviCode99/BuildBranch_ConstruThon">
  <img src=".github/images/Banner%20tecnol%C3%B3gico%20BuildBranch_%20colaboraci%C3%B3n%20BIM%20y%20control%20de%20versiones.png" alt="BuildBranch: colaboración y control de versiones para modelos BIM" width="100%">
</a>

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=19&duration=2600&pause=1400&color=19C3F0&center=true&vCenter=true&width=620&height=42&lines=%24+git+checkout+-b+propuesta%2Finstalaciones;%24+git+commit+%E2%86%92+revisi%C3%B3n+2+lista;%E2%9A%A0+choque%3A+dos+propuestas+tocan+la+viga+V-12;%24+git+merge+%E2%86%92+versi%C3%B3n+principal+v2" alt="Comandos de Git escribiéndose: crear una propuesta, subir una revisión, detectar un choque y aprobar">

<p>
  <img src="https://img.shields.io/github/actions/workflow/status/DeiviCode99/BuildBranch_ConstruThon/ci.yml?branch=develop&style=flat-square&labelColor=011431&label=CI" alt="Estado del CI">
  <img src="https://img.shields.io/github/last-commit/DeiviCode99/BuildBranch_ConstruThon/develop?style=flat-square&labelColor=011431&color=19C3F0&label=%C3%BAltimo%20commit" alt="Último commit en develop">
  <img src="https://img.shields.io/github/issues-pr-closed/DeiviCode99/BuildBranch_ConstruThon?style=flat-square&labelColor=011431&color=1E6BFF&label=PR%20cerrados" alt="Pull requests cerrados">
  <img src="https://img.shields.io/badge/ConstruThon-2026-FF8A00?style=flat-square&labelColor=011431" alt="ConstruThon 2026">
  <img src="https://img.shields.io/badge/openBIM-IFC-3DD13D?style=flat-square&labelColor=011431" alt="openBIM IFC">
</p>

</div>

# BuildBranch

**Git para modelos BIM.** Proyecto del equipo para la ConstruThon (hackathon AEC).

BuildBranch funciona como GitHub, pero para modelos IFC. Un propietario crea el proyecto e invita a las empresas con un rol. Cada empresa sube sus cambios como una **propuesta** que parte de la versión principal. La plataforma detecta qué cambió, avisa cuando dos propuestas **chocan** y el coordinador decide antes de aprobar.

| En Git | Comando | En BuildBranch |
|---|---|---|
| Repositorio | `git init` | Proyecto |
| Rama | `git checkout -b` | Propuesta |
| Commit | `git commit` | Revisión (cada IFC subido) |
| `main` | `git switch main` | Versión principal (v1, v2…) |
| Merge | `git merge` | Aprobar una propuesta |
| Conflicto | `CONFLICT` | Choque entre propuestas |
| Rebase | `git rebase` | Actualizar la base de una propuesta desactualizada |
| Historial | `git log` / `git blame` | Versiones y registro de actividad |

### Así se ve un día en BuildBranch

```mermaid
%%{init: {'theme': 'base', 'gitGraph': {'mainBranchName': 'principal'}, 'themeVariables': {'git0': '#1E6BFF', 'git1': '#FF8A00', 'git2': '#3DD13D', 'gitBranchLabel0': '#ffffff', 'gitBranchLabel1': '#ffffff', 'gitBranchLabel2': '#011431', 'commitLabelColor': '#011431', 'commitLabelBackground': '#E6F7FD', 'tagLabelColor': '#ffffff', 'tagLabelBackground': '#011431', 'tagLabelBorder': '#19C3F0'}}}%%
gitGraph
  commit id: "Modelo base" tag: "v1"
  branch propuesta-estructuras
  checkout principal
  branch propuesta-instalaciones
  checkout propuesta-estructuras
  commit id: "Refuerzo de viga V-12"
  checkout propuesta-instalaciones
  commit id: "Bajante cruza V-12" type: HIGHLIGHT
  checkout principal
  merge propuesta-estructuras id: "Aprobada #1" tag: "v2"
  checkout propuesta-instalaciones
  merge principal id: "Actualizar base"
  commit id: "Bajante reubicada"
  checkout principal
  merge propuesta-instalaciones id: "Aprobada #2" tag: "v3"
```

Estructuras e Instalaciones parten de la v1 y modifican la misma viga: BuildBranch marca el **choque** antes de aprobar nada. El coordinador aprueba Estructuras, que se convierte en la v2, y la propuesta de Instalaciones queda desactualizada. Su autor actualiza la base, sube una revisión que esquiva la viga y, al aprobarla, nace la v3.

La arquitectura completa está en [`docs/arquitectura.pdf`](docs/arquitectura.pdf).

---

## Estado actual <sub><code>git status</code></sub>

| Parte | Carpeta | Estado |
|---|---|---|
| API (cuentas, proyectos, invitaciones, subidas, decisiones, consultas, avisos) | `backend/` | ✅ Lista, con 124 tests |
| Base de datos (15 tablas, RLS, funciones atómicas) | `backend/supabase/` | ✅ Lista |
| Motor IFC (lectura, diff y choques) | `backend/app/motor/` | 🔄 En construcción |
| Asistente | `backend/app/asistente/`, `ai/` | 🔄 En construcción |
| Frontend y visor | `frontend/` | 🔄 En construcción |

Mientras el Motor IFC no esté listo, las revisiones subidas quedan en estado `error` con el mensaje "El procesamiento de IFC todavía no está disponible".

---

## Tecnologías <sub><code>git config --list</code></sub>

| Capa | Stack | Para qué |
|---|---|---|
| **Frontend** | <img src="https://img.shields.io/badge/React-011431?style=for-the-badge&logo=react&logoColor=61DAFB" alt="React"> <img src="https://img.shields.io/badge/That_Open_(web--ifc)-011431?style=for-the-badge&logo=threedotjs&logoColor=white" alt="That Open y web-ifc"> <img src="https://img.shields.io/badge/Vercel-011431?style=for-the-badge&logo=vercel&logoColor=white" alt="Vercel"> | Pantallas, visor 3D, panel del asistente y campana de avisos |
| **API** | <img src="https://img.shields.io/badge/Python_3.12-011431?style=for-the-badge&logo=python&logoColor=FFD43B" alt="Python 3.12"> <img src="https://img.shields.io/badge/FastAPI-011431?style=for-the-badge&logo=fastapi&logoColor=009688" alt="FastAPI"> <img src="https://img.shields.io/badge/Render-011431?style=for-the-badge&logo=render&logoColor=white" alt="Render"> | Rutas, permisos por rol y reglas de rama protegida |
| **Motor IFC** | <img src="https://img.shields.io/badge/IfcOpenShell-011431?style=for-the-badge" alt="IfcOpenShell"> <img src="https://img.shields.io/badge/openBIM_IFC-011431?style=for-the-badge" alt="openBIM IFC"> | Elementos, geometría, diff y choques, en segundo plano |
| **Asistente** | <img src="https://img.shields.io/badge/LLM_con_tool_calling-011431?style=for-the-badge" alt="LLM con tool calling"> | Explicaciones y respuestas con herramientas de solo lectura |
| **Datos** | <img src="https://img.shields.io/badge/Supabase-011431?style=for-the-badge&logo=supabase&logoColor=3FCF8E" alt="Supabase"> <img src="https://img.shields.io/badge/PostgreSQL_+_RLS-011431?style=for-the-badge&logo=postgresql&logoColor=4169E1" alt="PostgreSQL con RLS"> | Cuentas, tablas con permisos por fila, archivos privados y avisos en tiempo real |
| **Calidad** | <img src="https://img.shields.io/badge/GitHub_Actions-011431?style=for-the-badge&logo=githubactions&logoColor=2088FF" alt="GitHub Actions"> <img src="https://img.shields.io/badge/pytest-011431?style=for-the-badge&logo=pytest&logoColor=0A9EDC" alt="pytest"> <img src="https://img.shields.io/badge/Ruff-011431?style=for-the-badge&logo=ruff&logoColor=D7FF64" alt="Ruff"> | Lint y tests en cada PR |

---

## Estructura del repositorio <sub><code>git ls-tree</code></sub>

```
BuildBranch_ConstruThon/
├── backend/              # API en FastAPI (ver backend/README.md)
│   ├── app/
│   │   ├── routers/      # rutas por área
│   │   ├── schemas/      # modelos de entrada y salida
│   │   ├── servicios/    # reglas de negocio, archivos, procesamiento
│   │   ├── motor/        # Motor IFC
│   │   └── asistente/    # herramientas del asistente
│   ├── scripts/          # sembrar_demo (cuentas del jurado)
│   ├── supabase/migrations/
│   └── tests/
├── frontend/             # aplicación web y visor
├── ai/                   # recursos del asistente
├── samples/              # modelos IFC de ejemplo
├── docs/                 # arquitectura del sistema
├── .github/              # CI, plantilla de PR, dueños de código e imágenes
└── render.yaml           # despliegue del backend en Render
```

---

## Ejecutar en local <sub><code>git clone</code></sub>

### Requisitos
- Python **3.12** (el CI usa esta versión; evita la 3.13 y la 3.14)
- Node.js 18 o superior, para usar la CLI de Supabase con `npx`
- Git
- Acceso al proyecto `buildbranch` en Supabase (pídeselo a David)

### 1. Clonar y entrar al backend
```powershell
git clone https://github.com/DeiviCode99/BuildBranch_ConstruThon.git
cd BuildBranch_ConstruThon
git checkout develop
cd backend
```

### 2. Crear el entorno virtual e instalar dependencias
```powershell
py -3.12 -m venv .venv          # o: uv venv --python 3.12 .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```
Si PowerShell bloquea `Activate.ps1`, ejecuta una sola vez:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 3. Configurar las variables de entorno
```powershell
copy .env.example .env
```
Llena en `backend/.env`:

| Variable | Dónde se obtiene |
|---|---|
| `SUPABASE_URL` | Supabase → Project Settings → API |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase → Project Settings → API Keys → **secret** (dale a *Reveal* antes de copiar) |
| `LLM_API_KEY` | La del asistente (opcional por ahora) |
| `FRONTEND_URL`, `CORS_ORIGENES` | `http://localhost:5173` en local |

> [!CAUTION]
> El `.env` nunca se sube al repositorio. La clave secret se salta toda la seguridad de la base: no la compartas por chat ni en capturas.

### 4. Base de datos
El proyecto compartido de Supabase **ya tiene todas las migraciones aplicadas**. Solo si creas un proyecto de Supabase nuevo, o si alguien agrega una migración:
```powershell
npx supabase login
npx supabase link --project-ref <ref-del-proyecto>
npx supabase db push --remote
```
> [!IMPORTANT]
> Corre estos comandos **desde `backend/`**, no desde la raíz.

### 5. Levantar la API
```powershell
uvicorn app.main:app --reload
```
- Documentación interactiva: http://localhost:8000/docs
- Prueba rápida: http://localhost:8000/health → `{"estado": "ok"}`

Deja esta terminal abierta y usa otra para lo demás.

### 6. Iniciar sesión para probar las rutas
Casi todas las rutas exigen un token de Supabase Auth. Pide uno con una cuenta existente, usando la clave **publishable**:
```powershell
$r = Invoke-RestMethod -Method Post `
  -Uri "https://<ref>.supabase.co/auth/v1/token?grant_type=password" `
  -Headers @{ apikey = "<clave publishable>" } -ContentType "application/json" `
  -Body '{"email":"<correo>","password":"<contraseña>"}'
$r.access_token
```
En `/docs`, pulsa **Authorize** y pega el token **sin** la palabra `Bearer`. El token dura 1 hora.

### 7. (Opcional) Cuentas de demo
Crea 4 cuentas confirmadas (propietario, coordinador, colaborador de Arquitectura y colaborador de Instalaciones) en el proyecto "Edificio demo BuildBranch". Se puede correr varias veces sin duplicar nada:
```powershell
$env:DEMO_CLAVE =