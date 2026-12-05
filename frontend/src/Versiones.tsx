import { useEffect, useState, type FormEvent } from 'react'
import { ArrowRight, Box, Download, RotateCcw } from 'lucide-react'
import { buildBranchApi, type Proposal, type ProposalDetail, type ProjectVersion } from './lib/api'
import { descargarRevision } from './lib/descargar'
import { ModelViewer } from './ModelViewer'
import { CLASES, cambioLegible, disciplina, fecha, type Clase } from './lib/palabras'

type Datos = {
  versions: ProjectVersion[]; proposals: Proposal[]; mainVersionId?: string | null
  projectName: string; token: string; authors: Map<string, string>; openProposal: (id: string) => void
  projectId: string; canRestore: boolean; onRestored: (message: string) => void
}

function Version({ version, propuesta, origen, actual, siguiente, projectName, token, authors, openProposal,
  projectId, canRestore, onRestored }:
  Omit<Datos, 'versions' | 'proposals' | 'mainVersionId'> & {
    version: ProjectVersion; propuesta?: Proposal; origen?: ProjectVersion; actual: boolean; siguiente: number
  }) {
  const [detalle, setDetalle] = useState<ProposalDetail | null>(null)
  const [ver3d, setVer3d] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [volviendo, setVolviendo] = useState(false)
  const [motivo, setMotivo] = useState('')
  const propuestaId = propuesta?.id

  useEffect(() => {
    if (!propuestaId) return
    const control = new AbortController()
    buildBranchApi.proposal(propuestaId, token, control.signal).then((valor) => {
      if (!control.signal.aborted) setDetalle(valor)
    }).catch(() => {
      if (!control.signal.aborted) setError('No pudimos cargar el detalle de esta versión.')
    })
    return () => control.abort()
  }, [propuestaId, token])

  const cambios = detalle?.cambios.map(cambioLegible) ?? []
  const totales = (Object.keys(CLASES) as Clase[])
    .map((clase) => ({ clase, total: cambios.filter((cambio) => cambio.clases.includes(clase)).length }))
    .filter((item) => item.total > 0)
  const mensaje = detalle?.revisiones[0]?.mensaje
  const comentario = detalle?.decisiones.find((decision) => decision.tipo === 'aprobacion')?.comentario
  const publico = version.aprobada_por ? authors.get(version.aprobada_por) : undefined

  async function volver(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const nueva = await buildBranchApi.restoreVersion(projectId, version.id, token, motivo.trim())
      setVolviendo(false)
      setMotivo('')
      onRestored(`Listo. La versión ${nueva.numero} es el modelo oficial, con el modelo de la versión ${version.numero}.`)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo volver a esta versión.')
    } finally {
      setBusy(false)
    }
  }

  async function descargar() {
    setBusy(true)
    setError('')
    try {
      await descargarRevision(version.revision_id, token, projectName, version.numero)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo descargar esta versión.')
    } finally {
      setBusy(false)
    }
  }

  return <li className="glass version" data-actual={actual}>
    <span className="version-numero" aria-hidden="true">v{version.numero}</span>
    <div className="version-cuerpo">
      <div className="record-heading">
        <h3>Versión {version.numero}{origen ? ` · Vuelta a la versión ${origen.numero}`
          : propuesta ? ` · ${propuesta.titulo}` : version.numero === 1 ? ' · Primer modelo' : ''}</h3>
        {actual && <span className="chip" data-tipo="publicada">Modelo oficial actual</span>}
      </div>
      <dl className="version-datos">
        {propuesta && <div><dt>La propuso</dt>
          <dd>{authors.get(propuesta.autor_id) ?? 'Alguien del equipo'} · {disciplina(propuesta.disciplina)}</dd></div>}
        <div><dt>{version.numero === 1 ? 'La subió' : origen ? 'Volvió a ella' : 'La publicó'}</dt><dd>{publico ?? 'Alguien del equipo'}</dd></div>
        <div><dt>Cuándo</dt><dd>{fecha(version.aprobada_en)}</dd></div>
      </dl>
      {version.numero === 1 && <p>Es el punto de partida del proyecto.</p>}
      {origen && <p>Usa el mismo modelo de la versión {origen.numero}. Las versiones de en medio se conservan en el historial.</p>}
      {mensaje && <p><strong>Nota de quien la propuso:</strong> «{mensaje}»</p>}
      {comentario && <p><strong>Nota de quien la publicó:</strong> «{comentario}»</p>}
      {propuesta && !detalle && !error && <p className="record-muted" role="status">Cargando qué cambió…</p>}
      {detalle && (cambios.length ? <details className="version-cambios">
        <summary>
          <span>Qué traía la propuesta:</span>
          {totales.map(({ clase, total }) => <span key={clase} className="total">
            <span className="signo" style={{ background: CLASES[clase].color }} aria-hidden="true">{CLASES[clase].signo}</span>
            {total} · {CLASES[clase].titulo}
          </span>)}
        </summary>
        <ul>{cambios.map((cambio) => <li key={cambio.id}>
          <strong>{cambio.nombre}</strong> <span className="record-muted">({cambio.nivel})</span>
          <p>{cambio.frases.join(' ')}</p>
        </li>)}</ul>
      </details> : <p className="record-muted">La propuesta no traía cambios en los objetos.</p>)}
      <div className="record-links">
        <button type="button" className="button button-ver" aria-expanded={ver3d} onClick={() => setVer3d(!ver3d)}>
          <Box size={16} /> {ver3d ? 'Ocultar el 3D' : 'Ver en 3D'}</button>
        <button type="button" className="button button-bajar" disabled={busy} onClick={() => void descargar()}>
          <Download size={16} /> {busy ? 'Preparando…' : 'Descargar'}</button>
        {propuesta && <button type="button" className="button button-outline" onClick={() => openProposal(propuesta.id)}>
          Abrir la propuesta <ArrowRight size={16} /></button>}
        {canRestore && !actual && !volviendo && <button type="button" className="button button-devolver"
          onClick={() => setVolviendo(true)}><RotateCcw size={16} /> Volver a esta versión</button>}
      </div>
      {volviendo && <form className="respuesta" onSubmit={(event) => void volver(event)}>
        <p>Se creará la versión {siguiente} con el modelo de la versión {version.numero} y pasará a ser el modelo oficial.
          No se borra nada, y las propuestas abiertas tendrán que revisarse sobre ella.</p>
        <label>¿Por qué vuelves a esta versión? (opcional)
          <textarea value={motivo} onChange={(event) => setMotivo(event.target.value)} maxLength={2000} rows={2} autoFocus /></label>
        <div className="record-links">
          <button className="button button-devolver" disabled={busy}>{busy ? 'Volviendo…' : `Volver a la versión ${version.numero}`}</button>
          <button type="button" className="button button-outline" disabled={busy} onClick={() => setVolviendo(false)}>Cancelar</button>
        </div>
      </form>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {ver3d && <ModelViewer revisionId={version.revision_id} token={token} mode="version" />}
    </div>
  </li>
}

/** La historia del modelo oficial: quién cambió qué y cuándo. */
export function Versiones({ versions, proposals, mainVersionId, ...resto }: Datos) {
  if (!versions.length) return <p className="records-empty">Este proyecto todavía no tiene modelo oficial.</p>
  const siguiente = Math.max(...versions.map((version) => version.numero)) + 1
  return <>
    <p className="record-muted">Cada vez que se publica una propuesta nace una versión nueva. Las anteriores se conservan y se puede volver a cualquiera de ellas.</p>
    <ol className="versiones">{versions.map((version) => {
      const origen = versions.find((item) => item.id === version.restaurada_de)
      return <Version key={version.id} version={version} origen={origen} siguiente={siguiente}
        // Una vuelta atrás reutiliza el modelo de otra versión: no es una propuesta nueva
        propuesta={origen ? undefined : proposals.find((item) => item.id === version.propuesta_id)}
        actual={version.id === mainVersionId} {...resto} />
    })}</ol>
  </>
}
