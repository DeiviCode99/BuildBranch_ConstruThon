import { useEffect, useState, type FormEvent } from 'react'
import {
  Activity, AlertTriangle, ArrowDown, ArrowRight, Bell, Box, Boxes, Check, ChevronDown,
  ChevronRight, CircleHelp, GitBranch, GitCommitHorizontal, GitMerge,
  GitPullRequest, HardHat, Layers, LogOut, MessageCircle, MoreHorizontal,
  Plus, Search, Send, Settings2, ShieldCheck, UsersRound, X, type LucideIcon,
} from 'lucide-react'
import type { Session } from '@supabase/supabase-js'
import { ApiError, buildBranchApi, type Clash, type Project, type Proposal, type ProjectVersion } from './lib/api'
import { ClashesView, ProposalView, ProposalsView, VersionsView } from './ProjectViews'
import { getSupabaseClient, hasSupabaseConfig } from './lib/supabase'

type ViewKey = 'workspace' | 'proposals' | 'clashes' | 'history'
type SymbolKey = 'branch' | 'checkpoint' | 'request' | 'approval' | 'merge' | 'repository' | 'conflict' | 'member'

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

const symbolIcons: Record<SymbolKey, LucideIcon> = {
  branch: Layers, checkpoint: GitCommitHorizontal, request: GitPullRequest,
  approval: ShieldCheck, merge: GitMerge, repository: Boxes,
  conflict: AlertTriangle, member: HardHat,
}
const symbolLabels: { key: SymbolKey; title: string }[] = [
  { key: 'branch', title: 'Variante' }, { key: 'checkpoint', title: 'Hito' },
  { key: 'request', title: 'Solicitud' }, { key: 'approval', title: 'Aprobación' },
  { key: 'merge', title: 'Ensamble' }, { key: 'repository', title: 'Proyecto' },
  { key: 'conflict', title: 'Interferencia' }, { key: 'member', title: 'Colaborador' },
]
function SymbolBadge({ kind, size = 16 }: { kind: SymbolKey; size?: number }) {
  const Icon = symbolIcons[kind]
  return <span className={'symbol-badge symbol-' + kind}><Icon size={size} strokeWidth={1.8} aria-hidden="true" /></span>
}
function StatusDot({ status }: { status: string }) {
  return <span className={'status-dot status-' + status} aria-label={status} />
}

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
  const [showAllSymbols, setShowAllSymbols] = useState(false)
  const [selectedProposalId, setSelectedProposalId] = useState<string | null>(null)
  const [assistantOpen, setAssistantOpen] = useState(true)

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
          && current.selectedId === item.id)?.id ?? items[0]?.id ?? '',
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
    const credentials = { email: authEmail.trim(), password: authPassword }
    setAuthBusy(true)
    try {
      const { data, error } = authMode === 'register'
        ? await supabase.auth.signUp({
          ...credentials,
          options: { emailRedirectTo: new URL('/', window.location.origin).href },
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
        ...current, items: [project, ...current.items], selectedId: project.id, error: '',
      } : current)
      navigate('workspace')
      setShowProjectForm(false)
    } catch (error) {
      setProjectError(error instanceof Error ? error.message : 'No se pudo crear el proyecto.')
    } finally {
      setProjectBusy(false)
    }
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
  const projectName = activeProject?.nombre ?? 'Sin proyecto seleccionado'
  const proposalCount = activeProject?.propuestas_abiertas
    ?? proposals.filter((item) => ['abierta', 'ajustes'].includes(item.estado)).length
  const openClashCount = activeProject?.choques_abiertos
    ?? clashes.filter((item) => item.estado === 'abierto').length
  const currentVersion = versions.find((item) =>
    item.id === activeProject?.version_principal_id)?.numero
  const visibleProposals = proposals.map((item) => ({
    id: item.id, numero: item.numero, title: item.titulo, discipline: item.disciplina,
    status: item.desactualizada ? 'Base desactualizada' : item.estado,
    color: item.estado === 'aprobada' ? 'green' : item.estado === 'rechazada' ? 'muted' : 'orange',
  }))
  const branches = proposals.map((item) => ({
    id: item.id, name: 'propuesta/' + item.disciplina.toLowerCase().replaceAll(' ', '-'),
    detail: item.titulo, kind: 'branch' as SymbolKey,
    status: item.desactualizada ? 'conflict' : item.estado === 'abierta' ? 'review' : item.estado === 'aprobada' ? 'stable' : 'ready',
  }))
  const activeNav: { key: ViewKey; title: string; icon: LucideIcon }[] = [
    { key: 'workspace', title: 'Espacio de trabajo', icon: Box },
    { key: 'proposals', title: 'Propuestas', icon: GitBranch },
    { key: 'clashes', title: 'Interferencias', icon: AlertTriangle },
    { key: 'history', title: 'Versiones', icon: GitCommitHorizontal },
  ]

  if (!token || !session) {
    const registering = authMode === 'register'
    return (
      <main className="access-page">
        <div className="access-layout">
          <section className="access-brand" aria-label="BuildBranch">
            <span className="access-logo" aria-hidden="true"><span className="brand-cube"><i /><i /><i /></span></span>
            <strong>BuildBranch</strong>
            <p>Colaboración y control de versiones para proyectos BIM.</p>
          </section>
          <section className="access-panel" aria-labelledby="auth-title">
            {!authReady || session ? <>
              <h1 id="auth-title">Verificando sesión</h1>
              {checkedSession?.error ? <>
                <p className="auth-error" role="alert">{checkedSession.error}</p>
                <button className="button button-primary" onClick={() => {
                  setSessionCheck(null)
                  setCheckAttempt((value) => value + 1)
                }}>Reintentar</button>
                <button className="access-switch" onClick={handleSignOut}>Cerrar sesión</button>
              </> : <p role="status">Estamos comprobando el acceso a BuildBranch.</p>}
              {authError && <p className="auth-error" role="alert">{authError}</p>}
            </> : <>
              <h1 id="auth-title">{registering ? 'Crear cuenta' : 'Iniciar sesión'}</h1>
              {authNotice && <p className="auth-notice" role="status">{authNotice}</p>}
              <form className="access-form" onSubmit={handleAuth} aria-labelledby="auth-title">
                <label htmlFor="auth-email">Correo electrónico
                  <input id="auth-email" type="email" autoComplete="email" value={authEmail}
                    onChange={(event) => setAuthEmail(event.target.value)} required />
                </label>
                <label htmlFor="auth-password">Contraseña
                  <input id="auth-password" type="password" autoComplete={registering ? 'new-password' : 'current-password'}
                    minLength={registering ? 6 : undefined} value={authPassword}
                    onChange={(event) => setAuthPassword(event.target.value)} required />
                </label>
                {authError && <div className="auth-error" role="alert"><AlertTriangle size={18} />{authError}</div>}
                <button className="button button-primary" type="submit" disabled={authBusy}>
                  {authBusy ? 'Conectando…' : registering ? 'Crear cuenta' : 'Iniciar sesión'} <ArrowRight size={18} />
                </button>
              </form>
              <button className="access-switch" type="button" disabled={authBusy}
                onClick={() => openAuth(registering ? 'login' : 'register')}>
                {registering ? 'Ya tengo una cuenta' : 'Registrarse'}
              </button>
              {!hasSupabaseConfig() && <p className="auth-error">Falta configurar la conexión con Supabase.</p>}
            </>}
          </section>
        </div>
      </main>
    )
  }

  return (
    <div className="app-shell">
      <aside className="rail" aria-label="Navegación principal">
        <a className="brand-mark" href="#workspace" aria-label="BuildBranch"><span className="brand-cube"><i /><i /><i /></span></a>
        <div className="rail-divider" />
        <nav className="rail-links">
          {activeNav.map(({ key, title, icon: Icon }) => (
            <button key={key} className={'rail-button ' + (activeView === key ? 'is-active' : '')} title={title} aria-label={title} onClick={() => navigate(key)}>
              <Icon size={19} strokeWidth={1.8} />{key === 'clashes' && openClashCount > 0 && <span className="rail-alert" />}
            </button>
          ))}
        </nav>
        <div className="rail-bottom">
          <button className="rail-button" title="Ayuda" aria-label="Ayuda"><CircleHelp size={18} /></button>
          <button className="rail-button" title="Configuración" aria-label="Configuración"><Settings2 size={18} /></button>
          <div className="rail-avatar">{session?.user.email?.slice(0, 1).toUpperCase() || 'S'}</div>
        </div>
      </aside>

      <aside className="project-sidebar">
        <div className="sidebar-brand">
          <span className="brand-cube brand-cube-small"><i /><i /><i /></span><span>BuildBranch</span>
          <button className="icon-button sidebar-more" aria-label="Más opciones"><MoreHorizontal size={18} /></button>
        </div>
        <div className="project-picker">
          <div className="project-avatar"><Box size={17} /></div>
          <div className="project-picker-copy"><span className="eyebrow">PROYECTO BIM</span><strong>{projectName}</strong></div>
        </div>
        <div className="sidebar-section-heading">
          <div><span className="eyebrow">CONTROL DE VERSIONES</span><h2>Ramas de trabajo</h2></div>
          <button className="icon-button" aria-label="Buscar ramas"><Search size={16} /></button>
        </div>
        <div className="branch-tree" aria-label="Variantes del proyecto">
          {branches.length === 0 ? <div className="sidebar-empty">Este proyecto todavía no tiene propuestas.</div> : branches.map((branch, index) => (
            <button className={'branch-row ' + (index === 0 ? 'branch-root' : '')} key={branch.id} onClick={() => openProposal(branch.id)}>
              <span className="branch-indent">{index > 0 && <span className="branch-stem" />}</span>
              <SymbolBadge kind={branch.kind} size={15} />
              <span className="branch-copy"><strong>{branch.name}</strong><small>{branch.detail}</small></span><StatusDot status={branch.status} />
            </button>
          ))}
        </div>
        <div className="sidebar-card main-version-card">
          <div className="card-icon success"><GitCommitHorizontal size={17} /></div>
          <div><span className="eyebrow">VERSIÓN PRINCIPAL</span><strong>{currentVersion ? 'v' + currentVersion : 'Sin versión'}</strong></div>
          <span className="live-pill"><span /> ACTIVA</span>
        </div>
        <div className="symbol-key">
          <button className="symbol-key-heading" onClick={() => setShowAllSymbols(!showAllSymbols)} aria-expanded={showAllSymbols}>
            <span className="eyebrow">SIMBOLOGÍA BUILDBRANCH</span><ChevronDown size={14} className={showAllSymbols ? 'rotate' : ''} />
          </button>
          <div className="symbol-grid">{symbolLabels.slice(0, showAllSymbols ? symbolLabels.length : 4).map(({ key, title }) => (
            <div className="symbol-key-item" key={key}><SymbolBadge kind={key} size={14} /><span>{title}</span></div>
          ))}</div>
        </div>
        <div className="sidebar-footer">
          <div className="connection-line"><span className={'connection-indicator ' + health} /><span>{health === 'online' ? 'API conectada' : health === 'offline' ? 'API sin conexión' : 'Verificando API'}</span></div>
          <span className="build-tag">BUILD 0.1.0</span>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div className="breadcrumbs">
            <span>Workspace</span><ChevronRight size={14} /><strong>{projectName}</strong><span className="crumb-divider" />
            <span className="version-chip"><GitCommitHorizontal size={13} />{currentVersion ? 'v' + currentVersion : 'Sin versión base'}</span>
          </div>
          <div className="top-actions">
            <span className="connected-chip"><Check size={13} /> CONECTADO</span>
            <button className="icon-button notification-button" aria-label="Avisos"><Bell size={18} /><i /></button>
            <button className="user-menu" onClick={handleSignOut} title="Cerrar sesión" aria-label="Cerrar sesión">
              <span className="user-avatar">{session.user.email?.slice(0, 1).toUpperCase() || 'U'}</span>
              <span className="user-email">{session.user.email}</span><LogOut size={14} />
            </button>
          </div>
        </header>
        {session && <section className="project-toolbar" aria-label="Gestión del proyecto">
          <label className="project-select-label" htmlFor="active-project">Proyecto activo
            <select id="active-project" value={projectId ?? ''} disabled={!projects.length || projectBusy}
              onChange={(event) => {
                const selectedId = event.currentTarget.value
                setProjectList((current) => current ? { ...current, selectedId } : current)
                navigate('workspace')
                setSuccessMessage('')
              }}>
              {!projects.length && <option value="">{loadingProject ? 'Cargando…' : 'Sin proyectos'}</option>}
              {projects.map((item) => <option key={item.id} value={item.id}>{item.nombre}</option>)}
            </select>
          </label>
          {activeProject?.mi_rol && <span className="project-role">Rol: {activeProject.mi_rol}</span>}
          <button className="button button-outline" disabled={!currentList || projectBusy}
            onClick={() => { setProjectError(''); setShowProjectForm(true) }}><Plus size={15} /> Crear proyecto</button>
        </section>}
        {dataError && <div className="api-error" role="status"><AlertTriangle size={15} />{dataError}
          <button className="button button-outline button-small" onClick={() => setReload((value) => value + 1)}>Reintentar</button>
        </div>}
        {session && authError && <div className="api-error" role="alert">{authError}</div>}
        {successMessage && <div className="success-message" role="status"><Check size={15} />{successMessage}<button aria-label="Cerrar aviso" onClick={() => setSuccessMessage('')}><X size={14} /></button></div>}

        <nav className="workspace-nav" aria-label="Vistas del proyecto">
          {activeNav.map(({ key, title, icon: Icon }) => <button key={key}
            className="workspace-tab" aria-current={activeView === key ? 'page' : undefined}
            onClick={() => navigate(key)}><Icon size={18} aria-hidden="true" />{title}</button>)}
        </nav>

        <div className={activeView === 'workspace' ? 'workspace-body' : 'workspace-body workspace-body-records'}>
          <section className="viewer-column">
            <div className="page-heading">
              <div><div className="eyebrow">{activeView === 'workspace' ? 'ESPACIO DE TRABAJO' : activeView === 'proposals' ? 'CONTROL DE CAMBIOS' : activeView === 'clashes' ? 'VALIDACIÓN TÉCNICA' : 'HISTORIAL DEL MODELO'}</div>
                <h1>{activeView === 'workspace' ? 'Modelo y propuestas' : activeView === 'proposals' ? 'Propuestas de cambio' : activeView === 'clashes' ? 'Interferencias detectadas' : 'Versiones del proyecto'}</h1></div>
              <div className="heading-actions">
                <button className="button button-outline"><UsersRound size={16} /> Equipo</button>
                {activeProject && !activeProject.archivado && (hasBaseVersion ? canUploadProposal : canUploadBase) &&
                  <button className="button button-primary" onClick={() => openUpload(hasBaseVersion ? 'proposal' : 'initial')}>
                    <Plus size={16} /> {hasBaseVersion ? 'Subir propuesta' : 'Subir versión inicial'}
                  </button>}
              </div>
            </div>
            {loadingProject && <div className="loading-strip"><Activity size={15} /> Cargando datos del proyecto…</div>}
            {session && !loadingProject && !dataError && !activeProject &&
              <p className="empty-note">Crea un proyecto para empezar.</p>}
            {activeProject?.descripcion && <p className="project-description">{activeProject.descripcion}</p>}
            {activeProject && !hasBaseVersion && <p className="records-empty">
              {canUploadBase ? 'Carga el primer IFC como versión inicial para habilitar las propuestas.'
                : 'El propietario o un coordinador debe cargar la versión inicial del proyecto.'}
            </p>}

            {activeProject && activeView === 'workspace' && <section className="model-placeholder" aria-label="Visor IFC">
              <div className="model-placeholder-icon"><Box size={32} aria-hidden="true" /></div>
              <h2>Visor IFC en construcción</h2>
              <p>Puedes consultar las propuestas, interferencias y versiones registradas de este proyecto.</p>
              <button className="button button-outline" onClick={() => navigate('proposals')}>
                Ver propuestas <ArrowRight size={17} />
              </button>
            </section>}
            {activeProject && currentData?.proposals && activeView === 'proposals' && (
              selectedProposalId && proposals.some((item) => item.id === selectedProposalId)
                ? <ProposalView key={activeProject.id + '/' + selectedProposalId}
                  proposalId={selectedProposalId} token={token} versions={versions} clashes={clashes}
                  goBack={() => navigate('proposals')} openProposal={openProposal} />
                : <ProposalsView proposals={proposals} openProposal={openProposal} />
            )}
            {activeProject && currentData?.clashes && activeView === 'clashes' &&
              <ClashesView clashes={clashes} openProposal={openProposal} />}
            {activeProject && currentData?.versions && activeView === 'history' &&
              <VersionsView versions={versions} mainVersionId={activeProject.version_principal_id} />}
          </section>

          {activeView === 'workspace' && <aside className="inspector">
            <div className="inspector-header"><div><span className="eyebrow">REVISIÓN ACTIVA</span><h2>Propuestas y validación</h2></div><button className="icon-button" aria-label="Más opciones de revisión"><MoreHorizontal size={17} /></button></div>
            <div className="inspector-summary"><div className="summary-count"><span className="count-icon proposal"><GitPullRequest size={16} /></span><div><strong>{proposalCount}</strong><span>propuestas abiertas</span></div></div><div className="summary-count"><span className="count-icon conflict"><AlertTriangle size={16} /></span><div><strong>{openClashCount}</strong><span>interferencias</span></div></div></div>
            <div className="inspector-section">
              <div className="section-title-row compact"><div><span className="eyebrow">CAMBIOS PROPUESTOS</span></div><button className="icon-button small" aria-label="Filtrar propuestas"><ArrowDown size={14} /></button></div>
              <div className="proposal-list">{visibleProposals.slice(0, 3).map((item) => <button className="proposal-row" key={item.id} onClick={() => openProposal(item.id)}><div className={'proposal-mark ' + item.color}><GitBranch size={16} /></div><div className="proposal-copy"><strong>{item.title}</strong><span>{item.discipline} <i /> #{item.numero}</span></div><span className={'proposal-state ' + item.color}>{item.status}</span></button>)}{visibleProposals.length === 0 && <p className="empty-note">Todavía no hay propuestas para revisar.</p>}</div>
              <button className="full-width-button" onClick={() => navigate('proposals')}>Ver todas las propuestas <ArrowRight size={14} /></button>
            </div>
            <div className="inspector-section conflict-section">
              <div className="section-title-row compact"><div><span className="eyebrow">INDICADORES DE VALIDACIÓN</span><h3>Interferencias detectadas</h3></div><span className="warning-count">{openClashCount} abiertas</span></div>
              <div className="conflict-row"><span className="conflict-severity" /><div><strong>{typeof clashes[0]?.propiedades.elemento === 'string' ? clashes[0].propiedades.elemento : clashes[0]?.global_id || 'Sin elemento seleccionado'}</strong><span>{clashes[0]?.regla || 'No hay interferencias abiertas'}</span></div><ChevronRight size={16} /></div>
              <button className="full-width-button" onClick={() => navigate('clashes')}>Abrir centro de interferencias <ArrowRight size={14} /></button>
            </div>
            <div className="assistant-section">
              <div className="assistant-heading"><div className="assistant-avatar"><MessageCircle size={16} /></div><div><strong>Asistente BIM</strong><span>Lectura de cambios del proyecto</span></div><button className="icon-button small" aria-label={assistantOpen ? 'Contraer asistente' : 'Expandir asistente'} onClick={() => setAssistantOpen(!assistantOpen)}><ChevronDown size={15} className={assistantOpen ? '' : 'rotate'} /></button></div>
              {assistantOpen && <><div className="assistant-status"><StatusDot status="review" /> Panel preparado · conexión pendiente en la API</div><div className="assistant-message"><span className="assistant-message-icon"><Activity size={14} /></span><p>Cuando se active, podré explicar qué elementos cambiaron y por qué una propuesta entra en conflicto con otra.</p></div><form className="assistant-input" onSubmit={(event) => event.preventDefault()}><input disabled placeholder="Pregunta por un cambio o interferencia" aria-label="Pregunta al asistente" /><button type="submit" disabled aria-label="Enviar pregunta"><Send size={15} /></button></form><span className="assistant-footnote">El asistente no toma decisiones por el coordinador.</span></>}
            </div>
          </aside>}
        </div>
      </main>

      {uploadMode && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
        if (!uploadBusy && event.target === event.currentTarget) setUploadMode(null)
      }}>
        <form className="auth-modal upload-modal" role="dialog" aria-modal="true" aria-labelledby="upload-title" onSubmit={handleUpload}>
          <div className="auth-modal-header"><div className="auth-mark"><GitPullRequest size={17} /></div><button type="button" className="icon-button" aria-label="Cerrar" disabled={uploadBusy} onClick={() => setUploadMode(null)}><X size={18} /></button></div>
          <h2 id="upload-title">{uploadMode === 'initial' ? 'Subir versión inicial' : 'Sube un cambio IFC'}</h2>
          <p>{uploadMode === 'initial' ? 'Este archivo quedará como versión principal v1 y será la base de las propuestas.'
            : 'El archivo quedará asociado a la versión principal y a tu disciplina.'}</p>
          {uploadMode === 'proposal' &&
            <label>Título de la propuesta<input value={uploadTitle} onChange={(event) => setUploadTitle(event.target.value)} placeholder="Ej. Reubicar bajante sanitaria" maxLength={200} required /></label>}
          <label>Archivo IFC<input type="file" accept=".ifc,application/ifc" onChange={(event) => setSelectedIfc(event.target.files?.[0] || null)} required /></label>
          <label>Descripción (opcional)<input value={uploadMessage} onChange={(event) => setUploadMessage(event.target.value)} maxLength={2000} /></label>
          {uploadError && <div className="auth-error" role="alert"><AlertTriangle size={15} />{uploadError}</div>}
          <button className="button button-primary auth-submit" type="submit" disabled={uploadBusy}>
            {uploadBusy ? 'Subiendo IFC…' : uploadMode === 'initial' ? 'Registrar versión v1' : 'Crear propuesta'} <ArrowRight size={15} />
          </button>
        </form>
      </div>}
      {showProjectForm && session && <div className="modal-backdrop">
        <form className="auth-modal" role="dialog" aria-modal="true" aria-labelledby="project-form-title" onSubmit={handleCreateProject}>
          <div className="auth-modal-header"><h2 id="project-form-title">Crear proyecto</h2>
            <button type="button" className="icon-button" aria-label="Cerrar" disabled={projectBusy} onClick={() => setShowProjectForm(false)}><X size={18} /></button>
          </div>
          <label>Nombre del proyecto<input name="nombre" maxLength={120} required autoFocus /></label>
          <label>Descripción (opcional)<textarea name="descripcion" maxLength={2000} rows={3} /></label>
          {projectError && <div className="auth-error" role="alert"><AlertTriangle size={15} />{projectError}</div>}
          <button className="button button-primary auth-submit" disabled={projectBusy}>{projectBusy ? 'Creando…' : 'Crear proyecto'} <ArrowRight size={15} /></button>
        </form>
      </div>}

    </div>
  )
}
export default App

