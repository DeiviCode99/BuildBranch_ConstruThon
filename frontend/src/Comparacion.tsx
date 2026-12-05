import { useCallback, useRef, useState } from 'react'
import type { ProposalDetail } from './lib/api'
import type { Camara, VisorIfc } from './lib/ifcScene'
import { ModelViewer } from './ModelViewer'

const vistas = [
  ['original', 'Original'], ['nueva', 'Nueva'], ['superpuesta', 'Superpuesta'], ['lado', 'Lado a lado'],
] as const
type Vista = typeof vistas[number][0]

const grupos = [
  { clave: 'agregado', titulo: 'Agregado', signo: '+' },
  { clave: 'eliminado', titulo: 'Eliminado', signo: '−' },
  { clave: 'movido', titulo: 'Movido', signo: '→' },
  { clave: 'redimensionado', titulo: 'Redimensionado', signo: '↔' },
  { clave: 'datos', titulo: 'Datos modificados', signo: '✎' },
] as const

type Cambio = ProposalDetail['cambios'][number]

function clasesDe(cambio: Cambio): string[] {
  const clases = cambio.propiedades.clases
  if (cambio.tipo !== 'modificado') return [cambio.tipo]
  return Array.isArray(clases) && clases.length ? clases as string[] : ['datos']
}

function nombreDe(cambio: Cambio) {
  const datos = (cambio.propiedades.despues ?? cambio.propiedades.antes) as { nombre?: string; codigo?: string } | null
  return datos?.nombre || datos?.codigo || cambio.global_id
}

/** Dos visores uno al lado del otro cuya cámara se mueve junta. */
function LadoALado({ originalId, nuevaId, token, foco }: {
  originalId: string; nuevaId: string; token: string; foco: string | null
}) {
  const visores = useRef<(VisorIfc | null)[]>([null, null])
  const conectar = useCallback((indice: number, visor: VisorIfc | null) => {
    visores.current[indice] = visor
    if (visor) visor.alMoverCamara = (camara: Camara) => visores.current[1 - indice]?.aplicarCamara(camara)
  }, [])
  const izquierda = useCallback((visor: VisorIfc | null) => conectar(0, visor), [conectar])
  const derecha = useCallback((visor: VisorIfc | null) => conectar(1, visor), [conectar])

  return <div className="compare-columns">
    <figure><figcaption>Original</figcaption>
      <ModelViewer revisionId={originalId} token={token} mode="version" foco={foco} alCrear={izquierda} /></figure>
    <figure><figcaption>Nueva</figcaption>
      <ModelViewer revisionId={nuevaId} token={token} mode="cambios" foco={foco} alCrear={derecha} /></figure>
  </div>
}

/** El modelo original frente a la propuesta, con la lista de lo que cambió. */
export function Comparacion({ originalId, nuevaId, token, cambios }: {
  originalId: string | undefined; nuevaId: string; token: string; cambios: Cambio[]
}) {
  const [vista, setVista] = useState<Vista>('superpuesta')
  const [foco, setFoco] = useState<string | null>(null)

  return <div className="compare">
    <div className="segmented" role="group" aria-label="Qué modelo ver">
      {vistas.map(([clave, titulo]) => <button key={clave} type="button" aria-pressed={vista === clave}
        disabled={!originalId && (clave === 'original' || clave === 'lado')}
        onClick={() => setVista(clave)}>{titulo}</button>)}
    </div>
    <div className="compare-body">
      <div className="compare-viewer">
        {vista === 'lado' && originalId
          ? <LadoALado originalId={originalId} nuevaId={nuevaId} token={token} foco={foco} />
          : <ModelViewer key={vista} token={token} foco={foco}
            revisionId={vista === 'original' && originalId ? originalId : nuevaId}
            mode={vista === 'superpuesta' ? 'cambios' : 'version'} />}
      </div>
      <aside className="compare-changes" aria-label="Cambios de la propuesta">
        {!cambios.length && <p className="record-muted">Sin cambios registrados.</p>}
        {grupos.map(({ clave, titulo, signo }) => {
          const elementos = cambios.filter((cambio) => clasesDe(cambio).includes(clave))
          return elementos.length > 0 && <div key={clave}>
            <h4 data-change={clave}>{signo} {titulo} · {elementos.length}</h4>
            <ul>{elementos.map((cambio) => <li key={cambio.global_id}>
              <button type="button" aria-pressed={foco === cambio.global_id}
                onClick={() => setFoco(cambio.global_id)}>{nombreDe(cambio)}</button>
            </li>)}</ul>
          </div>
        })}
      </aside>
    </div>
  </div>
}
