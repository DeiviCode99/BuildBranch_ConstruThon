import { useEffect, useState, type FormEvent } from 'react'
import {
  Activity, AlertTriangle, ArrowDown, ArrowRight, Bell, Box, Boxes, Check, ChevronDown,
  ChevronRight, CircleHelp, FileText, GitBranch, GitCommitHorizontal, GitMerge,
  GitPullRequest, HardHat, Layers, LogOut, Menu, MessageCircle, MoreHorizontal,
  Plus, Search, Send, Settings2, ShieldCheck, UsersRound, X, type LucideIcon,
} from 'lucide-react'
import type { Session } from '@supabase/supabase-js'
import { buildBranchApi, type Clash, type Project, type Proposal, type ProjectVersion } from './lib/api'
import { getSupabaseClient, hasSupabaseConfig } from './lib/supabase'

type ViewKey = 'workspace' | 'proposals' | 'clashes' | 'history'
type SymbolKey = 'branch' | 'checkpoint' | 'request' | 'approval' | 'merge' | 'repository' | 'conflict' | 'member'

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
const demoProposals = [
  { id: 'p-1', numero: 12, title: 'Reubicar bajante sanitaria', discipline: 'Instalaciones', status: 'En revisión', color: 'orange' },
  { id: 'p-2', numero: 11, title: 'Refuerzo de viga V-12', discipline: 'Estructuras', status: 'Lista para integrar', color: 'blue' },
  { id: 'p-3', numero: 10, title: 'Ajuste de sala de reuniones', discipline: 'Arquitectura', status: 'Actualizada', color: 'green' },
]
const demoBranches = [
  { name: 'principal', detail: 'Versión aprobada · v3', kind: 'repository' as SymbolKey, status: 'stable' },
  { name: 'propuesta/estructuras', detail: 'Refuerzo de viga V-12', kind: 'branch' as SymbolKey, status: 'ready' },
  { name: 'propuesta/instalaciones', detail: 'Bajante sanitaria', kind: 'branch' as SymbolKey, status: 'conflict' },
  { name: 'propuesta/arquitectura', detail: 'Sala de reuniones', kind: 'branch' as SymbolKey, status: 'review' },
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
  const [projects, setProjects] = useState<Project[]>([])
  const [activeProject, setActiveProject] = useState<Project | null>(null)
  const [proposals, setProposals] = useState<Proposal[]>([])
  const [clashes, setClashes] = useState<Clash[]>([])
  const [versions, setVersions] = useState<ProjectVersion[]>([])
  const [loadingProject, setLoadingProject] = useState(false)
  const [dataError, setDataError] = useState('')
  const [activeView, setActiveView] = useState<ViewKey>('workspace')
  const [showAuth, setShowAuth] = useState(false)
  const [showUpload, setShowUpload] = useState(false)
  const [uploadBusy, setUploadBusy] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadMessage, setUploadMessage] = useState('')
  const [selectedIfc, setSelectedIfc] = useState<File | null>(null)
  const [successMessage, setSuccessMessage] = useState('')
  const [authBusy, setAuthBusy] = useState(false)
  const [authError, setAuthError] = useState('')
  const [authEmail, setAuthEmail] = useState('')
  const [authPassword, setAuthPassword] = useState('')
  const [showAllSymbols, setShowAllSymbols] = useState(false)
  const [viewerMode, setViewerMode] = useState<'modelo' | 'diferencias'>('diferencias')
  const [selectedFloor, setSelectedFloor] = useState('Nivel 02')
  const [assistantOpen, setAssistantOpen] = useState(true)

  useEffect(() => {
    let alive = true
    buildBranchApi.health().then((result) => {
      if (alive) setHealth(result.estado === 'ok' ? 'online' : 'offline')
    }).catch(() => { if (alive) setHealth('offline') })
    return () => { alive = false }
  }, [])

  useEffect(() => {
    if (!supabase) return
    supabase.auth.getSession().then(({ data }) => setSession(data.session))
    const { data: listener } = supabase.auth.onAuthStateChange((_event, currentSession) => setSession(currentSession))
    return () => listener.subscription.unsubscribe()
  }, [supabase])

  useEffect(() => {
    if (!session) {
      setProjects([]); setActiveProject(null); setProposals([]); setClashes([]); setVersions([]); setDataError('')
      return
    }
    let alive = true
    const token = session.access_token
    setLoadingProject(true); setDataError('')
    buildBranchApi.projects(token).then(async (items) => {
      if (!alive) return
      setProjects(items)
      const current = items[0]
      if (!current) {
        setActiveProject(null); setProposals([]); setClashes([]); setVersions([])
        return
      }
      setActiveProject(current)
      const results = await Promise.allSettled([
        buildBranchApi.project(current.id, token),
        buildBranchApi.proposals(current.id, token),
        buildBranchApi.clashes(current.id, token),
        buildBranchApi.versions(current.id, token),
      ])
      if (!alive) return
      const [summary, nextProposals, nextClashes, nextVersions] = results
      if (summary.status === 'fulfilled') setActiveProject(summary.value)
      if (nextProposals.status === 'fulfilled') setProposals(nextProposals.value)
      if (nextClashes.status === 'fulfilled') setClashes(nextClashes.value)
      if (nextVersions.status === 'fulfilled') setVersions(nextVersions.value)
      const failed = results.find((item) => item.status === 'rejected')
      if (failed?.status === 'rejected') setDataError('Algunas secciones no pudieron cargar: ' + (failed.reason instanceof Error ? failed.reason.message : 'error de API'))
    }).catch((error: unknown) => {
      if (alive) setDataError(error instanceof Error ? error.message : 'No se pudieron cargar tus proyectos.')
    }).finally(() => { if (alive) setLoadingProject(false) })
    return () => { alive = false }
  }, [session])

  async function handleSignIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAuthError('')
    if (!supabase || !hasSupabaseConfig()) {
      setAuthError('Configura VITE_SUPABASE_URL y VITE_SUPABASE_PUBLISHABLE_KEY en frontend/.env.local.')
      return
    }
    setAuthBusy(true)
    const { error } = await supabase.auth.signInWithPassword({ email: authEmail, password: authPassword })
    setAuthBusy(false)
    if (error) { setAuthError(error.message); return }
    setShowAuth(false); setAuthPassword('')
  }
  async function handleSignOut() {
    if (supabase) await supabase.auth.signOut()
  }
  async function handleUploadProposal(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setUploadError('')
    if (!session || !activeProject) {
      setUploadError('Inicia sesión y selecciona un proyecto para subir una propuesta.')
      return
    }
    if (!selectedIfc) {
      setUploadError('Selecciona un archivo IFC.')
      return
    }
    setUploadBusy(true)
    try {
      const result = await buildBranchApi.createProposal(activeProject.id, session.access_token, uploadTitle, selectedIfc, uploadMessage)
      const updated = await buildBranchApi.proposals(activeProject.id, session.access_token)
      setProposals(updated)
      setSuccessMessage('Propuesta #' + result.propuesta.numero + ' subida. El backend recibió el IFC para procesarlo.')
      setShowUpload(false)
      setUploadTitle('')
      setUploadMessage('')
      setSelectedIfc(null)
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : 'No se pudo subir el archivo.')
    } finally {
      setUploadBusy(false)
    }
  }
  const isPreview = !session
  const projectName = activeProject?.nombre || 'Edificio Demo'
  const proposalCount = isPreview ? 3 : proposals.length
  const openClashCount = isPreview ? 2 : clashes.filter((item) => item.estado !== 'cerrado').length
  const currentVersion = isPreview ? 3 : versions[0]?.numero
  const visibleProposals = isPreview ? demoProposals : proposals.map((item) => ({
    id: item.id, numero: item.numero, title: item.titulo, discipline: item.disciplina,
    status: item.desactualizada ? 'Base desactualizada' : item.estado,
    color: item.estado === 'aprobada' ? 'green' : item.estado === 'rechazada' ? 'muted' : 'orange',
  }))
  const branches = isPreview ? demoBranches : proposals.map((item) => ({
    name: 'propuesta/' + item.disciplina.toLowerCase().replaceAll(' ', '-'),
    detail: item.titulo, kind: 'branch' as SymbolKey,
    status: item.desactualizada ? 'conflict' : item.estado === 'abierta' ? 'review' : item.estado === 'aprobada' ? 'stable' : 'ready',
  }))
  const activeNav: { key: ViewKey; title: string; icon: LucideIcon }[] = [
    { key: 'workspace', title: 'Espacio de trabajo', icon: Box },
    { key: 'proposals', title: 'Propuestas', icon: GitBranch },
    { key: 'clashes', title: 'Interferencias', icon: AlertTriangle },
    { key: 'history', title: 'Versiones', icon: GitCommitHorizontal },
  ]

  return (
    <div className="app-shell">
      <aside className="rail" aria-label="Navegación principal">
        <a className="brand-mark" href="#workspace" aria-label="BuildBranch"><span className="brand-cube"><i /><i /><i /></span></a>
        <div className="rail-divider" />
        <nav className="rail-links">
          {activeNav.map(({ key, title, icon: Icon }) => (
            <button key={key} className={'rail-button ' + (activeView === key ? 'is-active' : '')} title={title} aria-label={title} onClick={() => setActiveView(key)}>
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
          <div className="project-picker-copy"><span className="eyebrow">PROYECTO BIM</span><strong>{projectName}</strong></div>{session && projects.length > 1 && <span className="project-count">{projects.length}</span>}<ChevronDown size={15} className="muted-icon" />
        </div>
        <div className="sidebar-section-heading">
          <div><span className="eyebrow">CONTROL DE VERSIONES</span><h2>Ramas de trabajo</h2></div>
          <button className="icon-button" aria-label="Buscar ramas"><Search size={16} /></button>
        </div>
        <div className="branch-tree" role="list" aria-label="Variantes del proyecto">
          {branches.length === 0 && !isPreview ? <div className="sidebar-empty">Este proyecto todavía no tiene propuestas.</div> : branches.map((branch, index) => (
            <button className={'branch-row ' + (index === 0 ? 'branch-root' : '')} key={branch.name + index} role="listitem" onClick={() => setActiveView(index === 0 ? 'history' : 'proposals')}>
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
            <button className="mobile-menu icon-button" aria-label="Abrir menú"><Menu size={19} /></button>
            <span>Workspace</span><ChevronRight size={14} /><strong>{projectName}</strong><span className="crumb-divider" />
            <span className="version-chip"><GitCommitHorizontal size={13} />{currentVersion ? 'v' + currentVersion : 'Sin versión base'}</span>
          </div>
          <div className="top-actions">
            {isPreview ? <span className="preview-chip"><span /> VISTA PREVIA</span> : <span className="connected-chip"><Check size={13} /> CONECTADO</span>}
            <button className="icon-button notification-button" aria-label="Avisos"><Bell size={18} /><i /></button>
            {session ? <button className="user-menu" onClick={handleSignOut} title="Cerrar sesión"><span className="user-avatar">{session.user.email?.slice(0, 1).toUpperCase() || 'U'}</span><span className="user-email">{session.user.email}</span><LogOut size={14} /></button>
              : <button className="button button-outline button-small" onClick={() => { setShowAuth(true); setAuthError('') }}>Conectar cuenta</button>}
          </div>
        </header>
        {isPreview && <div className="preview-notice"><span className="preview-notice-icon"><Check size={13} /></span><span><strong>Vista de diseño con datos de ejemplo.</strong> Conecta tu cuenta para cargar proyectos reales.</span><button onClick={() => setShowAuth(true)}>Iniciar sesión <ArrowRight size={13} /></button></div>}
        {dataError && <div className="api-error" role="status"><AlertTriangle size={15} />{dataError}</div>}
        {successMessage && <div className="success-message" role="status"><Check size={15} />{successMessage}<button aria-label="Cerrar aviso" onClick={() => setSuccessMessage('')}><X size={14} /></button></div>}

        <div className="workspace-body">
          <section className="viewer-column">
            <div className="page-heading">
              <div><div className="eyebrow">{activeView === 'workspace' ? 'ESPACIO DE TRABAJO' : activeView === 'proposals' ? 'CONTROL DE CAMBIOS' : activeView === 'clashes' ? 'VALIDACIÓN TÉCNICA' : 'HISTORIAL DEL MODELO'}</div>
                <h1>{activeView === 'workspace' ? 'Modelo y propuestas' : activeView === 'proposals' ? 'Propuestas de cambio' : activeView === 'clashes' ? 'Interferencias detectadas' : 'Versiones del proyecto'}</h1></div>
              <div className="heading-actions"><button className="button button-outline"><UsersRound size={16} /> Equipo</button><button className="button button-primary" onClick={() => session ? setShowUpload(true) : setShowAuth(true)}><Plus size={16} /> Subir propuesta</button></div>
            </div>
            {loadingProject && <div className="loading-strip"><Activity size={15} /> Cargando datos del proyecto…</div>}

            <div className="viewer-card">
              <div className="viewer-topline">
                <div className="viewer-label"><span className="viewer-live-dot" /> VISOR IFC <span className="viewer-label-separator">/</span> {viewerMode === 'diferencias' ? 'DIFERENCIAS' : 'MODELO BASE'}</div>
                <div className="viewer-tools"><div className="segmented-control"><button className={viewerMode === 'modelo' ? 'selected' : ''} onClick={() => setViewerMode('modelo')}>Modelo</button><button className={viewerMode === 'diferencias' ? 'selected' : ''} onClick={() => setViewerMode('diferencias')}>Cambios</button></div><button className="icon-button" aria-label="Ajustes del visor"><Settings2 size={16} /></button></div>
              </div>
              <div className="viewer-stage">
                <div className="viewer-grid" />
                <div className="model-caption"><span>MODELO DE COORDINACIÓN</span><strong>{projectName}</strong></div>
                <div className="model-status"><StatusDot status="conflict" /> {isPreview ? '3 propuestas · 2 interferencias' : proposalCount + ' propuestas · ' + openClashCount + ' interferencias'}</div>
                {!isPreview && <div className="model-empty-state"><Box size={26} /><strong>El modelo real aún no se puede visualizar</strong><span>La API permite subir el IFC; el motor que genera geometría todavía está en construcción.</span></div>}
                <div className="floor-control"><button className="icon-button" aria-label="Piso anterior" onClick={() => setSelectedFloor(selectedFloor === 'Nivel 02' ? 'Nivel 01' : 'Nivel 02')}><ChevronDown size={15} className="floor-up" /></button><div><span className="eyebrow">NIVEL ACTIVO</span><strong>{selectedFloor}</strong></div><button className="icon-button" aria-label="Siguiente piso" onClick={() => setSelectedFloor(selectedFloor === 'Nivel 02' ? 'Nivel 03' : 'Nivel 02')}><ChevronDown size={15} /></button></div>
                <svg className="bim-model" viewBox="0 0 900 620" role="img" aria-label="Vista axonométrica de edificio BIM con cambios resaltados">
                  <defs><linearGradient id="floorFill" x1="0" y1="0" x2=".9" y2="1"><stop offset="0" stopColor="#293542" stopOpacity=".55" /><stop offset="1" stopColor="#17212a" stopOpacity=".26" /></linearGradient><filter id="orangeGlow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter></defs>
                  <g fill="none" stroke="#82909b" strokeOpacity=".42" strokeWidth="1.4">
                    <path d="M184 150 500 48 716 137 397 246Z" /><path d="M184 150v298l213 119V246M397 246v321M716 137v302L397 567M184 448l318-105 214 96" />
                    <path d="M184 249 397 365 716 265M184 349l213 116 319-105" /><path d="M245 130v300M306 109v307M368 89v305M430 70v305M492 52v302" />
                    <path d="M237 130 237 431M554 76v301M607 105v300M660 134v300M214 164 426 278v296M273 145l212 115M332 126l212 115M391 107l212 115M450 88l212 115" />
                    <path d="M237 180 554 76M291 209 607 105M346 238 660 134M246 481 564 374M308 515 625 410M369 550 684 445" />
                    <path d="M244 180v299M307 201v313M370 222v305M433 235v312M496 214v330M558 192v309M620 170v296M244 281 558 179M244 380 558 276M307 317 620 214M369 351 684 246" />
                  </g>
                  <g fill="url(#floorFill)" stroke="#a6b1ba" strokeOpacity=".55" strokeWidth="1.3"><path d="M184 249 500 145 716 234 397 343Z" /><path d="M184 349 500 245 716 334 397 443Z" /><path d="M184 448 500 343 716 439 397 549Z" /></g>
                  <g fill="none" stroke="#70808c" strokeOpacity=".55" strokeWidth="3"><path d="M244 180v299M307 201v313M370 222v305M433 235v312M496 214v330M558 192v309M620 170v296M244 281 558 179M244 380 558 276M307 317 620 214M369 351 684 246" /></g>
                  {viewerMode === 'diferencias' && <g fill="none" stroke="#f59a45" strokeWidth="5" strokeLinejoin="round" filter="url(#orangeGlow)"><path d="M370 222v105l63 35V258l63-20" /><path d="M433 362v-46l63-21v83" /><path d="M308 416 371 438v-86" strokeWidth="7" /><path d="M496 294 559 273" strokeWidth="7" /></g>}
                  <g transform="translate(494 243)"><path d="M0 0c-10 0-18 8-18 18 0 14 18 34 18 34s18-20 18-34C18 8 10 0 0 0Z" fill="#f59a45" stroke="#ffd09e" strokeWidth="2" /><circle cy="18" r="5" fill="#402515" /></g>
                  <g transform="translate(371 350)"><path d="M0 0c-10 0-18 8-18 18 0 14 18 34 18 34s18-20 18-34C18 8 10 0 0 0Z" fill="#f59a45" stroke="#ffd09e" strokeWidth="2" /><circle cy="18" r="5" fill="#402515" /></g>
                  <g transform="translate(558 294)"><path d="M0 0c-10 0-18 8-18 18 0 14 18 34 18 34s18-20 18-34C18 8 10 0 0 0Z" fill="#e46748" stroke="#ffc0a6" strokeWidth="2" /><circle cy="18" r="5" fill="#402515" /></g>
                </svg>
                <div className="annotation annotation-one"><span className="annotation-pin">01</span><span>Recorrido de tubería</span><i /></div>
                <div className="annotation annotation-two"><span className="annotation-pin warning">02</span><span>Interferencia en V-12</span><i /></div>
                <div className="axis-cube"><span>TOP</span><b>X</b><i>Y</i></div>
                <div className="viewer-legend"><span><i className="legend-line base" /> Modelo base</span><span><i className="legend-line change" /> Cambio propuesto</span><span><i className="legend-pin" /> Interferencia</span></div>
                <div className="viewer-controls"><button className="viewer-control-button" aria-label="Buscar elemento"><span className="control-cross">⌖</span></button><button className="viewer-control-button active" aria-label="Capas"><Layers size={16} /></button><button className="viewer-control-button" aria-label="Elementos"><Box size={16} /></button><span className="control-divider" /><button className="viewer-control-button" aria-label="Subir piso" onClick={() => setSelectedFloor('Nivel 03')}><ArrowDown className="arrow-up" size={16} /></button><button className="viewer-control-button" aria-label="Bajar piso" onClick={() => setSelectedFloor('Nivel 01')}><ArrowDown size={16} /></button></div>
                <div className="viewer-scale"><span>0</span><i /><span>5 m</span></div>
              </div>
              <div className="viewer-bottomline"><div className="model-info"><span className="file-pill"><FileText size={14} /> IFC 4</span><span>Modelo federado</span><span className="info-divider" /><span>Actualizado hace 18 min</span></div><button className="text-button" onClick={() => setActiveView('history')}>Ver historial del modelo <ArrowRight size={14} /></button></div>
            </div>

        <div className="bottom-grid">
              <section className="summary-card">
                <div className="section-title-row"><div><span className="eyebrow">ACTIVIDAD RECIENTE</span><h2>Últimos movimientos</h2></div><button className="text-button" onClick={() => setActiveView('history')}>Ver historial <ArrowRight size={14} /></button></div>
                <div className="activity-list"><div className="activity-item"><span className="activity-icon orange"><GitPullRequest size={16} /></span><div><strong>Instalaciones subió una propuesta</strong><span>Recorrido sanitario en nivel 02</span></div><time>hace 12 min</time></div><div className="activity-item"><span className="activity-icon blue"><GitCommitHorizontal size={16} /></span><div><strong>Se creó un nuevo hito de revisión</strong><span>Versión principal v{currentVersion || 1}</span></div><time>hace 1 h</time></div></div>
              </section>
              <section className="summary-card">
                <div className="section-title-row"><div><span className="eyebrow">EQUIPO DEL PROYECTO</span><h2>Disciplinas activas</h2></div><button className="icon-button" aria-label="Ver equipo"><UsersRound size={17} /></button></div>
                <div className="discipline-list"><span className="discipline-chip"><i className="discipline-dot architecture" /> Arquitectura <b>03</b></span><span className="discipline-chip"><i className="discipline-dot structure" /> Estructuras <b>02</b></span><span className="discipline-chip"><i className="discipline-dot installs" /> Instalaciones <b>04</b></span></div>
              </section>
            </div>
          </section>

          <aside className="inspector">
            <div className="inspector-header"><div><span className="eyebrow">REVISIÓN ACTIVA</span><h2>Propuestas y validación</h2></div><button className="icon-button" aria-label="Más opciones de revisión"><MoreHorizontal size={17} /></button></div>
            <div className="inspector-summary"><div className="summary-count"><span className="count-icon proposal"><GitPullRequest size={16} /></span><div><strong>{proposalCount}</strong><span>propuestas abiertas</span></div></div><div className="summary-count"><span className="count-icon conflict"><AlertTriangle size={16} /></span><div><strong>{openClashCount}</strong><span>interferencias</span></div></div></div>
            <div className="inspector-section">
              <div className="section-title-row compact"><div><span className="eyebrow">CAMBIOS PROPUESTOS</span></div><button className="icon-button small" aria-label="Filtrar propuestas"><ArrowDown size={14} /></button></div>
              <div className="proposal-list">{visibleProposals.slice(0, 3).map((item) => <button className="proposal-row" key={item.id} onClick={() => setActiveView('proposals')}><div className={'proposal-mark ' + item.color}><GitBranch size={16} /></div><div className="proposal-copy"><strong>{item.title}</strong><span>{item.discipline} <i /> #{item.numero}</span></div><span className={'proposal-state ' + item.color}>{item.status}</span></button>)}{!isPreview && visibleProposals.length === 0 && <p className="empty-note">Todavía no hay propuestas para revisar.</p>}</div>
              <button className="full-width-button" onClick={() => setActiveView('proposals')}>Ver todas las propuestas <ArrowRight size={14} /></button>
            </div>
            <div className="inspector-section conflict-section">
              <div className="section-title-row compact"><div><span className="eyebrow">INDICADORES DE VALIDACIÓN</span><h3>Interferencias detectadas</h3></div><span className="warning-count">{openClashCount} abiertas</span></div>
              <div className="validation-meters"><div className="meter"><div className="meter-ring meter-orange"><span>02</span></div><span>Choques</span></div><div className="meter"><div className="meter-ring meter-cyan"><span>04</span></div><span>Revisar</span></div><div className="meter"><div className="meter-ring meter-green"><span>08</span></div><span>Coinciden</span></div></div>
              <div className="conflict-row"><span className="conflict-severity" /><div><strong>{isPreview ? 'V-12 · Cruce de disciplinas' : clashes[0]?.global_id || 'Sin elemento seleccionado'}</strong><span>{isPreview ? 'Estructuras ↔ Instalaciones' : clashes[0]?.regla || 'No hay interferencias abiertas'}</span></div><ChevronRight size={16} /></div>
              <button className="full-width-button" onClick={() => setActiveView('clashes')}>Abrir centro de interferencias <ArrowRight size={14} /></button>
            </div>
            <div className="assistant-section">
              <div className="assistant-heading"><div className="assistant-avatar"><MessageCircle size={16} /></div><div><strong>Asistente BIM</strong><span>Lectura de cambios del proyecto</span></div><button className="icon-button small" aria-label={assistantOpen ? 'Contraer asistente' : 'Expandir asistente'} onClick={() => setAssistantOpen(!assistantOpen)}><ChevronDown size={15} className={assistantOpen ? '' : 'rotate'} /></button></div>
              {assistantOpen && <><div className="assistant-status"><StatusDot status="review" /> Panel preparado · conexión pendiente en la API</div><div className="assistant-message"><span className="assistant-message-icon"><Activity size={14} /></span><p>Cuando se active, podré explicar qué elementos cambiaron y por qué una propuesta entra en conflicto con otra.</p></div><form className="assistant-input" onSubmit={(event) => event.preventDefault()}><input disabled placeholder="Pregunta por un cambio o interferencia" aria-label="Pregunta al asistente" /><button type="submit" disabled aria-label="Enviar pregunta"><Send size={15} /></button></form><span className="assistant-footnote">El asistente no toma decisiones por el coordinador.</span></>}
            </div>
          </aside>
        </div>
      </main>

      {showUpload && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowUpload(false) }}>
        <form className="auth-modal upload-modal" onSubmit={handleUploadProposal}>
          <div className="auth-modal-header"><div className="auth-mark"><GitPullRequest size={17} /></div><button type="button" className="icon-button" aria-label="Cerrar" onClick={() => setShowUpload(false)}><X size={18} /></button></div>
          <span className="eyebrow">NUEVA PROPUESTA</span><h2>Sube un cambio IFC</h2>
          <p>El archivo se comparará con la versión principal y quedará asociado a tu disciplina.</p>
          <label>Título de la propuesta<input value={uploadTitle} onChange={(event) => setUploadTitle(event.target.value)} placeholder="Ej. Reubicar bajante sanitaria" maxLength={200} required /></label>
          <label>Archivo IFC<input type="file" accept=".ifc,application/ifc" onChange={(event) => setSelectedIfc(event.target.files?.[0] || null)} required /></label>
          <label>Descripción del cambio<input value={uploadMessage} onChange={(event) => setUploadMessage(event.target.value)} placeholder="Qué cambia y por qué" maxLength={2000} /></label>
          {uploadError && <div className="auth-error" role="alert"><AlertTriangle size={15} />{uploadError}</div>}
          <button className="button button-primary auth-submit" type="submit" disabled={uploadBusy}>{uploadBusy ? 'Subiendo IFC…' : 'Crear propuesta'} <ArrowRight size={15} /></button>
        </form>
      </div>}
      {showAuth && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowAuth(false) }}>
        <form className="auth-modal" onSubmit={handleSignIn}>
          <div className="auth-modal-header"><div className="auth-mark"><span className="brand-cube brand-cube-small"><i /><i /><i /></span></div><button type="button" className="icon-button" aria-label="Cerrar" onClick={() => setShowAuth(false)}><X size={18} /></button></div>
          <span className="eyebrow">BUILDBRANCH WORKSPACE</span><h2>Conecta tu cuenta</h2><p>Inicia sesión para cargar proyectos, propuestas e interferencias desde la API.</p>
          <label>Correo electrónico<input type="email" autoComplete="email" value={authEmail} onChange={(event) => setAuthEmail(event.target.value)} placeholder="nombre@empresa.com" required /></label>
          <label>Contraseña<input type="password" autoComplete="current-password" value={authPassword} onChange={(event) => setAuthPassword(event.target.value)} placeholder="Tu contraseña" required /></label>
          {authError && <div className="auth-error" role="alert"><AlertTriangle size={15} />{authError}</div>}
          <button className="button button-primary auth-submit" type="submit" disabled={authBusy}>{authBusy ? 'Conectando…' : 'Iniciar sesión'} <ArrowRight size={15} /></button>
          {!hasSupabaseConfig() && <span className="auth-hint">Falta configurar las variables públicas de Supabase en .env.local.</span>}
        </form>
      </div>}
    </div>
  )
}
export default App

