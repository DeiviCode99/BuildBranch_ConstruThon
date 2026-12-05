import { useEffect, useState, type FormEvent } from 'react'
import {
  ArrowLeft, ArrowRight, Building2, Check, CircleHelp, Eye, EyeOff, GitBranch,
  GitCommitHorizontal, House, LockKeyhole, LogOut, Mail, Plus, Settings, Upload, UsersRound, X,
} from 'lucide-react'
import type { Session } from '@supabase/supabase-js'
import {
  ApiError, buildBranchApi, type Clash, type Project, type Proposal, type ProjectMember, type ProjectVersion,
} from './lib/api'
import {
  Assistant, Atmosphere, Brand, Notices, ProjectSettings, ProjectsHome,
} from './DesignShell'
import { AceptarInvitacion, Equipo, invitacionPendiente, recordarInvitacion } from './Equipo'
import { IfcIllustration } from './IfcIllustration'
import { ModelViewer } from './ModelViewer'
import { DownloadMainVersion } from './ProjectViews'
import { Versiones } from './Versiones'
import { Bienvenida, Historia } from './Historia'
import { Mapa, PanelPropuestas, sinDecidir, Tarjetas, useLineas } from './Mapa'
import { ProposalView } from './Propuesta'
import { getSupabaseClient, hasSupabaseConfig } from './lib/supabase'

const views = [
  { key: 'workspace', label: 'Inicio', icon: House },
  { key: 'proposals', label: 'Propuestas', icon: GitBranch },
  { key: 'history', label: 'Versiones', icon: GitCommitHorizontal },
  { key: 'members', label: 'Equipo', icon: UsersRound },
  { key: 'settings', label: 'Configuración', icon: Settings },
] as const

type ViewKey = typeof views[number]['key']
type AuthMode = 'login' | 'register'
type UploadMode = 'initial' | 'proposal'
type ProjectList = { accountId: string; items: Project[]; selectedId: string; error: string }
type ProjectData = {
  accountId: string
  projectId: string
  summary: Project | null
  proposals: Proposal[] | null
  clashes: Clash[] | null
  versions: ProjectVersion[] | null
  error: string
}

recordarInvitacion()

function App() {
  const supabase = getSupabaseClient()
  const [session, setSession] = useState<Session | null>(null)
  const [health, setHealth] = useState<'checking' | 'online' | 'offline'>('checking')
  const [projectList, setProjectList] = useState<ProjectList | null>(null)
  const [projectData, setProjectData] = useState<ProjectData | null>(null)
  const [reload, setReload] = useState(0)
  const [showProjectForm, setShowProjectForm] = useState(false)
  const [projectBusy, setProjectBusy] = useState(false)
  const [projectError, setProjectError] = useState('')
  const [activeView, setActiveView] = useState<ViewKey>('workspace')
  const [authMode, setAuthMode] = useState<AuthMode>('login')
  const [authReady, setAuthReady] = useState(!supabase)
  const [sessionCheck, setSessionCheck] = useState<{ token: string; error: string } | null>(null)
  const [checkAttempt, setCheckAttempt] = useState(0)
  const [uploadMode, setUploadMode] = useState<UploadMode | null>(null)
  const [uploadBusy, setUploadBusy] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadMessage, setUploadMessage] = useState('')
  const [selectedIfc, setSelectedIfc] = useState<File | null>(null)
  const [successMessage, setSuccessMessage] = useState('')
  const [authBusy, setAuthBusy] = useState(false)
  const [authError, setAuthError] = useState('')
  const [authNotice, setAuthNotice] = useState('')
  const [authEmail, setAuthEmail] = useState('')
  const [authPassword, setAuthPassword] = useState('')
  const [authName, setAuthName] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [selectedProposalId, setSelectedProposalId] = useState<string | null>(null)

  const [showStory, setShowStory] = useState(false)
  const [team, setTeam] = useState<{ projectId: string; members: ProjectMember[] }>({ projectId: '', members: [] })

  const sessionToken = session?.access_token
  const checkedSession = sessionCheck?.token === sessionToken ? sessionCheck : null
  const token = checkedSession && !checkedSession.error ? sessionToken : undefined
  const accountId = session?.user.id
  const currentList = accountId && projectList?.accountId === accountId ? projectList : null
  const projects = currentList?.items ?? []
  const selectedProject = projects.find((item) => item.id === currentList?.selectedId)
  const projectId = selectedProject?.id
  const currentData = projectData?.accountId === accountId && projectData?.projectId === projectId
    ? projectData : null
  const activeProject = currentData?.summary ?? selectedProject
  const hasBaseVersion = Boolean(activeProject?.version_principal_id)
  const canUploadBase = ['propietario', 'coordinador'].includes(activeProject?.mi_rol ?? '')
  const canUploadProposal = canUploadBase || activeProject?.mi_rol === 'colaborador'
  const proposals = currentData?.proposals ?? []
  const clashes = currentData?.clashes ?? []
  const versions = currentData?.versions ?? []
  const loadingProject = Boolean(session && (!currentList || (projectId && !currentData)))
  const dataError = currentList?.error || currentData?.error

  useEffect(() => {
    let alive = true
    buildBranchApi.health().then((result) => {
      if (alive) setHealth(result.estado === 'ok' ? 'online' : 'offline')
    }).catch(() => { if (alive) setHealth('offline') })
    return () => { alive = false }
  }, [])

  useEffect(() => {
    if (!supabase) return
    const { data: listener } = supabase.auth.onAuthStateChange((event, currentSession) => {
      setAuthReady(true)
      setSession(currentSession)
      if (!currentSession) {
        setSessionCheck(null)
        setProjectList(null)
        setProjectData(null)
        setShowProjectForm(false)
        setUploadMode(null)
        setSuccessMessage('')
        if (event === 'SIGNED_OUT') {
          setAuthMode('login')
          setAuthNotice('')
          setAuthPassword('')
        }
      }
    })
    return () => listener.subscription.unsubscribe()
  }, [supabase])

  useEffect(() => {
    if (!sessionToken) return
    let alive = true
    buildBranchApi.me(sessionToken).then(() => {
      if (alive) setSessionCheck({ token: sessionToken, error: '' })
    }).catch((error: unknown) => {
      if (!alive) return
      if (error instanceof ApiError && error.status === 401) {
        setSession(null)
        setAuthMode('login')
        setAuthError('La sesión venció. Inicia sesión de nuevo.')
        void supabase?.auth.signOut({ scope: 'local' })
        return
      }
      setSessionCheck({
        token: sessionToken,
        error: 'No pudimos verificar tu sesión. Comprueba la conexión e inténtalo de nuevo.',
      })
    })
    return () => { alive = false }
  }, [sessionToken, supabase, checkAttempt])

  useEffect(() => {
    if (!token || !accountId) return
    let alive = true
    buildBranchApi.projects(token).then((items) => {
      if (!alive) return
      setProjectList((current) => ({
        accountId, items, error: '',
        selectedId: items.find((item) => current?.accountId === accountId
          && current.selectedId === item.id)?.id ?? '',
      }))
    }).catch((error: unknown) => {
      if (!alive) return
      setProjectList({
        accountId, items: [], selectedId: '',
        error: error instanceof Error ? error.message : 'No se pudieron cargar tus proyectos.',
      })
    })
    return () => { alive = false }
  }, [accountId, token, reload])

  useEffect(() => {
    if (!token || !accountId || !projectId) return
    let alive = true
    Promise.allSettled([
      buildBranchApi.project(projectId, token),
      buildBranchApi.proposals(projectId, token),
      buildBranchApi.clashes(projectId, token),
      buildBranchApi.versions(projectId, token),
    ]).then(([summary, nextProposals, nextClashes, nextVersions]) => {
      if (!alive) return
      const failed = [summary, nextProposals, nextClashes, nextVersions]
        .some((item) => item.status === 'rejected')
      setProjectData({
        accountId, projectId,
        summary: summary.status === 'fulfilled' ? summary.value : null,
        proposals: nextProposals.status === 'fulfilled' ? nextProposals.value : null,
        clashes: nextClashes.status === 'fulfilled' ? nextClashes.value : null,
        versions: nextVersions.status === 'fulfilled' ? nextVersions.value : null,
        error: failed ? 'No se pudieron cargar todos los datos del proyecto.' : '',
      })
    })
    return () => { alive = false }
  }, [accountId, token, projectId, reload])

  useEffect(() => {
    if (!token || !projectId) return
    let alive = true
    buildBranchApi.members(projectId, token).then((members) => {
      if (alive) setTeam({ projectId, members })
    }).catch(() => {})
    return () => { alive = false }
  }, [token, projectId, reload])

  const authors = new Map((team.projectId === projectId ? team.members : []).map((m) => [m.usuario_id, m.nombre]))
  const lines = useLineas(proposals, versions, authors, token ?? '', reload)

  function navigate(view: ViewKey, proposalId: string | null = null) {
    setActiveView(view)
    setSelectedProposalId(proposalId)
  }

  function openProposal(id: string) {
    navigate('proposals', id)
  }

  function openAuth(mode: AuthMode) {
    setAuthMode(mode)
    setAuthError('')
    setAuthNotice('')
    setAuthPassword('')
    setShowPassword(false)
  }

  async function handleAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (authBusy) return
    setAuthError('')
    setAuthNotice('')
    if (!supabase) {
      setAuthError('Configura VITE_SUPABASE_URL y VITE_SUPABASE_PUBLISHABLE_KEY en frontend/.env.local.')
      return
    }
    if (authMode === 'register' && !authName.trim()) {
      setAuthError('Escribe tu nombre para crear la cuenta.')
      return
    }
    const credentials = { email: authEmail.trim(), password: authPassword }
    setAuthBusy(true)
    try {
      const { data, error } = authMode === 'register'
        ? await supabase.auth.signUp({
          ...credentials,
          options: {
            emailRedirectTo: new URL('/', window.location.origin).href,
            data: { nombre: authName.trim() },
          },
        })
        : await supabase.auth.signInWithPassword(credentials)
      if (error) {
        const messages: Record<string, string> = {
          invalid_credentials: 'Revisa tu correo y contraseña.',
          email_not_confirmed: 'Confirma tu correo antes de iniciar sesión.',
          user_already_exists: 'Ya existe una cuenta con ese correo. Inicia sesión.',
          signup_disabled: 'El registro está deshabilitado en Supabase.',
        }
        setAuthError(messages[error.code ?? ''] ?? error.message)
        return
      }
      setAuthPassword('')
      setShowPassword(false)
      if (authMode === 'register' && !data.session) {
        setAuthMode('login')
        setAuthNotice('Revisa tu correo para confirmar la cuenta y luego inicia sesión.')
      } else {
        setAuthMode('login')
      }
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'No se pudo conectar con Supabase.')
    } finally {
      setAuthBusy(false)
    }
  }

  async function handleGoogle() {
    if (authBusy) return
    setAuthError('')
    setAuthNotice('')
    if (!supabase) {
      setAuthError('Configura VITE_SUPABASE_URL y VITE_SUPABASE_PUBLISHABLE_KEY en frontend/.env.local.')
      return
    }
    setAuthBusy(true)
    try {
      // El navegador sale a Google y vuelve aquí; onAuthStateChange toma la sesión.
      const { error } = await supabase.auth.signInWithOAuth({
        provider: 'google',
        options: { redirectTo: new URL('/', window.location.origin).href },
      })
      if (error) {
        setAuthError(error.code === 'provider_disabled'
          ? 'El acceso con Google no está activado en Supabase.' : error.message)
        setAuthBusy(false)
      }
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'No se pudo conectar con Google.')
      setAuthBusy(false)
    }
  }

  async function handleSignOut() {
    if (!supabase) return
    const { error } = await supabase.auth.signOut({ scope: 'local' })
    setAuthError(error ? 'No se pudo cerrar la sesión. Intenta de nuevo.' : '')
  }

  async function handleCreateProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token || !accountId || projectBusy) return
    const fields = new FormData(event.currentTarget)
    const nombre = String(fields.get('nombre') ?? '').trim()
    const descripcion = String(fields.get('descripcion') ?? '').trim()
    if (!nombre) {
      setProjectError('Escribe el nombre del proyecto.')
      return
    }
    setProjectBusy(true)
    setProjectError('')
    try {
      const project = await buildBranchApi.createProject(token, nombre, descripcion)
      setProjectList((current) => current?.accountId === accountId ? {
        ...current, items: [{ ...project, mi_rol: 'propietario' }, ...current.items], selectedId: project.id, error: '',
      } : current)
      navigate('workspace')
      setShowProjectForm(false)
    } catch (error) {
      setProjectError(error instanceof Error ? error.message : 'No se pudo crear el proyecto.')
    } finally {
      setProjectBusy(false)
    }
  }

  function selectProject(id: string) {
    setProjectList((current) => current ? { ...current, selectedId: id } : current)
    setSuccessMessage('')
    navigate('workspace')
    window.scrollTo(0, 0)
  }

  function showCreateProject() {
    setProjectError('')
    setShowProjectForm(true)
  }

  function openUpload(mode: UploadMode) {
    setUploadError('')
    setUploadTitle('')
    setUploadMessage('')
    setSelectedIfc(null)
    setUploadMode(mode)
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (uploadBusy || !uploadMode) return
    setUploadError('')
    if (!token || !activeProject) {
      setUploadError('Inicia sesión y selecciona un proyecto para subir un IFC.')
      return
    }
    if (!selectedIfc) {
      setUploadError('Selecciona un archivo IFC.')
      return
    }
    setUploadBusy(true)
    try {
      if (uploadMode === 'initial') {
        await buildBranchApi.uploadInitialVersion(activeProject.id, token, selectedIfc, uploadMessage)
        setSuccessMessage('Listo: ya existe el modelo oficial (versión 1). El equipo puede entregar propuestas.')
        navigate('workspace')
      } else {
        const result = await buildBranchApi.createProposal(activeProject.id, token, uploadTitle, selectedIfc, uploadMessage)
        setSuccessMessage(`Propuesta «${result.propuesta.titulo}» entregada. Estamos leyendo el archivo.`)
        navigate('workspace')
      }
      setProjectData(null)
      setReload((value) => value + 1)
      setUploadMode(null)
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : 'No se pudo subir el archivo.')
    } finally {
      setUploadBusy(false)
    }
  }

  if (!token || !session) {
    const registering = authMode === 'register'
    return <div className="access-page">
      <Atmosphere animated />
      <header className="access-header"><Brand /></header>
      <main className="access-main">
        <section className="glass access-panel" aria-labelledby="auth-title">
          {!authReady || session ? <>
            <h1 id="auth-title">Verificando sesión</h1>
            {checkedSession?.error ? <>
              <p className="form-error" role="alert">{checkedSession.error}</p>
              <button className="button button-primary" onClick={() => {
                setSessionCheck(null)
                setCheckAttempt((value) => value + 1)
              }}>Reintentar</button>
              <button className="button button-outline" onClick={handleSignOut}>Cerrar sesión</button>
            </> : <p role="status">Estamos comprobando tu acceso.</p>}
            {authError && <p className="form-error" role="alert">{authError}</p>}
          </> : <>
            <header>
              <h1 id="auth-title">{registering ? 'Crea tu cuenta' : 'Bienvenido a BuildBranch'}</h1>
              <p>Coordina cambios y versiones de tus proyectos BIM.</p>
            </header>
            <div className="access-tabs" aria-label="Modo de acceso">
              <button type="button" aria-pressed={!registering} disabled={authBusy} onClick={() => openAuth('login')}>Iniciar sesión</button>
              <button type="button" aria-pressed={registering} disabled={authBusy} onClick={() => openAuth('register')}>Registrarse</button>
            </div>
            {invitacionPendiente() && <p className="form-notice" role="status">
              Tienes una invitación. Inicia sesión o regístrate con el correo invitado para aceptarla.
            </p>}
            {authNotice && <p className="form-notice" role="status">{authNotice}</p>}
            <button type="button" className="button button-outline access-google" disabled={authBusy}
              onClick={() => void handleGoogle()}>Continuar con Google</button>
            <p className="access-divider"><span>o con tu correo</span></p>
            <form className="access-form" onSubmit={handleAuth} aria-labelledby="auth-title">
              {registering && <label htmlFor="auth-name">Nombre completo
                <input id="auth-name" autoComplete="name" value={authName} maxLength={120}
                  onChange={(event) => setAuthName(event.target.value)} required />
              </label>}
              <label htmlFor="auth-email">Correo electrónico
                <span className="field-icon"><Mail size={18} aria-hidden="true" />
                  <input id="auth-email" type="email" autoComplete="email" placeholder="nombre@empresa.com" value={authEmail}
                    onChange={(event) => setAuthEmail(event.target.value)} required />
                </span>
              </label>
              <label htmlFor="auth-password">Contraseña
                <span className="field-icon password-field"><LockKeyhole size={18} aria-hidden="true" />
                  <input id="auth-password" type={showPassword ? 'text' : 'password'} autoComplete={registering ? 'new-password' : 'current-password'}
                    minLength={registering ? 8 : undefined} placeholder={registering ? 'Mínimo 8 caracteres' : 'Tu contraseña'}
                    value={authPassword} onChange={(event) => setAuthPassword(event.target.value)} required />
                  <button type="button" aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                    className="password-toggle" onClick={() => setShowPassword(!showPassword)}>
                    {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
                  </button>
                </span>
              </label>
              {authError && <p className="form-error" role="alert">{authError}</p>}
              <button className={registering ? 'button button-teal' : 'button button-primary'} type="submit" disabled={authBusy}>
                {authBusy ? 'Conectando…' : registering ? 'Crear cuenta' : 'Iniciar sesión'} <ArrowRight size={18} />
              </button>
            </form>
            {!hasSupabaseConfig() && <p className="form-error">Falta configurar la conexión con Supabase.</p>}
          </>}
        </section>
      </main>
    </div>
  }

  const currentVersion = versions.find((item) => item.id === activeProject?.version_principal_id)
  const proposalsOpen = proposals.filter((item) => item.estado === 'abierta' || item.estado === 'ajustes')
  const proposalCount = activeProject?.propuestas_abiertas ?? proposalsOpen.length
  const canUpload = activeProject && !activeProject.archivado && (hasBaseVersion ? canUploadProposal : canUploadBase)
  const uploadVersionLabel = hasBaseVersion ? 'Nueva propuesta' : 'Subir el primer modelo'
  const pendientes = lines.filter(sinDecidir)
  const metadata = session.user.user_metadata
  const userName = [metadata.nombre, metadata.full_name, metadata.name]
    .find((valor): valor is string => typeof valor === 'string' && valor.trim() !== '')
    ?? session.user.email ?? 'Mi cuenta'

  return <div className="site-page">
    <Atmosphere />
    <header className="glass site-header">
      {activeProject ? <div className="project-identity">
        <button className="button button-outline back-projects" onClick={() => selectProject('')}><ArrowLeft size={17} /> Mis proyectos</button>
        <Building2 size={21} aria-hidden="true" />
        <span className="project-title">{activeProject.nombre}</span>
        {currentVersion && <span className="pill teal">Modelo oficial · versión {currentVersion.numero}</span>}
      </div> : <Brand />}
      <div className="site-actions">
        {!activeProject && <button type="button" className="button button-outline" onClick={() => setShowStory(true)}>
          <CircleHelp size={18} /> ¿Cómo funciona?
        </button>}
        <Notices key={session.user.id} token={token} />
        {!activeProject && <button className="button button-primary" disabled={!currentList || projectBusy} onClick={showCreateProject}>
          <Plus size={18} /> Nuevo proyecto
        </button>}
        {canUpload && <button className="button button-primary" onClick={() => openUpload(hasBaseVersion ? 'proposal' : 'initial')}>
          <Upload size={18} /> {uploadVersionLabel}
        </button>}
        <button className="button button-outline account-button" aria-label="Cerrar sesión" title="Cerrar sesión" onClick={handleSignOut}>
          <span className="account-avatar">{userName.charAt(0).toUpperCase()}</span><span className="account-name">{userName}</span>
          <LogOut size={17} />
        </button>
      </div>
    </header>

    {(dataError || authError) && <div className="form-error site-feedback" role="alert">
      {dataError || authError}
      {dataError && <button className="button button-outline" onClick={() => setReload((value) => value + 1)}>Reintentar</button>}
    </div>}
    {successMessage && <div className="form-notice site-feedback" role="status"><Check size={18} />{successMessage}
      <button className="button button-icon" aria-label="Cerrar aviso" onClick={() => setSuccessMessage('')}><X size={18} /></button>
    </div>}

    {!activeProject ? <ProjectsHome key={session.user.id} projects={projects} loading={!currentList} error={dataError}
      openProject={selectProject} createProject={showCreateProject} /> : <>
      <nav className="glass workspace-nav" aria-label="Opciones del proyecto">
        {views.filter(({ key }) => key !== 'settings' || activeProject.mi_rol === 'propietario')
          .map(({ key, label, icon: Icon }) => <button key={key} className="workspace-tab" data-seccion={key}
          aria-current={activeView === key ? 'page' : undefined} onClick={() => navigate(key)}>
          <Icon size={19} aria-hidden="true" /> {label}
          {key === 'proposals' && <span>{proposalCount}</span>}
        </button>)}
      </nav>
      <main className="workspace-wide">
        {loadingProject ? <p className="glass empty-surface" role="status">Cargando el proyecto…</p>
          : activeView === 'workspace' ? <div className="workspace-stack">
            {!hasBaseVersion ? <section className="glass viewer-panel">
              <div className="viewer-placeholder">
                <IfcIllustration />
                <div className="viewer-caption">
                  <h2>Empecemos por el modelo oficial</h2>
                  <p>Sube el primer archivo IFC del edificio. Sobre él trabajará todo el equipo.</p>
                  {canUpload ? <button className="button button-primary" onClick={() => openUpload('initial')}>
                    <Upload size={17} /> Subir el primer modelo
                  </button> : <p>Lo sube el propietario o un coordinador.</p>}
                </div>
              </div>
            </section> : <div className="inicio">
              <div className="inicio-principal">
              {currentVersion && <section className="glass workspace-panel">
                <div className="section-heading">
                  <div><h1>Modelo oficial</h1>
                    <p className="record-muted">Versión {currentVersion.numero}. Es el edificio que vale para todo el equipo.</p></div>
                  <DownloadMainVersion key={activeProject.id} projectId={activeProject.id} token={token} />
                </div>
                <ModelViewer key={currentVersion.revision_id} revisionId={currentVersion.revision_id} token={token} mode="version" />
              </section>}
              <details className="glass seccion">
                <summary><span>Mapa del proyecto: quién está cambiando qué</span></summary>
                <div className="seccion-cuerpo">
                  <p className="record-muted">La línea gruesa es el modelo oficial. Cada línea punteada es el trabajo de alguien que todavía no se publica. Toca una para abrirla.</p>
                  <Mapa lineas={lines.filter((line) => line.estado.tipo !== 'descartada')}
                    ultima={Math.max(0, ...versions.map((version) => version.numero))} abrir={openProposal} />
                </div>
              </details>
              </div>
              <PanelPropuestas lineas={pendientes} abrir={openProposal} verTodas={() => navigate('proposals')} />
            </div>}
            <p className="connection"><i data-health={health} />{health === 'online' ? 'Conectado' : health === 'offline' ? 'Sin conexión con el servidor' : 'Conectando…'}</p>
          </div> : <section className={selectedProposalId && activeView === 'proposals' ? '' : 'glass workspace-panel'}
            aria-label={views.find(({ key }) => key === activeView)?.label}>
            {!(activeView === 'proposals' && selectedProposalId) && <h1>{views.find(({ key }) => key === activeView)?.label}</h1>}
            {activeView === 'proposals' && currentData?.proposals && (selectedProposalId
              ? <ProposalView key={activeProject.id + '/' + selectedProposalId}
                proposalId={selectedProposalId} token={token} versions={versions} clashes={clashes}
                accountId={session.user.id} role={activeProject.mi_rol} archived={activeProject.archivado}
                mainVersionId={activeProject.version_principal_id} authors={authors}
                abiertas={new Set(proposals.filter((item) => ['abierta', 'ajustes'].includes(item.estado)).map((item) => item.id))}
                estado={lines.find((line) => line.id === selectedProposalId)?.estado}
                onChanged={(message) => {
                  setSuccessMessage(message)
                  setReload((value) => value + 1)
                }}
                onResolved={() => setReload((value) => value + 1)}
                goBack={() => navigate('workspace')} openProposal={openProposal} />
              : !lines.length ? <p className="records-empty">Todavía nadie ha entregado propuestas.</p> : <>
                <p className="record-muted ayuda-estados">
                  <span><span className="chip" data-tipo="lista">✓ Lista para publicar</span> No choca con nada del modelo oficial.</span>
                  <span><span className="chip" data-tipo="decidir">⚠ Falta decidir</span> Tiene un conflicto: algo que ya cambió en el modelo oficial. Hay que elegir qué se queda.</span>
                </p>
                <Tarjetas lineas={pendientes} abrir={openProposal} />
                {lines.some((line) => !sinDecidir(line)) && <details className="grupo grupo-grande">
                  <summary>Ya decididas · {lines.filter((line) => !sinDecidir(line)).length}</summary>
                  <Tarjetas lineas={lines.filter((line) => !sinDecidir(line))} abrir={openProposal} accion="Abrir" />
                </details>}
              </>)}
            {activeView === 'history' && (!currentData?.versions ? null : <Versiones key={activeProject.id}
              versions={versions} proposals={proposals} mainVersionId={activeProject.version_principal_id}
              projectName={activeProject.nombre} token={token} authors={authors} openProposal={openProposal}
              projectId={activeProject.id} canRestore={canUploadBase && !activeProject.archivado}
              onRestored={(message) => {
                setSuccessMessage(message)
                setReload((value) => value + 1)
              }} />)}
            {activeView === 'members' && <Equipo key={activeProject.id} projectId={activeProject.id} token={token}
              role={activeProject.mi_rol} accountId={session.user.id} archived={activeProject.archivado} />}
            {activeView === 'settings' && activeProject.mi_rol === 'propietario' &&
              <ProjectSettings key={activeProject.id} project={activeProject} token={token} onSaved={(updated) => {
                setProjectList((current) => current && {
                  ...current, items: current.items.map((item) => item.id === updated.id ? { ...item, ...updated } : item),
                })
                setProjectData((current) => current?.summary?.id === updated.id
                  ? { ...current, summary: { ...current.summary, ...updated } } : current)
                setSuccessMessage('Configuración guardada.')
              }} onDeleted={(pendingFiles) => {
                setProjectList((current) => current && {
                  ...current, selectedId: '', items: current.items.filter((item) => item.id !== activeProject.id),
                })
                setProjectData(null)
                navigate('workspace')
                setSuccessMessage(pendingFiles
                  ? 'Proyecto eliminado. Quedaron archivos pendientes de limpieza.'
                  : 'Proyecto eliminado.')
                setReload((value) => value + 1)
              }} />}
          </section>}
      </main>
      <Assistant key={activeProject.id} projectId={activeProject.id} token={token} openReference={(reference) => {
        if (reference.tipo === 'propuesta') openProposal(reference.id)
        else navigate(reference.tipo === 'choque' ? 'proposals' : 'history')
      }} />
    </>}

    {uploadMode && <div className="modal-backdrop" onMouseDown={(event) => {
      if (!uploadBusy && event.target === event.currentTarget) setUploadMode(null)
    }}>
      <form className="glass dialog" role="dialog" aria-modal="true" aria-labelledby="upload-title" onSubmit={handleUpload}>
        <header><h2 id="upload-title">{uploadMode === 'initial' ? 'Subir el primer modelo' : 'Nueva propuesta'}</h2>
          <button type="button" className="button button-icon" aria-label="Cerrar" disabled={uploadBusy} onClick={() => setUploadMode(null)}><X size={20} /></button>
        </header>
        <p>{uploadMode === 'initial' ? 'Este archivo será el modelo oficial (versión 1) del que partirá todo el equipo.'
          : 'Entrega tu copia con los cambios. El modelo oficial no se modifica hasta que se publique.'}</p>
        {uploadMode === 'proposal' && <label>¿Qué cambiaste?
          <input placeholder="Ej.: Amplié la ventana de la sala" value={uploadTitle} onChange={(event) => setUploadTitle(event.target.value)} maxLength={200} required />
        </label>}
        <label>Archivo IFC<input type="file" accept=".ifc,application/ifc" onChange={(event) => setSelectedIfc(event.target.files?.[0] || null)} required /></label>
        <label>Algo más para quien revisa (opcional)<textarea value={uploadMessage} onChange={(event) => setUploadMessage(event.target.value)} maxLength={2000} rows={3} /></label>
        {uploadError && <p className="form-error" role="alert">{uploadError}</p>}
        <button type="submit" className="button button-primary" disabled={uploadBusy}>
          {uploadBusy ? 'Subiendo…' : uploadMode === 'initial' ? 'Subir modelo' : 'Entregar propuesta'} <ArrowRight size={17} />
        </button>
      </form>
    </div>}
    <AceptarInvitacion key={'invitacion/' + session.user.id} token={token} correo={session.user.email ?? ''}
      alAceptar={(id) => {
        setProjectList((current) => current && { ...current, selectedId: id })
        setProjectData(null)
        setReload((value) => value + 1)
        navigate('workspace')
        setSuccessMessage('Ya eres parte del proyecto.')
      }} />
    {!invitacionPendiente() && <Bienvenida key={'bienvenida/' + session.user.id} cuenta={session.user.id} verHistoria={() => setShowStory(true)} />}
    {showStory && <Historia cerrar={() => setShowStory(false)} />}
    {showProjectForm && <div className="modal-backdrop" onMouseDown={(event) => {
      if (!projectBusy && event.target === event.currentTarget) setShowProjectForm(false)
    }}>
      <form className="glass dialog" role="dialog" aria-modal="true" aria-labelledby="project-form-title" onSubmit={handleCreateProject}>
        <header><h2 id="project-form-title">Crear proyecto</h2>
          <button type="button" className="button button-icon" aria-label="Cerrar" disabled={projectBusy} onClick={() => setShowProjectForm(false)}><X size={20} /></button>
        </header>
        <label>Nombre del proyecto<input name="nombre" maxLength={120} required autoFocus /></label>
        <label>Descripción (opcional)<textarea name="descripcion" maxLength={2000} rows={3} /></label>
        {projectError && <p className="form-error" role="alert">{projectError}</p>}
        <button className="button button-primary" disabled={projectBusy}>{projectBusy ? 'Creando…' : 'Crear proyecto'} <ArrowRight size={17} /></button>
      </form>
    </div>}
  </div>
}

export default App
