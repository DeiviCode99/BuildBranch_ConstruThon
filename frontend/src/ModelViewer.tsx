import { useEffect, useRef, useState } from 'react'
import { Blend, Crosshair, RotateCcw } from 'lucide-react'
import { buildBranchApi } from './lib/api'
import {
  COLORES, VisorIfc, type Geometria, type ModoVisor, type OrigenModelo, type Seleccion,
} from './lib/ifcScene'
import { limpiar, tipoObjeto } from './lib/palabras'

const ESPERA_PROCESAMIENTO_MS = 5000

type Estado =
  | { fase: 'cargando'; texto: string }
  | { fase: 'procesando' }
  | { fase: 'error'; texto: string }
  | { fase: 'listo'; origen: OrigenModelo; geometria: Geometria | null }

const nombresCambio: Record<string, string> = {
  agregado: 'Agregado', modificado: 'Modificado', eliminado: 'Eliminado',
}

/** El backend devuelve enlaces firmados completos; si llegan relativos, se completan con Supabase. */
function resolverEnlace(url: string) {
  if (/^https?:\/\//.test(url)) return url
  const base = String(import.meta.env.VITE_SUPABASE_URL ?? '').replace(/\/+$/, '')
  return base + '/storage/v1' + (url.startsWith('/') ? url : '/' + url)
}

async function descargar(url: string, signal: AbortSignal) {
  const respuesta = await fetch(resolverEnlace(url), { signal })
  if (!respuesta.ok) throw new Error('No se pudo descargar el modelo (' + respuesta.status + ').')
  return respuesta
}

function Muestra({ color }: { color: string }) {
  return <span className="viewer-swatch" style={{ background: color }} aria-hidden="true" />
}

function Leyenda({ geometria }: { geometria: Geometria }) {
  const cuenta = (filtro: (item: Geometria['elementos'][number]) => boolean) => geometria.elementos.filter(filtro).length
  const soloDatos = (item: Geometria['elementos'][number]) => item.clases?.join() === 'datos'
  const items = [
    { nombre: 'Agregado', color: COLORES.agregado, total: cuenta((i) => i.cambio === 'agregado') },
    { nombre: 'Movido o cambió de tamaño', color: COLORES.modificado,
      total: cuenta((i) => i.cambio === 'modificado' && !soloDatos(i)) },
    { nombre: 'Cambió material o datos', color: COLORES.datos, total: cuenta(soloDatos) },
    { nombre: 'Eliminado', color: COLORES.eliminado, total: geometria.eliminados.length },
    { nombre: 'Dónde estaba antes', color: COLORES.anterior, total: cuenta((i) => Boolean(i.antes_bbox)) },
    { nombre: 'Se cruza con algo', color: COLORES.choque, total: geometria.choques.length },
  ].filter((item) => item.total > 0)
  return <ul className="viewer-legend" aria-label="Leyenda del modelo">
    {items.map((item) => <li key={item.nombre} className="pill">
      <Muestra color={item.color} />{item.nombre} · {item.total}
    </li>)}
  </ul>
}

function Ficha({ seleccion }: { seleccion: Seleccion }) {
  const color = seleccion.choques.length ? COLORES.choque
    : seleccion.cambio ? COLORES[seleccion.cambio as keyof typeof COLORES] : undefined
  return <>
    {(seleccion.cambio || seleccion.choques.length > 0) && <span className="pill">
      {color && <Muestra color={color} />}
      {[seleccion.cambio && nombresCambio[seleccion.cambio], seleccion.choques.length && 'Se cruza con algo']
        .filter(Boolean).join(' · ')}
    </span>}
    <h4>{seleccion.nombre || tipoObjeto(seleccion.tipo)}</h4>
    <p>{[tipoObjeto(seleccion.tipo), seleccion.nivel].filter(Boolean).join(' · ')}</p>
    {seleccion.choques.length > 0 && <ul>{seleccion.choques.map((texto, index) => <li key={index}>{limpiar(texto)}</li>)}</ul>}
  </>
}

/**
 * Visor 3D de una revisión. Pide los enlaces al backend, descarga el IFC y geometria.json,
 * y los dibuja. En modo "cambios" colorea lo agregado, modificado, eliminado y los choques.
 */
export function ModelViewer({ revisionId, token, mode, enlaces, foco, alCrear }: {
  revisionId: string; token: string; mode: ModoVisor
  /** Modelo que no es una revisión (la vista previa de una fusión). */
  enlaces?: { ifc_url: string; geometria_url: string }
  foco?: string | null
  /** Para sincronizar la cámara de dos visores. */
  alCrear?: (visor: VisorIfc | null) => void
}) {
  const lienzo = useRef<HTMLDivElement>(null)
  const visor = useRef<VisorIfc | null>(null)
  const [estado, setEstado] = useState<Estado>({ fase: 'cargando', texto: 'Preparando el modelo…' })
  const [seleccion, setSeleccion] = useState<Seleccion | null>(null)
  const [intento, setIntento] = useState(0)
  const [translucido, setTranslucido] = useState(false)
  // Supabase renueva el token cada hora: se usa el último sin volver a descargar el modelo.
  const ultimoToken = useRef(token)
  useEffect(() => { ultimoToken.current = token }, [token])

  useEffect(() => {
    if (!lienzo.current) return
    const nuevo = new VisorIfc(lienzo.current, setSeleccion)
    visor.current = nuevo
    alCrear?.(nuevo)
    return () => {
      alCrear?.(null)
      nuevo.destruir()
      visor.current = null
    }
  }, [alCrear])

  useEffect(() => { visor.current?.verTranslucido(translucido) }, [translucido])

  useEffect(() => {
    if (estado.fase === 'listo' && foco) visor.current?.enfocar([foco])
  }, [estado.fase, foco])

  useEffect(() => {
    const control = new AbortController()
    let espera: number | undefined
    const avisar = (texto: string) => setEstado((actual) =>
      actual.fase === 'procesando' ? actual : { fase: 'cargando', texto })

    async function cargar() {
      avisar('Preparando el modelo…')
      const modelo = enlaces
        ? { ...enlaces, estado: 'lista' }
        : await buildBranchApi.revisionModel(revisionId, ultimoToken.current, control.signal)
      if (modelo.estado === 'error') {
        setEstado({ fase: 'error', texto: 'No pudimos leer este archivo. Revisa el mensaje en Correcciones y vuelve a entregarlo.' })
        return
      }
      if (modelo.estado !== 'lista') {
        setEstado({ fase: 'procesando' })
        espera = window.setTimeout(() => setIntento((valor) => valor + 1), ESPERA_PROCESAMIENTO_MS)
        return
      }
      setEstado({ fase: 'cargando', texto: 'Descargando el IFC…' })
      const sinFallar = <T,>(promesa: Promise<T>) => promesa.catch((error: unknown) => {
        if (control.signal.aborted) throw error
        return null
      })
      const [ifc, geometria] = await Promise.all([
        sinFallar(descargar(modelo.ifc_url, control.signal).then((respuesta) => respuesta.arrayBuffer())),
        modelo.geometria_url
          ? sinFallar(descargar(modelo.geometria_url, control.signal).then((respuesta) => respuesta.json() as Promise<Geometria>))
          : Promise.resolve(null),
      ])
      if (!ifc && !geometria) throw new Error('No se pudo descargar el modelo. Intenta de nuevo.')
      if (control.signal.aborted || !visor.current) return
      setEstado({ fase: 'cargando', texto: 'Generando la geometría 3D…' })
      const origen = await visor.current.cargar({ ifc, geometria, modo: mode })
      if (origen && !control.signal.aborted) setEstado({ fase: 'listo', origen, geometria })
    }

    cargar().catch((error: unknown) => {
      if (control.signal.aborted) return
      setEstado({ fase: 'error', texto: error instanceof Error ? error.message : 'No se pudo mostrar el modelo.' })
    })
    return () => {
      control.abort()
      window.clearTimeout(espera)
    }
  }, [revisionId, mode, intento, enlaces])

  const reintentar = () => {
    setEstado({ fase: 'cargando', texto: 'Preparando el modelo…' })
    setIntento((valor) => valor + 1)
  }

  return <div className="viewer-block">
  <div className="viewer-placeholder viewer-model" aria-busy={estado.fase === 'cargando'}>
    <div className="viewer-canvas" ref={lienzo}
      title="Arrastra para girar, usa la rueda para acercar y haz clic en un elemento para ver sus datos" />
    {estado.fase === 'listo' && <>
      <div className="viewer-tools">
        <button type="button" className="button button-translucido" aria-pressed={translucido}
          title="Permite ver a través del edificio" onClick={() => setTranslucido(!translucido)}>
          <Blend size={18} /> {translucido ? 'Ver sólido' : 'Ver translúcido'}
        </button>
        <button type="button" className="button button-icon" aria-label="Encuadrar el modelo" title="Encuadrar el modelo"
          onClick={() => visor.current?.encuadrar()}><Crosshair size={18} /></button>
      </div>
    </>}
    {estado.fase === 'cargando' && <div className="viewer-caption">
      <span className="pill amber">Cargando</span>
      <p role="status">{estado.texto}</p>
    </div>}
    {estado.fase === 'procesando' && <div className="viewer-caption">
      <span className="pill amber">En procesamiento</span>
      <h2>Estamos leyendo el archivo</h2>
      <p role="status">El modelo aparecerá aquí en un momento.</p>
    </div>}
    {estado.fase === 'error' && <div className="viewer-caption">
      <span className="pill">Sin modelo</span>
      <h2>No pudimos mostrar el modelo</h2>
      <p role="alert">{estado.texto}</p>
      <button type="button" className="button button-outline" onClick={reintentar}><RotateCcw size={16} /> Reintentar</button>
    </div>}
  </div>
  {estado.fase === 'listo' && <div className="viewer-below">
    {mode === 'cambios' && estado.geometria && <Leyenda geometria={estado.geometria} />}
    {seleccion ? <div className="viewer-detail" aria-live="polite"><Ficha seleccion={seleccion} /></div>
      : <p className="record-muted">Arrastra para girar y toca un objeto para saber qué es.</p>}
    {estado.origen === 'cajas' && <p className="record-muted">Vista aproximada: cada objeto se muestra como una caja.</p>}
  </div>}
  </div>
}
