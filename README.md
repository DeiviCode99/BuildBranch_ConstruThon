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
| API (cuentas, proyectos, invitaciones, subidas, decisiones, consultas, avisos) | `backend/` | ✅ Lista, con 140 tests |
| Base de datos (15 tablas, RLS, funciones atómicas) | `backend/supabase/` | ✅ Lista |
| Asistente (Gemini o Claude, 5 consultas de solo lectura, historial privado) | `backend/app/asistente/` | ✅ Listo |
| Frontend: acceso, proyectos, propuestas, choques, versiones, comentarios, avisos y asistente | `frontend/` | ✅ Primera versión |
| Modelos IFC de prueba | `samples/` | ✅ Listos |
| Motor IFC (lectura, diff y choques) | `backend/app/motor/` | 🔄 En construcción |
| Visor 3D | `frontend/` | 🔄 En construcción |
| Invitaciones desde la interfaz | `frontend/` | 🔄 La API ya existe; falta la pantalla |
| Despliegue (Azure + Vercel) | — | 🔄 En preparación |

> [!NOTE]
> Mientras el Motor IFC no esté listo, cada IFC subido queda en estado `error` con el mensaje "El procesamiento de IFC todavía no está disponible". Para probar aprobaciones antes de eso, mira el [paso 6 de la prueba completa](#probar-todo-de-punta-a-punta).

---

## Tecnologías <sub><code>git config --list</code></sub>

| Capa | Stack | Para qué |
|---|---|---|
| **Frontend** | <img src="https://img.shields.io/badge/React_19-011431?style=for-the-badge&logo=react&logoColor=61DAFB" alt="React 19"> <img src="https://img.shields.io/badge/Vite-011431?style=for-the-badge&logo=vite&logoColor=646CFF" alt="Vite"> <img src="https://img.shields.io/badge/TypeScript-011431?style=for-the-badge&logo=typescript&logoColor=3178C6" alt="TypeScript"> <img src="https://img.shields.io/badge/Vercel-011431?style=for-the-badge&logo=vercel&logoColor=white" alt="Vercel"> | Pantallas, panel del asistente y campana de avisos. Próximo: visor 3D con That Open (web-ifc) |
| **API** | <img src="https://img.shields.io/badge/Python_3.12-011431?style=for-the-badge&logo=python&logoColor=FFD43B" alt="Python 3.12"> <img src="https://img.shields.io/badge/FastAPI-011431?style=for-the-badge&logo=fastapi&logoColor=009688" alt="FastAPI"> <img src="https://img.shields.io/badge/Azure_App_Service-011431?style=for-the-badge" alt="Azure App Service"> | Rutas, permisos por rol y reglas de rama protegida |
| **Motor IFC** | <img src="https://img.shields.io/badge/IfcOpenShell-011431?style=for-the-badge" alt="IfcOpenShell"> <img src="https://img.shields.io/badge/openBIM_IFC-011431?style=for-the-badge" alt="openBIM IFC"> | Elementos, geometría, diff y choques, en segundo plano |
| **Asistente** | <img src="https://img.shields.io/badge/Google_Gemini-011431?style=for-the-badge&logo=googlegemini&logoColor=8E75B2" alt="Google Gemini"> <img src="https://img.shields.io/badge/Claude-011431?style=for-the-badge&logo=claude&logoColor=D97757" alt="Claude"> | Responde sobre el proyecto con consultas de solo lectura |
| **Datos** | <img src="https://img.shields.io/badge/Supabase-011431?style=for-the-badge&logo=supabase&logoColor=3FCF8E" alt="Supabase"> <img src="https://img.shields.io/badge/PostgreSQL_+_RLS-011431?style=for-the-badge&logo=postgresql&logoColor=4169E1" alt="PostgreSQL con RLS"> | Cuentas, tablas con permisos por fila, archivos privados y avisos en tiempo real |
| **Calidad** | <img src="https://img.shields.io/badge/GitHub_Actions-011431?style=for-the-badge&logo=githubactions&logoColor=2088FF" alt="GitHub Actions"> <img src="https://img.shields.io/badge/pytest-011431?style=for-the-badge&logo=pytest&logoColor=0A9EDC" alt="pytest"> <img src="https://img.shields.io/badge/Ruff-011431?style=for-the-badge&logo=ruff&logoColor=D7FF64" alt="Ruff"> | Lint, tests y compilación en cada PR |

---

## Estructura del repositorio <sub><code>git ls-tree</code></sub>

```
BuildBranch_ConstruThon/
├── backend/                  # API en FastAPI (ver backend/README.md)
│   ├── app/
│   │   ├── routers/          # rutas por área
│   │   ├── schemas/          # modelos de entrada y salida
│   │   ├── servicios/        # reglas de negocio, consultas, archivos, procesamiento
│   │   ├── motor/            # Motor IFC
│   │   └── asistente/        # Gemini, Claude, herramientas e historial
│   ├── scripts/              # sembrar_demo (cuentas del jurado)
│   ├── supabase/migrations/
│   └── tests/
├── frontend/                 # React + Vite + TypeScript
│   └── src/
│       ├── App.tsx           # pantallas y flujo principal
│       ├── ProjectViews.tsx  # vistas del proyecto
│       └── lib/              # cliente de la API y de Supabase
├── samples/                  # modelos IFC de prueba
│   ├── 01-version-base.ifc
│   ├── 02-propuesta-sin-conflicto.ifc
│   └── 03-propuesta-con-conflicto.ifc
├── ai/                       # recursos del asistente
├── docs/                     # arquitectura del sistema
└── .github/                  # CI, plantilla de PR, dueños de código e imágenes
```

---

## Ejecutar en local <sub><code>git clone</code></sub>

### Requisitos
- **Python 3.12** (el CI usa esta versión; evita la 3.13 y la 3.14)
- **Node.js 20 o superior** (recomendado 22 LTS), para el frontend y la CLI de Supabase
- Git
- Acceso al proyecto `buildbranch` en Supabase (pídeselo a David)
- Una clave de **Gemini** para el asistente: créala gratis en [Google AI Studio](https://aistudio.google.com/apikey)

Vas a usar **3 terminales**: una para la API, otra para el frontend y otra para los comandos sueltos.

### 1. Clonar
```powershell
git clone https://github.com/DeiviCode99/BuildBranch_ConstruThon.git
cd BuildBranch_ConstruThon
git checkout develop
```

### 2. Backend (terminal 1)
```powershell
cd backend
py -3.12 -m venv .venv          # o: uv venv --python 3.12 .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
```
Si PowerShell bloquea `Activate.ps1`, ejecuta una sola vez:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Llena `backend/.env`:

| Variable | Valor |
|---|---|
| `SUPABASE_URL` | Supabase → Project Settings → API |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase → Project Settings → API Keys → **secret** (dale a *Reveal* antes de copiar) |
| `LLM_PROVIDER` | `gemini` (o `claude`) |
| `GEMINI_API_KEY` | Tu clave de Google AI Studio |
| `GEMINI_MODEL` | Déjalo como viene |
| `LLM_API_KEY`, `LLM_MODEL` | Solo si usas `LLM_PROVIDER=claude` |
| `CORS_ORIGENES`, `FRONTEND_URL` | `http://localhost:5173` |

> [!CAUTION]
> El `.env` nunca se sube al repositorio. La clave secret se salta toda la seguridad de la base: no la compartas por chat ni en capturas.

Levanta la API y deja esta terminal abierta:
```powershell
uvicorn app.main:app --reload
```
Comprueba http://localhost:8000/health → `{"estado": "ok"}`. La documentación interactiva está en http://localhost:8000/docs.

### 3. Frontend (terminal 2)
```powershell
cd frontend
npm install
copy .env.example .env
```
Llena `frontend/.env`:

| Variable | Valor |
|---|---|
| `VITE_API_URL` | `http://localhost:8000` |
| `VITE_SUPABASE_URL` | La misma `SUPABASE_URL` del backend |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | Supabase → API Keys → **publishable** (nunca la secret) |

```powershell
npm run dev
```
Abre http://localhost:5173.

### 4. Base de datos
El proyecto compartido de Supabase **ya tiene todas las migraciones aplicadas**. Solo si creas un proyecto nuevo o alguien agrega una migración, desde `backend/`:
```powershell
npx supabase login
npx supabase link --project-ref <ref-del-proyecto>
npx supabase db push --remote
```
> [!IMPORTANT]
> Corre estos comandos **desde `backend/`**, no desde la raíz.

### 5. Cuentas de demo (terminal 3)
Crea 4 cuentas confirmadas en el proyecto "Edificio demo BuildBranch". Se puede correr varias veces sin duplicar nada. Desde `backend/`, con el entorno activado:
```powershell
$env:DEMO_CLAVE = "<una clave de 8 caracteres o más>"
python -m scripts.sembrar_demo
```

| Cuenta | Rol | Disciplina |
|---|---|---|
| `propietario@buildbranch.demo` | Propietario | Coordinación |
| `coordinador@buildbranch.demo` | Coordinador | Coordinación |
| `arquitectura@buildbranch.demo` | Colaborador | Arquitectura |
| `instalaciones@buildbranch.demo` | Colaborador | Hidrosanitarias |

Todas entran con la clave que pusiste en `DEMO_CLAVE`.

---

## Probar todo de punta a punta

Este recorrido usa las cuentas de demo y los IFC de `samples/`. Para estar con dos personas a la vez, usa una ventana normal y una de **incógnito**: cada una guarda su propia sesión.

1. **Entra como coordinador** (`coordinador@buildbranch.demo`) y abre **Edificio demo BuildBranch**.
2. **Sube la versión inicial**: `samples/01-version-base.ifc`. Pasa a ser la **v1**.
3. **En incógnito, entra como Arquitectura** y crea una propuesta con `samples/02-propuesta-sin-conflicto.ifc`.
4. **Cierra sesión en incógnito, entra como Instalaciones** y crea otra propuesta con `samples/03-propuesta-con-conflicto.ifc`.
5. **Vuelve al coordinador.** Deben aparecer las 2 propuestas, y en la campana, los avisos de "Nueva propuesta".
6. **Simula el Motor IFC** (solo mientras no esté listo). Las revisiones quedaron en `error`, como se espera. En Supabase → SQL Editor:
   ```sql
   update public.revisiones set estado = 'lista', error = null where estado = 'error';
   ```
   > [!WARNING]
   > Esto es solo para pruebas. Con el motor real, las revisiones pasan a `lista` solas y además se calculan los cambios y los choques entre `02` y `03`.
7. **Revisa y decide como coordinador:**
   - Comenta la propuesta de Arquitectura.
   - Prueba a **pedir ajustes sin comentario**: debe exigirte el comentario.
   - **Aprueba** la propuesta de Arquitectura: nace la **v2** en el historial de versiones.
   - La propuesta de Instalaciones queda **desactualizada**, porque partía de la v1.
8. **Vuelve a la ventana de Instalaciones**: en la campana debe aparecer "Tu propuesta #2 quedó desactualizada".
9. **Pregúntale al asistente**, desde cualquier cuenta y dentro del proyecto:
   - "¿Qué propuestas hay abiertas?"
   - "¿Cuál es la versión principal y quién la aprobó?"
   - "¿Hay choques registrados?"

   Las respuestas citan propuestas y versiones reales del proyecto.
10. **Comprueba las reglas:** como Arquitectura no puedes aprobar propuestas, y nadie puede aprobar su propia propuesta.

<details>
<summary><b>Probar la API sin la interfaz</b></summary>
<br>

En http://localhost:8000/docs, pulsa **Authorize** y pega un token **sin** la palabra `Bearer`. Para sacarlo con una cuenta de demo:
```powershell
$r = Invoke-RestMethod -Method Post `
  -Uri "https://<ref>.supabase.co/auth/v1/token?grant_type=password" `
  -Headers @{ apikey = "<clave publishable>" } -ContentType "application/json" `
  -Body (@{ email = "coordinador@buildbranch.demo"; password = $env:DEMO_CLAVE } | ConvertTo-Json)
$r.access_token
```
El token dura 1 hora.

</details>

---

## Tests y calidad <sub><code>git push</code></sub>

**Backend**, desde `backend/` con el entorno activado:
```powershell
ruff check --fix .   # estilo y orden de imports
pytest               # 140 tests, no necesitan Supabase ni Gemini reales
```

**Frontend**, desde `frontend/`:
```powershell
npm run typecheck    # tipos de TypeScript
npm run build        # compilación de producción
```

Son los mismos chequeos que corre el CI. Si fallan aquí, van a fallar en el PR.

---

## Cómo trabajamos con Git <sub><code>git flow</code></sub>

1. Actualiza `develop` y crea tu rama **desde ahí**:
   ```powershell
   git checkout develop
   git pull
   git checkout -b feat/back-mi-cambio
   ```
2. Nombres de rama permitidos (el CI los valida): `feat/`, `fix/`, `hotfix/`, `docs/` o `chore/` + minúsculas con guiones. Ejemplos: `feat/front-visor`, `fix/back-avisos`.
3. Commits con prefijo: `feat(back): ...`, `fix(front): ...`, `chore: ...`.
4. Abre el PR **hacia `develop`** y completa la plantilla. A `main` solo entran PR desde `develop` o `hotfix/*`.
5. Antes de abrir el PR, revisa que **Files changed** muestre solo los cambios de tu rama.
6. Si alguien fusiona otro PR antes que el tuyo, actualiza tu rama con `git pull origin develop` antes de pedir revisión.

---

## Despliegue <sub><code>git push origin main</code></sub>

| Parte | Dónde | Variables |
|---|---|---|
| API | **Azure App Service** (Linux, Python 3.12, plan B1) con el crédito de Azure for Students | Las mismas de `backend/.env`, con `CORS_ORIGENES` y `FRONTEND_URL` apuntando a la URL de Vercel |
| Frontend | **Vercel**, con `frontend/` como carpeta raíz | Las de `frontend/.env`, con `VITE_API_URL` apuntando a la API en Azure |

Comando de inicio en Azure:
```
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

---

## Problemas comunes <sub><code>git fsck</code></sub>

<details>
<summary><b>Ver síntomas y soluciones</b></summary>
<br>

| Síntoma | Causa y solución |
|---|---|
| `Invalid API key` | La clave del `.env` está incompleta o es de otro proyecto. Cópiala otra vez desde *Reveal* |
| `No es posible conectar con el servidor remoto` | `uvicorn` no está corriendo. Levántalo en la terminal 1 |
| El frontend no carga datos y la consola dice **CORS** | `CORS_ORIGENES` del backend debe incluir exactamente `http://localhost:5173` |
| El frontend no llega a la API | Revisa `VITE_API_URL` en `frontend/.env` y reinicia `npm run dev` |
| Al registrarse pide confirmar el correo | Usa las cuentas de demo o desactiva *Confirm email* en Supabase → Authentication → Sign In / Providers → Email |
| El asistente responde "aún no está configurado" | Falta `GEMINI_API_KEY` en `backend/.env`. Reinicia la API |
| El asistente responde que **alcanzó su cuota** | Límite del plan gratis de Gemini. Espera un momento o usa otra clave |
| La revisión queda en `error` | Es lo esperado mientras el Motor IFC no esté listo. Ver el paso 6 de la prueba |
| `401` en todas las rutas | El token venció (dura 1 hora). Inicia sesión de nuevo |
| `db push` dice "Remote migration versions not found" | Lo corriste desde la raíz. Hazlo desde `backend/`. **No** uses `migration repair` |
| La CLI ignora una migración | El nombre debe ser `AAAAMMDDHHMMSS_nombre.sql`. Créala con `npx supabase migration new` |
| `ruff` falla por orden de imports | `ruff check --fix .` |

</details>

---

## Equipo <sub><code>git shortlog -sn</code></sub>

<table>
  <tr>
    <td align="center" width="33%">
      <a href="https://github.com/DeiviCode99"><img src="https://github.com/DeiviCode99.png?size=160" width="80" alt="David Zapata"><br><b>David Zapata</b></a><br>
      Backend y datos · Motor IFC<br>
      <sub><code>backend/</code> · <code>backend/supabase/</code> · <code>backend/app/motor/</code></sub>
    </td>
    <td align="center" width="33%">
      <a href="https://github.com/JeiGeek"><img src="https://github.com/JeiGeek.png?size=160" width="80" alt="Jeison Guarguati"><br><b>Jeison Guarguati</b></a><br>
      Asistente y avisos<br>
      <sub><code>backend/app/asistente/</code> · <code>ai/</code></sub>
    </td>
    <td align="center" width="33%">
      <a href="https://github.com/StevenKing"><img src="https://github.com/StevenKing.png?size=160" width="80" alt="Steven Rey"><br><b>Steven Rey</b></a><br>
      Frontend y visor<br>
      <sub><code>frontend/</code></sub>
    </td>
  </tr>
</table>

<div align="center">
  <br>
  <a href="#buildbranch">↑ Volver arriba</a>
</div>

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:011431,55:1E6BFF,100:19C3F0&height=110&section=footer" width="100%" alt="">