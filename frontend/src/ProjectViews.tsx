import { useState } from 'react'
import { ArrowRight, Download } from 'lucide-react'
import { buildBranchApi, type Clash } from './lib/api'
import { descargarRevision } from './lib/descargar'
import { limpiar } from './lib/palabras'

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
      if (!current) throw new Error('El proyecto todavía no tiene modelo oficial.')

      await descargarRevision(current.revision_id, token, project.nombre, current.numero)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo iniciar la descarga del IFC.')
    } finally {
      setBusy(false)
    }
  }

  return <div>
    <button className="button button-bajar" disabled={busy} onClick={() => void download()}>
      <Download size={17} /> {busy ? 'Preparando descarga…' : 'Descargar modelo oficial'}
    </button>
    {error && <p className="form-error" role="alert">{error}</p>}
  </div>
}

const TITULOS: Record<string, string> = {
  interferencia: 'Cruce dentro de la propuesta',
  mismo_elemento: 'Dos propuestas cambian lo mismo',
  eliminado_modificado: 'Una propuesta elimina lo que otra cambia',
  interferencia_entre_propuestas: 'Dos propuestas se cruzan',
}

/** Cada aviso dice qué objeto es, qué pasa y a dónde ir. Sin códigos. */
export function ClashList({ clashes, openProposal, actual }: {
  clashes: Clash[]; openProposal: (id: string) => void; actual?: string
}) {
  if (!clashes.length) return <p className="records-empty">No hay nada que revisar.</p>
  return <ul className="records-list">{clashes.map((clash) => {
    const nombre = typeof clash.propiedades.elemento === 'string' ? clash.propiedades.elemento : null
    const otras = new Map([clash.revision_a_detalle, clash.revision_b_detalle].flatMap((revision) => {
      const propuesta = revision?.propuesta
      return propuesta && propuesta.id !== actual ? [[propuesta.id, propuesta] as const] : []
    }))
    return <li key={clash.id} className="record-card">
      <strong>{nombre ?? TITULOS[clash.regla] ?? 'Para revisar'}</strong>
      {nombre && <p className="record-muted">{TITULOS[clash.regla]}</p>}
      {clash.explicacion && <p>{limpiar(clash.explicacion)}</p>}
      {otras.size > 0 && <div className="record-links">{[...otras.values()].map((propuesta) =>
        <button key={propuesta.id} type="button" className="button button-outline" onClick={() => openProposal(propuesta.id)}>
          Abrir «{propuesta.titulo}» <ArrowRight size={16} />
        </button>)}</div>}
    </li>
  })}</ul>
}
