import { useEffect, useState } from 'react'
import { ArrowRight, Box, Download } from 'lucide-react'
import { buildBranchApi, type Proposal, type ProposalDetail, type ProjectVersion } from './lib/api'
import { descargarRevision } from './lib/descargar'
import { ModelViewer } from './ModelViewer'
import { CLASES, cambioLegible, disciplina, fecha, type Clase } from './lib/palabras'

type Datos = {
  versions: ProjectVersion[]; proposals: Proposal[]; mainVersionId?: string | null
  projectName: string; token: string; authors: Map<string, string>; openProposal: (id: string) => void
}

function Version({ version, propuesta, actual, projectName, token, authors, openProposal }:
  Omit<Datos, 'versions' | 'proposals' | 'mainVersionId'> & {
    version: ProjectVersion; propuesta?: Proposal; actual: boolean
  }) {
  const [detalle, setDetalle] = useState<ProposalDetail | null>(null)
  const [ver3d, setVer3d] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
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
        <h3>Versión {version.numero}{propuesta ? ` · ${propuesta.titulo}` : version.numero === 1 ? ' · Primer modelo' : ''}</h3>
        {actual && <span className="chip" data-tipo="publicada">Modelo oficial actual</span>}
      </div>
      <dl className="version-datos">
        {propuesta && <div><dt>La propuso</dt>
          <dd>{authors.get(propuesta.autor_id) ?? 'Alguien del equipo'} · {disciplina(propuesta.disciplina)}</dd></div>}
        <div><dt>{version.numero === 1 ? 'La subió' : 'La publicó'}</dt><dd>{publico ?? 'Alguien del equipo'}</dd></div>
        <div><dt>Cuándo</dt><dd>{fecha(version.aprobada_en)}</dd></div>
      </dl>
      {version.numero === 1 && <p>Es el punto de partida del proyecto.</p>}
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
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {ver3d && <ModelViewer revisionId={version.revision_id} token={token} mode="version" />}
    </div>
  </li>
}

/** La historia del modelo oficial: quién cambió qué y cuándo. */
export function Versiones({ versions, proposals, mainVersionId, ...resto }: Datos) {
  if (!versions.length) return <p className="records-empty">Este proyecto todavía no tiene modelo oficial.</p>
  return <>
    <p className="record-muted">Cada vez que se publica una propuesta nace una versión nueva. Las anteriores se conservan.</p>
    <ol className="versiones">{versions.map((version) => <Version key={version.id} version={version}
      propuesta={proposals.find((item) => item.id === version.propuesta_id)}
      actual={version.id === mainVersionId} {...resto} />)}</ol>
  </>
}
