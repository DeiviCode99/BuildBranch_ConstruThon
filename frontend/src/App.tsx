import { useEffect, useState, type FormEvent } from 'react'
import {
  ArrowLeft, ArrowRight, AlertTriangle, Box, Building2, Check, Eye, EyeOff, GitBranch,
  GitCommitHorizontal, History, LockKeyhole, LogOut, Mail, Plus, Settings, Upload, UsersRound, X,
} from 'lucide-react'
import type { Session } from '@supabase/supabase-js'
import {
  ApiError, buildBranchApi, type Clash, type Project, type Proposal, type ProjectVersion,
} from './lib/api'
import {
  Assistant, Atmosphere, Brand, Notices, ProjectActivity, ProjectSettings, ProjectsHome,
} from './DesignShell'
import { AceptarInvitacion, Equipo, invitacionPendiente, recordarInvitacion } from './Equipo'
import { IfcIllustration } from './IfcIllustration'
import { ModelViewer } from './ModelViewer'
import { ClashesView, DownloadMainVersion, ProposalView, ProposalsView, VersionsView } from './ProjectViews'
import { getSupabaseClient, hasSupabaseConfig } from './lib/supabase'

const views = [
  { key: 'workspace', label: 'Visor 3D', icon: Box },
  { key: 'proposals', label: 'Propuestas', icon: GitBranch },
  { key: 'clashes', label: 'Conflictos', icon: AlertTriangle },
  { key: 'history', label: 'Versiones', icon: GitCommitHorizontal },
  { key: 'members', label: 'Miembros y roles', icon: UsersRound },
  { key: 'activity', label: 'Actividad', icon: History },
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
        setSuccessMessage('Versión inicial v1 registrada. Ya puedes subir propuestas sobre esta base.')
        navigate('history')
      } else {
        const result = await buildBranchApi.createProposal(activeProject.id, token, uploadTitle, selectedIfc, uploadMessage)
        setSuccessMessage('Propuesta #' + result.propuesta.numero + ' registrada.')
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
  const clashCount = activeProject?.choques_abiertos ?? clashes.filter((item) => item.estado === 'abierto').length
  const canUpload = activeProject && !activeProject.archivado && (hasBaseVersion ? canUploadProposal : canUploadBase)
  const uploadVersionLabel = hasBaseVersion ? 'Subir nueva versión IFC' : 'Subir versión inicial IFC'
  const userName = typeof session.user.user_metadata.nombre === 'string'
    ? session.user.user_metadata.nombre : session.user.email ?? 'Mi cuenta'

  return <div className="site-page">
    <Atmosphere />
    <header className="glass site-header">
      {activeProject ? <div className="project-identity">
        <button className="button button-outline back-projects" onClick={() => selectProject('')}><ArrowLeft size={17} /> Mis proyectos</button>
        <Building2 size={21} aria-hidden="true" />
        <span className="project-title">{activeProject.nombre}</span>
        {currentVersion && <span className="pill teal">v{currentVersion.numero} Principal</span>}
      </div> : <Brand />}
      <div className="site-actions">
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
        {views.filter(({ key }) => (key !== 'activity' || canUploadBase)
          && (key !== 'settings' || activeProject.mi_rol === 'propietario'))
          .map(({ key, label, icon: Icon }) => <button key={key} className="workspace-tab"
          aria-current={activeView === key ? 'page' : undefined} onClick={() => navigate(key)}>
          <Icon size={19} aria-hidden="true" /> {label}
          {key === 'proposals' && <span>{proposalCount}</span>}
          {key === 'clashes' && <span>{clashCount}</span>}
        </button>)}
      </nav>
      <main className={activeView === 'workspace' ? 'workspace-grid' : 'workspace-wide'}>
        {loadingProject ? <p className="glass empty-surface" role="status">Cargando datos del proyecto…</p>
          : activeView === 'workspace' ? <>
            <div className="workspace-stack">
              <section className="glass viewer-panel" aria-labelledby="viewer-title">
                <header><div><h1 id="viewer-title">Visor 3D</h1><p>{activeProject.nombre}</p></div>
                  {currentVersion ? <span className="pill teal">Modelo IFC · v{currentVersion.numero}</span>
                    : <span className="pill amber">Sin versión principal</span>}
                </header>
                {currentVersion ? <ModelViewer key={currentVersion.revision_id} revisionId={currentVersion.revision_id}
                  token={token} mode="version" /> : <div className="viewer-placeholder">
                  <IfcIllustration />
                  <div className="viewer-caption">
                    <span className="pill">Ilustración de referencia</span>
                    <h2>Aún no hay modelo</h2>
                    <p>Cuando se registre la versión inicial, aquí verás el modelo 3D del proyecto.</p>
                    {!hasBaseVersion && canUpload && <button className="button button-primary" onClick={() => openUpload('initial')}>
                      <Upload size={17} /> Subir versión inicial
                    </button>}
                    {!hasBaseVersion && !canUpload && <p>Un propietario o coordinador debe cargar la versión inicial.</p>}
                  </div>
                </div>}
                <footer><span className="connection"><i data-health={health} />{health === 'online' ? 'API conectada' : health === 'offline' ? 'API sin conexión' : 'Verificando API'}</span>
                  <button className="button button-outline" onClick={() => navigate('history')}>Ver versiones <ArrowRight size={16} /></button>
                </footer>
              </section>
              {currentData?.versions && <section className="glass workspace-panel">
                <div className="section-heading">
                  <h2>Historial de versión principal</h2>
                  {hasBaseVersion && <DownloadMainVersion key={activeProject.id} projectId={activeProject.id} token={token} />}
                </div>
                <VersionsView versions={versions.slice(0, 3)} mainVersionId={activeProject.version_principal_id} />
              </section>}
              {canUploadBase && <section className="glass workspace-panel"><h2>Actividad reciente</h2>
                <ProjectActivity key={activeProject.id} projectId={activeProject.id} compact />
              </section>}
            </div>
            <aside className="workspace-stack" aria-label="Resumen del proyecto">
              <section className="glass workspace-panel">
                <div className="section-heading"><h2>Propuestas abiertas</h2><span className="pill">{proposalCount}</span></div>
                {currentData?.proposals && <ProposalsView proposals={proposalsOpen.slice(0, 3)} openProposal={openProposal} />}
                <button className="button button-outline" onClick={() => navigate('proposals')}>Todas las propuestas <ArrowRight size={16} /></button>
              </section>
              <section className="glass workspace-panel">
                <div className="section-heading"><h2>Alertas activas</h2><span className="pill amber">{clashCount}</span></div>
                <button className="button button-outline" onClick={() => navigate('clashes')}>Revisar alertas <ArrowRight size={16} /></button>
              </section>
              <section className="glass workspace-panel"><h2>Colaboradores y roles</h2>
                <button className="button button-outline" onClick={() => navigate('members')}><UsersRound size={17} /> Ver equipo</button>
              </section>
            </aside>
          </> : <section className="glass workspace-panel" aria-labelledby="view-title">
            <h1 id="view-title">{views.find(({ key }) => key === activeView)?.label}</h1>
            {activeView === 'proposals' && currentData?.proposals && (selectedProposalId
              ? <ProposalView key={activeProject.id + '/' + selectedProposalId}
                proposalId={selectedProposalId} token={token} versions={versions} clashes={clashes}
                accountId={session.user.id} role={activeProject.mi_rol} archived={activeProject.archivado}
                mainVersionId={activeProject.version_principal_id} onChanged={(message) => {
                  setSuccessMessage(message)
                  setReload((value) => value + 1)
                }}
                goBack={() => navigate('proposals')} openProposal={openProposal} />
              : <ProposalsView proposals={proposals} openProposal={openProposal} />)}
            {activeView === 'clashes' && currentData?.clashes && <ClashesView clashes={clashes} openProposal={openProposal} />}
            {activeView === 'history' && <>
              {hasBaseVersion && <DownloadMainVersion key={activeProject.id} projectId={activeProject.id} token={token} />}
              {canUpload ? <div className="record-card">
                <button className="button button-primary" onClick={() => openUpload(hasBaseVersion ? 'proposal' : 'initial')}>
                  <Upload size={18} /> {uploadVersionLabel}
                </button>
                <p>{hasBaseVersion
                  ? 'El IFC se cargará como propuesta. Al aprobarla, se convertirá en la nueva versión principal.'
                  : 'Carga el primer IFC para registrar la versión principal del proyecto.'}</p>
              </div> : <p className="record-muted">{activeProject.archivado
                ? 'El proyecto está archivado.'
                : hasBaseVersion ? 'Tu rol tiene acceso de lectura al historial.'
                  : 'Un propietario o coordinador debe cargar la versión inicial.'}</p>}
              {currentData?.versions && <VersionsView versions={versions} mainVersionId={activeProject.version_principal_id} />}
            </>}
            {activeView === 'members' && <Equipo key={activeProject.id} projectId={activeProject.id} token={token}
              role={activeProject.mi_rol} accountId={session.user.id} archived={activeProject.archivado} />}
            {activeView === 'activity' && canUploadBase &&
              <ProjectActivity key={activeProject.id} projectId={activeProject.id} />}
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
                  ? 'Proyecto eliminado. Quedaron archivos pendientes de limpieza en Storage.'
                  : 'Proyecto eliminado.')
                setReload((value) => value + 1)
              }} />}
          </section>}
      </main>
      <Assistant key={activeProject.id} projectId={activeProject.id} token={token} openReference={(reference) => {
        if (reference.tipo === 'propuesta') openProposal(reference.id)
        else navigate(reference.tipo === 'choque' ? 'clashes' : 'history')
      }} />
    </>}

    {uploadMode && <div className="modal-backdrop" onMouseDown={(event) => {
      if (!uploadBusy && event.target === event.currentTarget) setUploadMode(null)
    }}>
      <form className="glass dialog" role="dialog" aria-modal="true" aria-labelledby="upload-title" onSubmit={handleUpload}>
        <header><h2 id="upload-title">{uploadMode === 'initial' ? 'Subir versión inicial' : 'Subir propuesta IFC'}</h2>
          <button type="button" className="button button-icon" aria-label="Cerrar" disabled={uploadBusy} onClick={() => setUploadMode(null)}><X size={20} /></button>
        </header>
        <p>{uploadMode === 'initial' ? 'Este archivo quedará como versión principal v1 y será la base de las propuestas.'
          : 'El archivo quedará asociado a la versión principal y a tu disciplina.'}</p>
        {uploadMode === 'proposal' && <label>Título de la propuesta
          <input value={uploadTitle} onChange={(event) => setUploadTitle(event.target.value)} maxLength={200} required />
        </label>}
        <label>Archivo IFC<input type="file" accept=".ifc,application/ifc" onChange={(event) => setSelectedIfc(event.target.files?.[0] || null)} required /></label>
        <label>Descripción (opcional)<textarea value={uploadMessage} onChange={(event) => setUploadMessage(event.target.value)} maxLength={2000} rows={3} /></label>
        {uploadError && <p className="form-error" role="alert">{uploadError}</p>}
        <button type="submit" className="button button-primary" disabled={uploadBusy}>
          {uploadBusy ? 'Subiendo IFC…' : uploadMode === 'initial' ? 'Registrar versión v1' : 'Crear propuesta'} <ArrowRight size={17} />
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
