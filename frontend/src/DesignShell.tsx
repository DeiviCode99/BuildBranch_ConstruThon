import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowRight, Bell, Building2, Check, MessageCircle, Plus, Search, Send, X } from 'lucide-react'
import {
  buildBranchApi, type AssistantMessage, type AssistantReference, type Notice, type Project,
  type ProjectMember,
} from './lib/api'
import { getSupabaseClient } from './lib/supabase'

const dateFormat = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium' })

export function Brand() {
  return <span className="brand">
    <span className="brand-icon">
      <svg width="24" height="24" viewBox="0 0 32 32" fill="none" aria-hidden="true">
        <path d="M8 6V26" stroke="#780026" strokeWidth="2.75" strokeLinecap="round" />
        <path d="M8 16H16C19.3 16 22 13.3 22 10V9" stroke="#006A63" strokeWidth="2.75" strokeLinecap="round" />
        <path d="M8 21H17C20.3 21 23 23.7 23 27" stroke="#9F1239" strokeWidth="2.25" strokeLinecap="round" strokeDasharray="2 3" />
        <circle cx="8" cy="6" r="3" fill="#780026" /><circle cx="8" cy="26" r="3" fill="#780026" />
        <circle cx="22" cy="8" r="3.2" fill="#006A63" />
      </svg>
    </span>
    BuildBranch
  </span>
}

export function Atmosphere({ animated = false }: { animated?: boolean }) {
  return <div className={animated ? 'atmosphere atmosphere-motion' : 'atmosphere'} aria-hidden="true">
    <span /><span /><span />
  </div>
}

export function roleName(role: string | undefined) {
  if (role === 'coordinador') return 'Coordinador BIM'
  return role ? role.charAt(0).toUpperCase() + role.slice(1) : 'Miembro'
}

export function ProjectsHome({ projects, loading, error, openProject, createProject }: {
  projects: Project[]; loading: boolean; error: string | undefined
  openProject: (id: string) => void; createProject: () => void
}) {
  const [query, setQuery] = useState('')
  const fold = (text: string) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  const search = fold(query.trim())
  const filtered = projects.filter((project) =>
    fold([project.nombre, project.mi_disciplina, project.descripcion].join(' ')).includes(search))

  return <main className="projects-home">
    <section className="page-intro">
      <div><h1>Mis proyectos</h1><p>Selecciona un proyecto para revisar sus propuestas, choques y versiones.</p></div>
      <label className="search-field"><Search size={19} aria-hidden="true" />
        <input type="search" aria-label="Buscar proyecto o disciplina" placeholder="Buscar proyecto o disciplina…" value={query} onChange={(event) => setQuery(event.target.value)} />
      </label>
    </section>
    {loading ? <p className="glass empty-surface" role="status">Cargando proyectos…</p>
      : !error && !filtered.length ? <div className="glass empty-surface">
        <p>{projects.length ? 'No hay proyectos que coincidan con la búsqueda.' : 'Todavía no tienes proyectos.'}</p>
        {!projects.length && <button className="button button-primary" onClick={createProject}><Plus size={17} /> Crear proyecto</button>}
      </div> : <section className="project-grid" aria-label="Proyectos">
        {filtered.map((project) => <article className="glass project-card" key={project.id}>
          <header>
            <span className="tile-icon"><Building2 size={24} aria-hidden="true" /></span>
            <div><h2>{project.nombre}</h2>
              <p className="mono">{project.version_principal_id ? 'Versión principal registrada' : 'Sin versión principal'}</p>
            </div>
            <span className="pill">{roleName(project.mi_rol)}</span>
          </header>
          {project.descripcion && <p>{project.descripcion}</p>}
          {project.mi_disciplina && <p className="mono">Disciplina · {project.mi_disciplina}</p>}
          <footer>
            {project.creado_en && <time dateTime={project.creado_en}>Creado {dateFormat.format(new Date(project.creado_en))}</time>}
            <button className="button button-primary" onClick={() => openProject(project.id)}>Abrir proyecto <ArrowRight size={17} /></button>
          </footer>
        </article>)}
      </section>}
  </main>
}

export function ProjectMembers({ projectId, token }: { projectId: string; token: string }) {
  const [members, setMembers] = useState<ProjectMember[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    buildBranchApi.members(projectId, token, controller.signal).then(setMembers).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'No se pudo cargar el equipo.')
    })
    return () => controller.abort()
  }, [projectId, token])
  if (error) return <p role="alert">{error}</p>
  if (!members) return <p role="status">Cargando equipo…</p>
  return <ul className="member-list">{members.map((member) => <li key={member.usuario_id}>
    <div><strong>{member.nombre}</strong><p>{member.disciplina}{member.empresa && ` · ${member.empresa}`}</p></div>
    <span className="pill">{roleName(member.rol)}</span>
  </li>)}</ul>
}

const activityLabels: Record<string, string> = {
  crear_proyecto: 'Proyecto creado',
  editar_proyecto: 'Configuración actualizada',
  subir_version_inicial: 'Versión inicial registrada',
  crear_propuesta: 'Propuesta registrada',
  subir_revision: 'Revisión registrada',
  aprobar_propuesta: 'Propuesta aprobada',
}

export function ProjectActivity({ projectId, compact = false }: { projectId: string; compact?: boolean }) {
  const [items, setItems] = useState<{ id: number; accion: string; fecha: string }[] | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    const client = getSupabaseClient()
    if (!client) return
    const controller = new AbortController()
    void client.from('actividad').select('id,accion,fecha').eq('proyecto_id', projectId)
      .order('fecha', { ascending: false }).limit(compact ? 3 : 50)
      .abortSignal(controller.signal).then(({ data, error: reason }) => {
        if (controller.signal.aborted) return
        if (reason) setError(true)
        else setItems(data)
      })
    return () => controller.abort()
  }, [projectId, compact])
  if (error) return <p role="alert">No se pudo consultar la actividad del proyecto.</p>
  if (!items) return <p role="status">Cargando actividad…</p>
  if (!items.length) return <p className="records-empty">No hay movimientos registrados.</p>
  return <ul className="member-list">{items.map((item) => <li key={item.id}>
    <strong>{activityLabels[item.accion] ?? item.accion.replaceAll('_', ' ')}</strong>
    <time dateTime={item.fecha}>{dateFormat.format(new Date(item.fecha))}</time>
  </li>)}</ul>
}

export function ProjectSettings({ project, token, onSaved, onDeleted }: {
  project: Project; token: string; onSaved: (project: Project) => void
  onDeleted: (pendingFiles: number) => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [confirmation, setConfirmation] = useState('')
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const values = new FormData(event.currentTarget)
    const name = String(values.get('nombre') ?? '').trim()
    const description = String(values.get('descripcion') ?? '').trim()
    if (!name) {
      setError('Escribe el nombre del proyecto.')
      return
    }
    setBusy(true)
    setError('')
    try { onSaved(await buildBranchApi.updateProject(project.id, token, name, description)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo guardar el proyecto.') }
    finally { setBusy(false) }
  }
  async function remove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || confirmation !== project.nombre) return
    setBusy(true)
    setError('')
    try {
      const result = await buildBranchApi.deleteProject(project.id, token)
      onDeleted(result.archivos_pendientes)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo eliminar el proyecto.')
    } finally {
      setBusy(false)
    }
  }
  return <>
    <form className="project-settings" onSubmit={save}>
    <label>Nombre del proyecto<input name="nombre" defaultValue={project.nombre} maxLength={120} required /></label>
    <label>Descripción<textarea name="descripcion" defaultValue={project.descripcion ?? ''} maxLength={2000} rows={4} /></label>
    <button className="button button-primary" disabled={busy}>{busy ? 'Guardando…' : 'Guardar cambios'}</button>
    </form>
    <section className="record-card project-settings" aria-label="Eliminar proyecto">
      <h2>Eliminar proyecto</h2>
      <p>El borrado es definitivo e incluye las propuestas, las versiones y el historial.</p>
      {confirming ? <form className="project-settings" onSubmit={remove}>
        <label>Escribe «{project.nombre}» para confirmar
          <input value={confirmation} onChange={(event) => setConfirmation(event.target.value)} autoFocus />
        </label>
        <div className="record-links">
          <button type="button" className="button button-outline" disabled={busy} onClick={() => {
            setConfirmation('')
            setConfirming(false)
            setError('')
          }}>Cancelar</button>
          <button className="button button-primary" disabled={busy || confirmation !== project.nombre}>
            {busy ? 'Eliminando…' : 'Eliminar definitivamente'}
          </button>
        </div>
      </form> : <button className="button button-outline" disabled={busy} onClick={() => {
        setError('')
        setConfirming(true)
      }}>Eliminar proyecto</button>}
    </section>
    {error && <p className="form-error" role="alert">{error}</p>}
  </>
}

export function Notices({ token }: { token: string }) {
  const [open, setOpen] = useState(false)
  const [items, setItems] = useState<Notice[] | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function toggle() {
    setOpen(!open)
    if (open) return
    setError('')
    setItems(null)
    try { setItems(await buildBranchApi.notices(token)) }
    catch { setError('No se pudieron cargar los avisos.') }
  }

  async function markRead() {
    const ids = items?.filter((item) => !item.leido).map((item) => item.id)
    if (!ids?.length || busy) return
    setBusy(true)
    setError('')
    try {
      await buildBranchApi.markNoticesRead(token, ids)
      setItems((current) => current?.map((item) => ids.includes(item.id) ? { ...item, leido: true } : item) ?? null)
    } catch { setError('No se pudieron marcar los avisos.') }
    finally { setBusy(false) }
  }

  return <div className="notices">
    <button className="button button-icon" aria-label="Avisos" aria-expanded={open} onClick={toggle}><Bell size={20} /></button>
    {open && <section className="glass notices-panel" aria-label="Avisos">
      <header><h2>Avisos</h2><button className="button button-icon" aria-label="Cerrar avisos" onClick={() => setOpen(false)}><X size={18} /></button></header>
      {error && <p role="alert">{error}</p>}
      {!error && !items && <p role="status">Cargando avisos…</p>}
      {items?.length === 0 && <p>Todavía no tienes avisos.</p>}
      {items?.some((item) => !item.leido) && <button className="button button-outline" disabled={busy} onClick={markRead}><Check size={16} /> Marcar como leídos</button>}
      <ul>{items?.map((item) => <li key={item.id}><strong>{item.titulo}</strong>
        {!item.leido && <span className="pill">Nuevo</span>}
        {item.texto && <p>{item.texto}</p>}
      </li>)}</ul>
    </section>}
  </div>
}

function MessageText({ text }: { text: string }) {
  return <p>{text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g).map((part, index) =>
    part.startsWith('**') && part.endsWith('**') ? <strong key={index}>{part.slice(2, -2)}</strong>
      : part.startsWith('`') && part.endsWith('`') ? <code key={index}>{part.slice(1, -1)}</code>
        : part)}</p>
}

export function Assistant({ projectId, token, openReference }: {
  projectId: string; token: string; openReference: (reference: AssistantReference) => void
}) {
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState<AssistantMessage[]>([])
  const [draft, setDraft] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const log = useRef<HTMLDivElement>(null)
  const request = useRef<AbortController>(null)

  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    buildBranchApi.assistantHistory(projectId, token, controller.signal).then((history) => {
      if (!controller.signal.aborted) setMessages(history)
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'No se pudo cargar el historial.')
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [open, projectId, token, attempt])
  useEffect(() => () => request.current?.abort(), [])
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight }, [messages, open])

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const question = draft.trim()
    if (!question || sending || loading) return
    const controller = new AbortController()
    request.current = controller
    setSending(true)
    setError('')
    try {
      const result = await buildBranchApi.askAssistant(projectId, token, question, controller.signal)
      setMessages((current) => [...current,
        { id: crypto.randomUUID(), rol: 'usuario', texto: question, referencias: [] },
        { id: crypto.randomUUID(), rol: 'asistente', texto: result.respuesta, referencias: result.referencias },
      ])
      setDraft('')
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'No se pudo enviar el mensaje.')
    } finally { if (!controller.signal.aborted) setSending(false) }
  }

  return <div className="assistant-dock">
    {open && <section className="glass assistant-drawer" aria-label="Asistente BuildBranch">
      <header><div className="brand"><span className="tile-icon teal"><MessageCircle size={20} /></span><h2>Asistente BuildBranch</h2></div>
        <button className="button button-icon" aria-label="Cerrar asistente" disabled={sending} onClick={() => setOpen(false)}><X size={20} /></button>
      </header>
      <div className="assistant-log" role="log" ref={log}>
        {loading && <p role="status">Cargando conversación…</p>}
        {!loading && !error && !messages.length && <p>Pregunta por una propuesta, un choque o una versión del proyecto.</p>}
        {messages.map((message) => <article className={`message message-${message.rol}`} key={message.id}>
          <strong>{message.rol === 'usuario' ? 'Tú' : 'Asistente'}</strong>
          <MessageText text={message.texto} />
          {message.referencias.map((reference) => <button type="button" className="reference" key={reference.id} onClick={() => {
            openReference(reference)
            setOpen(false)
          }}>{reference.titulo} <ArrowRight size={14} /></button>)}
        </article>)}
      </div>
      {error && <p className="form-error" role="alert">{error}
        <button className="button button-outline" onClick={() => { setLoading(true); setError(''); setAttempt((value) => value + 1) }}>Recargar historial</button>
      </p>}
      <form onSubmit={send}><label>Mensaje<textarea value={draft} onChange={(event) => setDraft(event.target.value)} maxLength={4000} rows={2} /></label>
        <button className="button button-primary" aria-label="Enviar mensaje" disabled={sending || loading || !draft.trim()}><Send size={18} /></button>
      </form>
      {sending && <p role="status">El asistente está respondiendo…</p>}
    </section>}
    {!open && <button className="button button-primary assistant-launch" onClick={() => { setLoading(true); setError(''); setOpen(true) }}><MessageCircle size={21} /> Asistente IA</button>}
  </div>
}
