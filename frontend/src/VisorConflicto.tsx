import { useEffect, useRef, useState } from 'react'
import { buildBranchApi, type Conflicto, type EstadoFusion } from './lib/api'
import { COLORES, VisorIfc, type Capa } from './lib/ifcScene'

async function descargarIfc(revisionId: string, token: string, signal: AbortSignal) {
  const modelo = await buildBranchApi.revisionModel(revisionId, token, signal)
  const respuesta = await fetch(modelo.ifc_url, { signal })
  if (!respuesta.ok) throw new Error('No se pudo descargar el modelo (' + respuesta.status + ').')
  return respuesta.arrayBuffer()
}

/** Las versiones de un conflicto superpuestas, con capas que se prenden y apagan. */
export function VisorConflicto({ estado, conflicto, token }: {
  estado: EstadoFusion; conflicto: Conflicto; token: string
}) {
  const lienzo = useRef<HTMLDivElement>(null)
  const visor = useRef<VisorIfc | null>(null)
  const ultimoToken = useRef(token)
  useEffect(() => { ultimoToken.current = token }, [token])
  const [fase, setFase] = useState<'cargando' | 'listo' | 'error'>('cargando')
  const [ocultas, setOcultas] = useState<Capa[]>([])
  const esColision = conflicto.tipo === 'colision'

  const capas: { clave: Capa; titulo: string; color: string }[] = [
    { clave: 'principal', titulo: `Modelo oficial (versión ${estado.version_principal_numero})`, color: COLORES.versionPrincipal },
    { clave: 'rama', titulo: 'Esta propuesta', color: COLORES.versionRama },
    ...(esColision ? [{ clave: 'zona' as const, titulo: 'Zona del cruce', color: COLORES.choque }]
      : [{ clave: 'base' as const, titulo: 'Como estaba antes', color: COLORES.anterior }]),
    { clave: 'contexto', titulo: 'Resto del modelo', color: COLORES.base },
  ]

  useEffect(() => {
    if (!lienzo.current) return
    const control = new AbortController()
    const nuevo = new VisorIfc(lienzo.current, () => {})
    visor.current = nuevo
    async function cargar() {
      const [principal, rama, base] = await Promise.all([
        descargarIfc(estado.principal_revision_id, ultimoToken.current, control.signal),
        descargarIfc(estado.rama_revision_id, ultimoToken.current, control.signal),
        conflicto.tipo === 'colision' ? Promise.resolve(null)
          : descargarIfc(estado.base_revision_id, ultimoToken.current, control.signal),
      ])
      if (control.signal.aborted) return
      const objeto = conflicto.rama
      const listo = await nuevo.cargarConflicto({
        principal, rama, base,
        ids: [conflicto.global_id, conflicto.otro_global_id].filter((id): id is string => Boolean(id)),
        referencia: objeto?.posicion && objeto.dimensiones
          ? { globalId: conflicto.global_id, posicion: objeto.posicion, dimensiones: objeto.dimensiones } : null,
        zona: conflicto.zona,
      })
      if (listo && !control.signal.aborted) setFase('listo')
    }
    cargar().catch(() => { if (!control.signal.aborted) setFase('error') })
    return () => {
      control.abort()
      nuevo.destruir()
      visor.current = null
    }
  }, [estado.principal_revision_id, estado.rama_revision_id, estado.base_revision_id, conflicto.clave])

  function alternar(capa: Capa) {
    const ocultar = !ocultas.includes(capa)
    visor.current?.mostrarCapa(capa, !ocultar)
    setOcultas(ocultar ? [...ocultas, capa] : ocultas.filter((item) => item !== capa))
  }

  return <div className="conflict-viewer">
    <div className="record-badges">
      {capas.map((capa) => <button key={capa.clave} type="button" className="layer-toggle"
        aria-pressed={!ocultas.includes(capa.clave)} disabled={fase !== 'listo'} onClick={() => alternar(capa.clave)}>
        <span className="viewer-swatch" style={{ background: capa.color }} aria-hidden="true" />{capa.titulo}
      </button>)}
    </div>
    <div className="viewer-placeholder viewer-model">
      <div className="viewer-canvas" ref={lienzo} />
      {fase !== 'listo' && <div className="viewer-caption">
        <p role="status">{fase === 'cargando' ? 'Cargando las versiones…' : 'No se pudieron mostrar los modelos.'}</p>
      </div>}
    </div>
  </div>
}
