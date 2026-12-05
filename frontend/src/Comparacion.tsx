import { useCallback, useRef, useState } from 'react'
import type { Camara, VisorIfc } from './lib/ifcScene'
import { ModelViewer } from './ModelViewer'

const vistas = [
  ['original', 'Antes'], ['nueva', 'Con los cambios'], ['superpuesta', 'Comparar'], ['lado', 'Lado a lado'],
] as const
type Vista = typeof vistas[number][0]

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
    <figure><figcaption>Antes</figcaption>
      <ModelViewer revisionId={originalId} token={token} mode="version" foco={foco} alCrear={izquierda} /></figure>
    <figure><figcaption>Con los cambios</figcaption>
      <ModelViewer revisionId={nuevaId} token={token} mode="cambios" foco={foco} alCrear={derecha} /></figure>
  </div>
}

/** El modelo de partida frente a la propuesta. */
export function Comparacion({ originalId, nuevaId, token, foco }: {
  originalId: string | undefined; nuevaId: string; token: string; foco: string | null
}) {
  const [vista, setVista] = useState<Vista>('superpuesta')

  return <div className="compare">
    <div className="segmented" role="group" aria-label="Qué modelo ver">
      {vistas.map(([clave, titulo]) => <button key={clave} type="button" data-vista={clave} aria-pressed={vista === clave}
        disabled={!originalId && (clave === 'original' || clave === 'lado')}
        onClick={() => setVista(clave)}>{titulo}</button>)}
    </div>
    {vista === 'lado' && originalId
      ? <LadoALado originalId={originalId} nuevaId={nuevaId} token={token} foco={foco} />
      : <ModelViewer key={vista} token={token} foco={foco}
        revisionId={vista === 'original' && originalId ? originalId : nuevaId}
        mode={vista === 'superpuesta' ? 'cambios' : 'version'} />}
  </div>
}
