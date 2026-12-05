import { useEffect, useRef, useState, type ReactNode } from 'react'
import { ArrowLeft, Check, Eye, Undo2, X } from 'lucide-react'
import {
  buildBranchApi, type Clash, type EstadoFusion, type ProjectVersion, type ProposalDetail, type VistaPrevia,
} from './lib/api'
import { Comparacion } from './Comparacion'
import { Conflictos } from './Conflictos'
import { Avatar, Chip, type Estado } from './Mapa'
import { ModelViewer } from './ModelViewer'
import { VisorConflicto } from './VisorConflicto'
import { CLASES, cambioLegible, disciplina, fecha, limpiar, type CambioLegible } from './lib/palabras'
import { ClashList } from './ProjectViews'

type Vista = { tipo: 'comparar' } | { tipo: 'conflicto'; clave: string } | { tipo: 'previa'; previa: VistaPrevia }

const DECISIONES: Record<string, string> = {
  aprobacion: 'Se publicó', ajustes: 'Se devolvió para ajustes', rechazo: 'Se descartó',
}

function Seccion({ titulo, color, cuenta, tono, abierta, children }: {
  titulo: string; color: string; cuenta?: number | string; tono?: string; abierta?: boolean; children: ReactNode
}) {
  const [open, setOpen] = useState(Boolean(abierta))
  return <details className="glass seccion" data-color={color} open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary><span>{titulo}</span>{cuenta !== undefined && <span className="chip" data-tipo={tono ?? 'espera'}>{cuenta}</span>}</summary>
    <div className="seccion-cuerpo">{children}</div>
  </details>
}

/** Los cambios agrupados por piso, con buscador y filtros para cuando son muchos. */
function Cambios({ cambios, foco, enfocar }: {
  cambios: CambioLegible[]; foco: string | null; enfocar: (id: string) => void
}) {
  const [buscar, setBuscar] = useState('')
  const [clase, setClase] = useState('')
  if (!cambios.length) return <p className="record-muted">Este archivo no cambia nada respecto a la versión de la que partió.</p>
  const muchos = cambios.length > 5
  const visibles = cambios.filter((cambio) => `${cambio.nombre} ${cambio.nivel}`.toLowerCase().includes(buscar.toLowerCase())
    && (!clase || cambio.clases.includes(clase as CambioLegible['clases'][number])))
  const niveles = [...new Set(visibles.map((cambio) => cambio.nivel))].sort()

  return <>
    {muchos && <div className="filtros">
      <input type="search" value={buscar} onChange={(event) => setBuscar(event.target.value)}
        placeholder="Buscar por nombre o piso" aria-label="Buscar cambios" />
      <select value={clase} onChange={(event) => setClase(event.target.value)} aria-label="Filtrar por tipo de cambio">
        <option value="">Todos los cambios</option>
        {Object.entries(CLASES).filter(([clave]) => cambios.some((c) => c.clases.includes(clave as keyof typeof CLASES)))
          .map(([clave, item]) => <option key={clave} value={clave}>{item.titulo}</option>)}
      </select>
    </div>}
    {!visibles.length && <p className="record-muted">Nada coincide con la búsqueda.</p>}
    {niveles.map((nivel) => {
      const delNivel = visibles.filter((cambio) => cambio.nivel === nivel)
      return <details key={`${nivel}/${Boolean(buscar || clase)}`} className="grupo" open={!muchos || Boolean(buscar || clase)}>
        <summary>{nivel} · {delNivel.length} {delNivel.length === 1 ? 'cambio' : 'cambios'}</summary>
        <ul>{delNivel.map((cambio) => <li key={cambio.id}>
          <button type="button" className="cambio" aria-pressed={foco === cambio.id} onClick={() => enfocar(cambio.id)}>
            <span className="signo" style={{ background: CLASES[cambio.clases[0]].color }} aria-hidden="true">{CLASES[cambio.clases[0]].signo}</span>
            <span><strong>{cambio.nombre}</strong>
              <span>{cambio.clases.map((c) => CLASES[c].titulo).join(' y ')}</span>
              {foco === cambio.id && <em>{cambio.frases.join(' ')}</em>}
            </span>
          </button>
        </li>)}</ul>
      </details>
    })}
  </>
}

export function ProposalView({ proposalId, token, versions, clashes, goBack, openProposal,
  accountId, role, archived, mainVersionId, authors, abiertas, estado, onChanged, onResolved }: {
  proposalId: string; token: string; versions: ProjectVersion[]; clashes: Clash[]
  goBack: () => void; openProposal: (id: string) => void
  accountId: string; role?: string; archived?: boolean; mainVersionId?: string | null
  authors: Map<string, string>; abiertas: Set<string>; estado?: Estado
  onChanged: (message: string) => void
  onResolved: () => void
}) {
  const [result, setResult] = useState<ProposalDetail | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const [comment, setComment] = useState('')
  const [respuesta, setRespuesta] = useState<'ajustes' | 'rechazo' | null>(null)
  const [merge, setMerge] = useState<EstadoFusion | null>(null)
  const [mergeError, setMergeError] = useState('')
  const [upload, setUpload] = useState<File | null>(null)
  const [vista, setVista] = useState<Vista>({ tipo: 'comparar' })
  const [foco, setFoco] = useState<string | null>(null)
  const visor = useRef<HTMLElement>(null)
  const irAlVisor = () => visor.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })

  const readyRevision = result?.revisiones[0]?.estado === 'lista' ? result.revisiones[0].id : null
  const active = result && ['abierta', 'ajustes'].includes(result.propuesta.estado)

  useEffect(() => {
    setMerge(null)
    setMergeError('')
    setVista({ tipo: 'comparar' })
    if (!readyRevision || !active) return
    const controller = new AbortController()
    buildBranchApi.merge(proposalId, token, controller.signal).then(setMerge).catch((reason: unknown) => {
      if (!controller.signal.aborted) setMergeError(reason instanceof Error ? reason.message : 'No se pudo comprobar la propuesta.')
    })
    return () => controller.abort()
  }, [proposalId, token, readyRevision, active, mainVersionId])

  useEffect(() => {
    const controller = new AbortController()
    buildBranchApi.proposal(proposalId, token, controller.signal).then((detail) => {
      if (!controller.signal.aborted) setResult(detail)
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'No se pudo cargar la propuesta.')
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
      setRespuesta(null)
      setComment('')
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
    if (type === 'aprobacion' && !window.confirm('¿Publicar? Se creará una nueva versión del modelo oficial y todo el equipo la verá.')) return
    void change(async () => {
      const decision = await buildBranchApi.decideProposal(proposalId, token, type, comment.trim())
      return decision.version_nueva
        ? `Publicada. El modelo oficial va ahora en la versión ${decision.version_nueva}.`
        : type === 'ajustes' ? 'Propuesta devuelta con tu comentario.' : 'Propuesta descartada.'
    })
  }

  async function previsualizar() {
    setBusy(true)
    setActionError('')
    try {
      setVista({ tipo: 'previa', previa: await buildBranchApi.previewMerge(proposalId, token) })
      irAlVisor()
    } catch (reason) {
      setActionError(reason instanceof Error ? reason.message : 'No se pudo preparar la vista previa.')
    } finally {
      setBusy(false)
    }
  }

  const back = <button className="button button-outline" onClick={goBack}><ArrowLeft size={17} /> Volver</button>
  if (error) return <div className="record-detail">{back}<p role="alert">{error}</p>
    <button className="button button-outline" onClick={() => { setError(''); setAttempt(attempt + 1) }}>Reintentar</button>
  </div>
  if (!result) return <div className="record-detail">{back}<p role="status">Cargando la propuesta…</p></div>

  const { propuesta, revisiones, cambios, choques, decisiones } = result
  const latest = revisiones[0]
  const base = versions.find((version) => version.id === propuesta.base_version_id)
  const main = versions.find((version) => version.id === mainVersionId)
  const autor = authors.get(propuesta.autor_id) ?? 'quien la entregó'
  const projectClash = new Map(clashes.map((clash) => [clash.id, clash]))
  // no se repite lo que ya está como conflicto, ni lo que era contra propuestas ya cerradas
  const enConflicto = new Set(merge?.conflictos.flatMap((c) => [c.global_id, c.otro_global_id]))
  const alertas = choques.map((clash) => projectClash.get(clash.id) ?? clash).filter((clash) => {
    const otras = [clash.revision_a_detalle, clash.revision_b_detalle]
      .flatMap((r) => (r?.propuesta && r.propuesta.id !== propuesta.id ? [r.propuesta.id] : []))
    return !enConflicto.has(clash.global_id) && (!otras.length || otras.some((id) => abiertas.has(id)))
  })
  const legibles = cambios.map(cambioLegible)
  const isAuthor = propuesta.autor_id === accountId
  const canCoordinate = role === 'propietario' || role === 'coordinador'
  const isOpen = propuesta.estado === 'abierta'
  const isActive = isOpen || propuesta.estado === 'ajustes'
  const ready = latest?.estado === 'lista'
  const puedeDecidir = isActive && !archived && canCoordinate && (role === 'propietario' || !isAuthor) && Boolean(latest)
  const pendientes = merge?.pendientes ?? 0
  const approvalBlock = !isOpen ? `Falta que ${autor} entregue la corrección que se pidió.`
    : latest?.estado === 'error' ? 'No pudimos leer el archivo. Mira la sección Correcciones.'
      : !ready ? 'Estamos leyendo el archivo. En un momento se podrá publicar.'
        : propuesta.base_version_id === mainVersionId ? ''
          : !merge ? (mergeError || 'Comparando con el modelo oficial…')
            : pendientes ? `Elige qué se queda en ${pendientes} ${pendientes === 1 ? 'conflicto' : 'conflictos'} para poder publicar.` : ''
  const conflicto = vista.tipo === 'conflicto' ? merge?.conflictos.find((c) => c.clave === vista.clave) : undefined
  const paso = !isActive ? 3 : pendientes ? 2 : ready ? 3 : 1
  const pasos = ['Revisar en 3D', merge?.conflictos.length ? 'Resolver conflictos' : 'Sin conflictos', 'Publicar']

  return <div className="record-detail">
    {back}
    <header className="glass propuesta-cabecera">
      <div className="record-heading">
        <div className="tarjeta-autor"><Avatar nombre={autor} />
          <div><h2>{propuesta.titulo}</h2>
            <p className="record-muted">Propuesta de {autor} · {disciplina(propuesta.disciplina)}
              {base && ` · partió de la versión ${base.numero}`}{main && ` · el modelo oficial va en la ${main.numero}`}</p>
          </div>
        </div>
        {isActive && merge ? <Chip estado={merge.pendientes
          ? { tipo: 'decidir', texto: '⚠ Falta decidir' } : { tipo: 'lista', texto: '✓ Lista para publicar' }} />
          : estado && <Chip estado={estado} />}
      </div>
      {isActive && <ol className="pasos">{pasos.map((nombre, i) => <li key={nombre}
        data-estado={i + 1 === paso ? 'actual' : i + 1 < paso ? 'hecho' : 'falta'}>{i + 1}. {nombre}</li>)}</ol>}
    </header>
    {actionError && <p className="form-error" role="alert">{actionError}</p>}

    <section ref={visor} className="glass visor-propuesta" aria-label="Modelo 3D">
      {vista.tipo !== 'comparar' && <button type="button" className="button button-outline"
        onClick={() => setVista({ tipo: 'comparar' })}><ArrowLeft size={16} /> Volver a comparar</button>}
      <h3 className="titulo-paso" data-paso="1"><span>1</span> Revisa los cambios en 3D</h3>
      {!ready ? <p className="records-empty" role="status">
        {latest?.estado === 'error' ? 'No pudimos leer el archivo entregado.' : 'Estamos leyendo el archivo. El 3D aparecerá aquí.'}</p>
        : vista.tipo === 'previa' ? <>
          <h3>Así quedaría el modelo oficial</h3>
          <ModelViewer key={vista.previa.ifc_url} revisionId={latest.id} enlaces={vista.previa} token={token} mode="cambios" />
        </> : conflicto && merge ? <>
          <h3>{limpiar(conflicto.titulo)}</h3>
          <VisorConflicto key={conflicto.clave} estado={merge} conflicto={conflicto} token={token} />
        </> : <Comparacion key={latest.id} originalId={base?.revision_id} nuevaId={latest.id} token={token} foco={foco} />}
    </section>

    {isActive && ready && (!merge || merge.conflictos.length > 0) && <section className="glass bloque-conflictos">
      <div className="record-heading">
        <h3 className="titulo-paso" data-paso="2"><span>2</span> Conflictos por resolver</h3>
        <span className="chip" data-tipo={pendientes ? 'decidir' : 'lista'}>
          {!merge ? 'Comparando…' : pendientes ? pendientes === 1 ? 'Falta 1' : `Faltan ${pendientes}` : '✓ Todo resuelto'}</span>
      </div>
      <p className="record-muted">Un conflicto aparece cuando, después de que {autor} empezó, se publicó algo que
        no es compatible con su propuesta. Hay que elegir qué se queda para poder publicar.</p>
      {merge ? <Conflictos estado={merge} autor={autor} token={token}
        viendo={vista.tipo === 'conflicto' ? vista.clave : null}
        ver={(clave) => { setVista({ tipo: 'conflicto', clave }); irAlVisor() }}
        alCambiar={(nuevo) => {
          setMerge(nuevo)
          setVista((v) => v.tipo === 'previa' ? { tipo: 'comparar' } : v)
          onResolved()
        }} />
        : mergeError ? <p className="form-error" role="alert">{mergeError}</p>
          : <p role="status">Comparando con el modelo oficial…</p>}
    </section>}

    {isActive && <div className="glass barra-decision">
      <h3 className="titulo-paso" data-paso="3"><span>3</span> Publicar</h3>
      {respuesta && <form className="respuesta" onSubmit={(event) => { event.preventDefault(); decide(respuesta) }}>
        <label>{respuesta === 'ajustes' ? `¿Qué debe corregir ${autor}?` : '¿Por qué se descarta?'}
          <textarea value={comment} onChange={(event) => setComment(event.target.value)} maxLength={2000} rows={2} required autoFocus /></label>
        <div className="record-links">
          <button className={respuesta === 'ajustes' ? 'button button-devolver' : 'button button-descartar'} disabled={busy || !comment.trim()}>{respuesta === 'ajustes' ? 'Devolver' : 'Descartar propuesta'}</button>
          <button type="button" className="button button-outline" onClick={() => setRespuesta(null)}>Cancelar</button>
        </div>
      </form>}
      <p>{puedeDecidir ? approvalBlock || 'Todo listo. Al publicar nace una nueva versión del modelo oficial.'
        : archived ? 'El proyecto está archivado.'
          : isAuthor ? 'Tu propuesta la publica el propietario u otro coordinador.'
            : 'Solo el propietario o un coordinador puede publicar.'}</p>
      <div className="record-links">
        {ready && merge?.requiere_fusion && !pendientes && <button type="button" className="button button-ver" disabled={busy}
          onClick={() => void previsualizar()}><Eye size={16} /> Ver cómo quedaría</button>}
        {puedeDecidir && !respuesta && <>
          <button type="button" className="button button-devolver" disabled={busy || !isOpen} onClick={() => setRespuesta('ajustes')}><Undo2 size={16} /> Devolver con un comentario</button>
          <button type="button" className="button button-descartar" disabled={busy} onClick={() => setRespuesta('rechazo')}><X size={16} /> Descartar</button>
        </>}
        {puedeDecidir && <button type="button" className="button button-aprobar" disabled={busy || Boolean(approvalBlock)}
          onClick={() => decide('aprobacion')}><Check size={18} /> Publicar en el modelo oficial</button>}
      </div>
    </div>}

    <h3 className="titulo-detalles">Detalles de la propuesta</h3>
    <div className="detalles">
        <Seccion titulo="Qué cambió" color="azul" cuenta={ready ? legibles.length : '…'}>
          {ready ? <Cambios cambios={legibles} foco={foco}
            enfocar={(id) => { setVista({ tipo: 'comparar' }); setFoco(id); irAlVisor() }} />
            : <p className="record-muted">Aparecerá cuando terminemos de leer el archivo.</p>}
        </Seccion>
        {alertas.length > 0 && <Seccion titulo="Avisos que no impiden publicar" color="ambar" cuenta={alertas.length} tono="devuelta">
          <p className="record-muted">Cosas que conviene mirar o conversar con el equipo.</p>
          <ClashList clashes={alertas} openProposal={openProposal} actual={propuesta.id} />
        </Seccion>}
        <Seccion titulo="Correcciones" color="morado" cuenta={revisiones.length} abierta={latest?.estado === 'error' || propuesta.estado === 'ajustes'}>
          {latest?.estado === 'error' && !archived && (canCoordinate || isAuthor) &&
            <button className="button button-outline" disabled={busy} onClick={() => void change(async () => {
              await buildBranchApi.reprocessRevision(latest.id, token)
              return 'Volvemos a leer el archivo.'
            })}>Volver a leer el último archivo</button>}
          {isAuthor && isActive && !archived && <form className="project-settings" onSubmit={(event) => {
            event.preventDefault()
            const form = event.currentTarget
            if (upload) void change(async () => {
              await buildBranchApi.uploadRevision(proposalId, token, upload, '')
              form.reset()
              setUpload(null)
              return 'Corrección entregada. La estamos comparando de nuevo.'
            })
          }}>
            <label>Entregar una corrección (archivo .ifc)
              <input type="file" accept=".ifc" required onChange={(event) => setUpload(event.target.files?.[0] ?? null)} /></label>
            <button className="button button-outline" disabled={busy || !upload}>Entregar corrección</button>
          </form>}
          <ul className="member-list">{revisiones.map((revision, i) => <li key={revision.id}>
            <div><strong>{revision.numero === 1 ? 'Primera entrega' : `Corrección ${revision.numero - 1}`}{i === 0 && revisiones.length > 1 && ' (la que cuenta)'}</strong>
              <p>{fecha(revision.creado_en)}{revision.mensaje && ` · ${revision.mensaje}`}</p>
              {revision.error && <p className="record-error">{limpiar(revision.error)}</p>}</div>
          </li>)}</ul>
        </Seccion>
        <Seccion titulo="Historial" color="gris" cuenta={decisiones.length}>
          {decisiones.length ? <ul className="member-list">{decisiones.map((decision) => <li key={decision.id}>
            <div><strong>{DECISIONES[decision.tipo] ?? decision.tipo}</strong>
              <p>{fecha(decision.fecha)}{decision.comentario && ` · «${decision.comentario}»`}</p></div>
          </li>)}</ul> : <p className="record-muted">Todavía nadie ha decidido sobre esta propuesta.</p>}
        </Seccion>
    </div>
  </div>
}
