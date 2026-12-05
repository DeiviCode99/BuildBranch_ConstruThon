import { useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, Download, GitCommitHorizontal } from 'lucide-react'
import {
  buildBranchApi, type Clash, type EstadoFusion, type ProjectVersion, type Proposal, type ProposalDetail,
} from './lib/api'
import { Comparacion } from './Comparacion'
import { Conflictos } from './Conflictos'

export function DownloadMainVersion({ projectId, token }: { projectId: string; token: string }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function download() {
    setBusy(true)
    setError('')
    try {
      const project = await buildBranchApi.project(projectId, token)
      const versions = await buildBranchApi.versions(projectId, token)
      const current = versions.find((version) => version.id === project.version_principal_id)
      if (!current) throw new Error('El proyecto no tiene una versión principal disponible.')

      const model = await buildBranchApi.revisionModel(current.revision_id, token)
      const url = new URL(model.ifc_url)
      const name = project.nombre.replace(/[^\p{L}\p{N}_-]+/gu, '-').replace(/^-+|-+$/g, '') || 'proyecto'
      url.searchParams.set('download', `${name}-v${current.numero}.ifc`)
      const link = document.createElement('a')
      link.href = url.href
      link.referrerPolicy = 'no-referrer'
      document.body.append(link)
      link.click()
      link.remove()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo iniciar la descarga del IFC.')
    } finally {
      setBusy(false)
    }
  }

  return <div>
    <button className="button button-outline" disabled={busy} onClick={() => void download()}>
      <Download size={17} /> {busy ? 'Preparando descarga…' : 'Descargar última versión IFC'}
    </button>
    {error && <p className="form-error" role="alert">{error}</p>}
  </div>
}

const dateFormat = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'short' })
const labels: Record<string, string> = {
  abierta: 'Abierta', ajustes: 'Requiere ajustes', aprobada: 'Aprobada', rechazada: 'Rechazada',
  procesando: 'En procesamiento', lista: 'Lista', error: 'Error de procesamiento',
  abierto: 'Abierta', por_ajustar: 'Por ajustar', cerrado: 'Cerrada',
  baja: 'Baja', media: 'Media', alta: 'Alta',
  agregado: 'Agregado', modificado: 'Modificado', eliminado: 'Eliminado',
  aprobacion: 'Aprobación', rechazo: 'Rechazo', mismo_elemento: 'Conflicto potencial: mismo objeto',
  eliminado_modificado: 'Conflicto potencial: eliminado contra modificado',
  interferencia_entre_propuestas: 'Conflicto potencial: colisión entre propuestas',
  interferencia: 'Interferencia con la versión base',
}

function label(value: string) {
  return labels[value] ?? value.replaceAll('_', ' ')
}

function Badge({ value }: { value: string }) {
  return <span className="record-badge" data-status={value}>{label(value)}</span>
}

function asFields(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown> : {}
}

const changeFields = [
  ['nombre', 'Nombre'], ['nivel', 'Nivel'], ['material', 'Material'],
  ['posicion', 'Posición del centro'], ['dimensiones', 'Dimensiones'],
] as const

const lengthFormat = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 3 })

function readableValue(value: unknown): string {
  if (typeof value === 'string') return value.trim()
  if (Array.isArray(value) && value.length === 3 && value.every((item) => typeof item === 'number')) {
    return value.map((item, index) => `${['X', 'Y', 'Z'][index]} ${lengthFormat.format(item)} m`).join(' · ')
  }
  return ''
}

function Properties({ entries, empty }: { entries: [string, string][]; empty: string }) {
  if (!entries.length) return <p className="record-muted">{empty}</p>
  return <dl className="record-properties">
    {entries.map(([name, value]) => <div key={name}>
      <dt>{name}</dt>
      <dd>{value || 'Sin dato'}</dd>
    </div>)}
  </dl>
}

function ChangeCard({ change }: { change: ProposalDetail['cambios'][number] }) {
  const before = asFields(change.propiedades.antes)
  const after = asFields(change.propiedades.despues)
  const name = readableValue(after.nombre) || readableValue(before.nombre) || 'Elemento del modelo'
  const fields = changeFields.map(([key, title]) => ({
    title, before: readableValue(before[key]), after: readableValue(after[key]),
  })).filter((field) => field.before !== field.after)

  return <article className="record-card">
    <div className="record-heading"><h4>{name}</h4><Badge value={change.tipo} /></div>
    {fields.length > 0 ? <div className="record-comparison">
      <div><h5>Antes</h5><Properties entries={change.tipo === 'agregado' ? [] : fields.map((field) => [field.title, field.before])}
        empty="El elemento aún no existía." /></div>
      <div><h5>Después</h5><Properties entries={change.tipo === 'eliminado' ? [] : fields.map((field) => [field.title, field.after])}
        empty="El elemento se eliminó de esta revisión." /></div>
    </div> : change.tipo === 'modificado' &&
      <p className="record-muted">El análisis detectó cambios en otros datos del modelo.</p>}
  </article>
}

function ClashCard({ clash, openProposal }: { clash: Clash; openProposal: (id: string) => void }) {
  const name = typeof clash.propiedades.elemento === 'string'
    ? clash.propiedades.elemento : clash.global_id
  return <article className="record-card">
    <div className="record-heading">
      <div><h3>{name}</h3><p className="record-muted">{label(clash.regla)}</p></div>
      <div className="record-badges"><Badge value={clash.estado} /><Badge value={clash.severidad} /></div>
    </div>
    <p>Severidad {label(clash.severidad).toLowerCase()} · {dateFormat.format(new Date(clash.creado_en))}</p>
    {clash.explicacion && <p>{clash.explicacion}</p>}
    <div className="record-links">
      {[clash.revision_a_detalle, clash.revision_b_detalle].map((revision, index) => {
        const proposal = revision?.propuesta
        return proposal && <button key={index} type="button" className="button button-outline"
          onClick={() => openProposal(proposal.id)}>
          #{proposal.numero} {proposal.titulo} · Rev. {revision.numero} <ArrowRight size={16} />
        </button>
      })}
    </div>
  </article>
}

export function ClashesView({ clashes, openProposal }: {
  clashes: Clash[]; openProposal: (id: string) => void
}) {
  return <ClashGroups clashes={clashes} openProposal={openProposal} />
}

/** Separa lo que puede impedir juntar dos propuestas de lo que es solo una observación de diseño. */
function ClashGroups({ clashes, openProposal }: { clashes: Clash[]; openProposal: (id: string) => void }) {
  const groups = [
    { title: 'Conflictos potenciales entre propuestas', items: clashes.filter((item) => item.regla !== 'interferencia'),
      help: 'Todavía no bloquean. Se vuelven conflictos cuando se aprueba una de las dos.', empty: 'No hay conflictos potenciales.' },
    { title: 'Interferencias', items: clashes.filter((item) => item.regla === 'interferencia'),
      help: 'Observaciones de diseño contra el modelo base. No son conflictos ni bloquean.', empty: 'No hay interferencias.' },
  ]
  return <div className="records-list">{groups.map((group) => <div key={group.title} className="records-list">
    <div><h3>{group.title} · {group.items.length}</h3><p className="record-muted">{group.help}</p></div>
    {group.items.length ? group.items.map((clash) => <ClashCard key={clash.id} clash={clash} openProposal={openProposal} />)
      : <p className="records-empty">{group.empty}</p>}
  </div>)}</div>
}

export function VersionsView({ versions, mainVersionId }: {
  versions: ProjectVersion[]; mainVersionId?: string | null
}) {
  if (!versions.length) return <p className="records-empty">Este proyecto todavía no tiene versiones publicadas.</p>
  return <div className="records-list">
    {versions.map((version) => <article className="record-card" key={version.id}>
      <div className="record-heading">
        <h3><GitCommitHorizontal size={20} aria-hidden="true" /> Versión {version.numero}</h3>
        {version.id === mainVersionId && <span className="record-badge" data-status="lista">Versión principal</span>}
      </div>
      <p className="record-muted">{dateFormat.format(new Date(version.aprobada_en))}</p>
    </article>)}
  </div>
}

export function ProposalsView({ proposals, openProposal }: {
  proposals: Proposal[]; openProposal: (id: string) => void
}) {
  if (!proposals.length) return <p className="records-empty">Este proyecto todavía no tiene propuestas.</p>
  return <ul className="records-list">
    {proposals.map((proposal) => <li key={proposal.id}>
      <button className="record-card record-button" onClick={() => openProposal(proposal.id)}>
        <span>
          <strong>#{proposal.numero} · {proposal.titulo}</strong>
          <span className="record-muted">{label(proposal.disciplina)}</span>
        </span>
        <span className="record-badges">
          {proposal.desactualizada && ['abierta', 'ajustes'].includes(proposal.estado)
            && <span className="record-badge">La principal avanzó</span>}
          <Badge value={proposal.estado} /><ArrowRight size={19} />
        </span>
      </button>
    </li>)}
  </ul>
}

export function ProposalView({ proposalId, token, versions, clashes, goBack, openProposal,
  accountId, role, archived, mainVersionId, onChanged }: {
  proposalId: string; token: string; versions: ProjectVersion[]; clashes: Clash[]
  goBack: () => void; openProposal: (id: string) => void
  accountId: string; role?: string; archived?: boolean; mainVersionId?: string | null
  onChanged: (message: string) => void
}) {
  const [result, setResult] = useState<ProposalDetail | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const [comment, setComment] = useState('')
  const [merge, setMerge] = useState<EstadoFusion | null>(null)
  const [mergeError, setMergeError] = useState('')
  const [upload, setUpload] = useState<File | null>(null)

  const readyRevision = result?.revisiones[0]?.estado === 'lista' ? result.revisiones[0].id : null
  const active = result && ['abierta', 'ajustes'].includes(result.propuesta.estado)

  useEffect(() => {
    setMerge(null)
    setMergeError('')
    if (!readyRevision || !active) return
    const controller = new AbortController()
    buildBranchApi.merge(proposalId, token, controller.signal).then(setMerge).catch((reason: unknown) => {
      if (!controller.signal.aborted) {
        setMergeError(reason instanceof Error ? reason.message : 'No se pudieron calcular los conflictos.')
      }
    })
    return () => controller.abort()
  }, [proposalId, token, readyRevision, active, mainVersionId])

  useEffect(() => {
    const controller = new AbortController()
    buildBranchApi.proposal(proposalId, token, controller.signal).then((detail) => {
      if (!controller.signal.aborted) setResult(detail)
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) {
        setError(reason instanceof Error ? reason.message : 'No se pudo cargar la propuesta.')
      }
    })
    return () => controller.abort()
  }, [proposalId, token, attempt])

  const processing = result?.revisiones[0]?.estado === 'procesando'
  useEffect(() => {
    if (!processing || error) return
    const timer = window.setTimeout(() => setAttempt((value) => value + 1), 5000)
    return () => window.clearTimeout(timer)
  }, [result, processing, error])

  async function change(action: () => Promise<string>) {
    if (busy) return
    setBusy(true)
    setActionError('')
    try {
      const message = await action()
      setResult(null)
      setAttempt((value) => value + 1)
      onChanged(message)
    } catch (reason) {
      setActionError(reason instanceof Error ? reason.message : 'No se pudo completar la acción.')
    } finally {
      setBusy(false)
    }
  }

  function decide(type: 'aprobacion' | 'ajustes' | 'rechazo') {
    if (type !== 'aprobacion' && !comment.trim()) {
      setActionError('Escribe un comentario para indicar el motivo.')
      return
    }
    if (type === 'aprobacion' && !window.confirm(merge?.requiere_fusion
      ? '¿Aprobar? Se generará el modelo fusionado y será la nueva versión principal.'
      : '¿Aprobar esta revisión como nueva versión principal?')) return
    void change(async () => {
      const decision = await buildBranchApi.decideProposal(proposalId, token, type, comment.trim())
      setComment('')
      return decision.version_nueva
        ? `Aprobada. La versión v${decision.version_nueva} es ahora la principal.`
        : type === 'ajustes' ? 'Se solicitaron ajustes.' : 'Propuesta rechazada.'
    })
  }

  const back = <button className="button button-outline" onClick={goBack}><ArrowLeft size={17} /> Volver a propuestas</button>
  if (error) return <div className="record-detail">{back}<p role="alert">{error}</p>
    <button className="button button-outline" onClick={() => { setError(''); setAttempt(attempt + 1) }}>Reintentar</button>
  </div>
  if (!result) return <div className="record-detail">{back}<p role="status">Cargando propuesta…</p></div>
  const { propuesta, revisiones, cambios, choques, decisiones } = result
  const latest = revisiones[0]
  const base = versions.find((version) => version.id === propuesta.base_version_id)
  const projectClash = new Map(clashes.map((clash) => [clash.id, clash]))
  const isAuthor = propuesta.autor_id === accountId
  const canCoordinate = role === 'propietario' || role === 'coordinador'
  const isOpen = propuesta.estado === 'abierta'
  const isActive = isOpen || propuesta.estado === 'ajustes'
  const decisionBlock = archived ? 'El proyecto está archivado.'
    : !isActive ? 'Esta propuesta ya tiene una decisión definitiva.'
    : isAuthor && role !== 'propietario' ? 'Un propietario u otro coordinador debe decidir sobre tu propuesta.'
    : !canCoordinate ? 'Solo un propietario o coordinador del proyecto puede tomar la decisión.'
    : !latest ? 'La propuesta necesita una revisión IFC.'
    : ''
  const approvalBlock = decisionBlock
    || (!isOpen ? 'El autor debe subir una revisión con los ajustes solicitados.'
      : latest?.estado === 'error' ? 'El procesamiento del IFC falló. Reprocesa la última revisión.'
      : latest?.estado !== 'lista' ? 'Espera a que el motor termine de procesar el IFC.'
      : propuesta.base_version_id === mainVersionId ? ''
      : !merge ? (mergeError || 'Calculando conflictos con la versión principal…')
      : merge.pendientes ? `Falta resolver ${merge.pendientes} ${merge.pendientes === 1 ? 'conflicto' : 'conflictos'}.` : '')
  const main = versions.find((version) => version.id === mainVersionId)

  return <div className="record-detail">
    {back}
    <header className="record-detail-header">
      <div><h2>#{propuesta.numero} · {propuesta.titulo}</h2>
        <p className="record-muted">{label(propuesta.disciplina)}{base && ` · Base: versión ${base.numero}`}</p>
      </div>
      <Badge value={propuesta.estado} />
    </header>
    {propuesta.desactualizada && isActive && <p className="records-empty">
      La versión principal avanzó{main && ` a la v${main.numero}`}. Al aprobar se fusionan los cambios; revisa los conflictos.
    </p>}
    {actionError && <p className="form-error" role="alert">{actionError}</p>}
    {latest?.estado === 'lista' && <section className="record-detail-section">
      <h3>Comparar modelos · Revisión {latest.numero}</h3>
      <Comparacion key={latest.id} originalId={base?.revision_id} nuevaId={latest.id} token={token} cambios={cambios} />
    </section>}
    {isActive && readyRevision && <section className="record-detail-section">
      <h3>Conflictos con la versión principal</h3>
      {merge ? <Conflictos estado={merge} token={token} alCambiar={setMerge} />
        : mergeError ? <p className="form-error" role="alert">{mergeError}</p>
          : <p role="status">Comparando base, principal y propuesta…</p>}
    </section>}
    <section className="record-detail-section">
      <h3>Revisar y decidir</h3>
      <div className="project-settings record-card">
        {!decisionBlock && <label>Comentario de la decisión<textarea value={comment} onChange={(event) => setComment(event.target.value)} maxLength={2000} rows={3} /></label>}
        {approvalBlock && <p className="record-muted" id="approval-block">{approvalBlock}</p>}
        <div className="record-links">
          {isActive && <button className="button button-primary" disabled={busy || Boolean(approvalBlock)}
            aria-describedby={approvalBlock ? 'approval-block' : undefined}
            onClick={() => decide('aprobacion')}>Aprobar como versión principal</button>}
          {!decisionBlock && <>
            <button className="button button-outline" disabled={busy || !isOpen} onClick={() => decide('ajustes')}>Pedir ajustes</button>
            <button className="button button-outline" disabled={busy} onClick={() => decide('rechazo')}>Rechazar</button>
          </>}
        </div>
      </div>
    </section>
    <section className="record-detail-section">
      <h3>Revisiones</h3>
      {latest?.estado === 'error' && !archived && (canCoordinate || isAuthor) &&
        <button className="button button-outline" disabled={busy} onClick={() => void change(async () => {
          await buildBranchApi.reprocessRevision(latest.id, token)
          return 'Se volvió a solicitar el procesamiento del IFC.'
        })}>Reprocesar última revisión</button>}
      {isAuthor && isActive && !archived && <form className="record-card project-settings" onSubmit={(event) => {
        event.preventDefault()
        const form = event.currentTarget
        if (upload) void change(async () => {
          await buildBranchApi.uploadRevision(proposalId, token, upload, '')
          form.reset()
          setUpload(null)
          return 'Revisión subida. Se vuelven a calcular los cambios y los conflictos.'
        })
      }}>
        <label>Subir una revisión corregida (.ifc)
          <input type="file" accept=".ifc" required onChange={(event) => setUpload(event.target.files?.[0] ?? null)} /></label>
        <button className="button button-outline" disabled={busy || !upload}>Subir revisión</button>
      </form>}
      {!latest && <p className="records-empty">Todavía no hay revisiones.</p>}
      <div className="records-list">{revisiones.map((revision) => <article key={revision.id} className="record-card">
        <div className="record-heading"><h4>Revisión {revision.numero}</h4><Badge value={revision.estado} /></div>
        <p className="record-muted">{dateFormat.format(new Date(revision.creado_en))}</p>
        {revision.mensaje && <p>{revision.mensaje}</p>}
        {revision.error && <p className="record-error">{revision.error}</p>}
      </article>)}</div>
    </section>
    <section className="record-detail-section">
      <h3>Cambios de la última revisión</h3>
      {latest?.estado === 'lista' ? (
        cambios.length ? <div className="records-list">{cambios.map((change) =>
          <ChangeCard key={change.global_id} change={change} />)}</div>
          : <p className="records-empty">No hay cambios registrados en esta revisión.</p>
      ) : <p className="records-empty">El análisis de cambios todavía no está disponible para esta propuesta.</p>}
    </section>
    <section className="record-detail-section">
      <h3>Alertas de la última revisión</h3>
      {latest?.estado === 'lista'
        ? <ClashGroups clashes={choques.map((clash) => projectClash.get(clash.id) ?? clash)} openProposal={openProposal} />
        : <p className="records-empty">El análisis todavía no está disponible para esta propuesta.</p>}
    </section>
    <section className="record-detail-section">
      <h3>Historial de decisiones</h3>
      {decisiones.length ? <div className="records-list">{decisiones.map((decision) => <article key={decision.id} className="record-card">
        <div className="record-heading"><h4>{label(decision.tipo)}</h4>
          <time className="record-muted">{dateFormat.format(new Date(decision.fecha))}</time></div>
        {decision.comentario && <p>{decision.comentario}</p>}
      </article>)}</div> : <p className="records-empty">Todavía no hay decisiones para esta propuesta.</p>}
    </section>
  </div>
}
