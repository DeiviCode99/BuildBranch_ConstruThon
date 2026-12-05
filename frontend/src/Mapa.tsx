import { useEffect, useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { ApiError, buildBranchApi, type Proposal, type ProjectVersion } from './lib/api'

export type TipoEstado = 'decidir' | 'lista' | 'publicada' | 'espera' | 'devuelta' | 'descartada'
export interface Estado { tipo: TipoEstado; texto: string }

/** Una propuesta vista como una línea del mapa. */
export interface Linea {
  id: string; autor: string; titulo: string
  desde: number; hasta?: number
  estado: Estado
}

const LEYENDO = 'Leyendo el archivo…'
const COLORES = ['#1d4ed8', '#b45309', '#7c3aed', '#be185d', '#0f766e', '#4d7c0f', '#9f1239', '#0369a1']

export const colorDe = (nombre: string) =>
  COLORES[[...nombre].reduce((suma, letra) => (suma * 31 + letra.charCodeAt(0)) % 9973, 7) % COLORES.length]

export function Avatar({ nombre }: { nombre: string }) {
  return <span className="avatar" style={{ background: colorDe(nombre) }} aria-hidden="true">{nombre.charAt(0).toUpperCase()}</span>
}

export function Chip({ estado }: { estado: Estado }) {
  return <span className="chip" data-tipo={estado.tipo}>{estado.texto}</span>
}

/**
 * En qué punto está cada propuesta. Para las abiertas se pregunta al servidor si algo
 * obliga a elegir antes de publicar.
 */
export function useLineas(proposals: Proposal[], versions: ProjectVersion[], nombres: Map<string, string>,
  token: string, recarga: number) {
  const [revision, setRevision] = useState<Record<string, Estado>>({})
  const [intento, setIntento] = useState(0)
  // mientras se lee algún archivo se vuelve a preguntar, sin insistir para siempre
  const leyendo = Object.values(revision).some((estado) => estado.texto === LEYENDO)
  useEffect(() => {
    if (!leyendo || intento >= 20) return
    const espera = window.setTimeout(() => setIntento((valor) => valor + 1), 6000)
    return () => window.clearTimeout(espera)
  }, [leyendo, intento])
  const abiertas = proposals.filter((item) => item.estado === 'abierta')
  const clave = abiertas.map((item) => `${item.id}:${item.actualizado_en}`).join() + (versions[0]?.id ?? '')

  useEffect(() => {
    const control = new AbortController()
    for (const propuesta of abiertas) {
      buildBranchApi.merge(propuesta.id, token, control.signal).then((fusion): Estado => fusion.pendientes
        ? { tipo: 'decidir', texto: '⚠ Falta decidir' } : { tipo: 'lista', texto: '✓ Lista para publicar' },
      ).catch((error: unknown): Estado => error instanceof ApiError && error.status === 409
        ? { tipo: 'espera', texto: LEYENDO } : { tipo: 'espera', texto: 'Por revisar' },
      ).then((estado) => {
        if (!control.signal.aborted) setRevision((actual) => ({ ...actual, [propuesta.id]: estado }))
      })
    }
    return () => control.abort()
  }, [clave, token, recarga, intento])

  const numeroDe = new Map(versions.map((version) => [version.id, version.numero]))
  return [...proposals].sort((a, b) => a.numero - b.numero).map((propuesta): Linea => {
    const desde = numeroDe.get(propuesta.base_version_id) ?? 1
    const hasta = propuesta.estado === 'aprobada'
      ? versions.find((version) => version.propuesta_id === propuesta.id)?.numero ?? desde + 1 : undefined
    const estado: Estado = propuesta.estado === 'aprobada' ? { tipo: 'publicada', texto: `Publicada en la versión ${hasta}` }
      : propuesta.estado === 'rechazada' ? { tipo: 'descartada', texto: 'Descartada' }
        : propuesta.estado === 'ajustes' ? { tipo: 'devuelta', texto: '↩ Devuelta para ajustes' }
          : revision[propuesta.id] ?? { tipo: 'espera', texto: 'Comprobando…' }
    return { id: propuesta.id, autor: nombres.get(propuesta.autor_id) ?? 'Alguien del equipo', titulo: propuesta.titulo, desde, hasta, estado }
  })
}

const corto = (texto: string, largo: number) => (texto.length > largo ? texto.slice(0, largo - 1) + '…' : texto)

/** El dibujo: la línea gruesa es el modelo oficial; cada persona sale de una versión. */
export function Mapa({ lineas, ultima, abrir, minimo = 900 }: {
  lineas: Linea[]; ultima: number; abrir?: (id: string) => void; minimo?: number
}) {
  const x = (version: number) => 190 + (version - 1) * 150
  const fin = x(ultima) + 170
  const ancho = Math.max(fin + 250, minimo)
  const alto = 82 + lineas.length * 52
  const versiones = Array.from({ length: ultima }, (_, i) => i + 1)

  return <div className="mapa">
    <svg viewBox={`0 0 ${ancho} ${alto}`} style={{ minWidth: minimo * 0.7, maxWidth: ancho * 0.85 }} role="group" aria-label="Mapa del modelo oficial y las propuestas">
      <text x="0" y="36" fontWeight="700" fontSize="15">Modelo oficial</text>
      <text x="0" y="54" fontSize="12" fill="#594143">lo que vale para todos</text>
      {lineas.map((linea, i) => {
        const y = 96 + i * 52
        const inicio = x(linea.desde) - 10 + (i % 4) * 7
        const color = colorDe(linea.autor)
        const hasta = linea.hasta
        let trazo = `M${inicio} 40 C${inicio} ${y} ${inicio + 10} ${y} ${inicio + 60} ${y}`
        trazo += hasta ? ` L${x(hasta) - 60} ${y} C${x(hasta) - 10} ${y} ${x(hasta)} ${y} ${x(hasta)} 40` : ` L${fin} ${y}`
        const descripcion = `${linea.autor}: ${linea.titulo}. ${linea.estado.texto}`
        return <g key={linea.id} className={abrir ? 'rama rama-activa' : 'rama'} role={abrir ? 'button' : undefined}
          tabIndex={abrir ? 0 : undefined} aria-label={descripcion} onClick={() => abrir?.(linea.id)}
          onKeyDown={(event) => {
            if (abrir && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); abrir(linea.id) }
          }}>
          <title>{descripcion}</title>
          <path d={trazo} fill="none" stroke={color} strokeWidth="5" strokeLinecap="round"
            strokeDasharray={hasta ? undefined : '2 10'} opacity={linea.estado.tipo === 'descartada' ? 0.35 : 1} />
          <circle cx={inicio + 60} cy={y} r="13" fill={color} />
          <text x={inicio + 60} y={y + 5} textAnchor="middle" fill="#fff" fontSize="13" fontWeight="700">{linea.autor.charAt(0).toUpperCase()}</text>
          <text x={inicio + 80} y={hasta ? y + 24 : y - 10} fontSize="13" fontWeight="600" stroke="#fff" strokeWidth="5" paintOrder="stroke">
            {corto(`${linea.autor.split(' ')[0]}: ${linea.titulo}`, 46)}
          </text>
          {!hasta && <g className="rama-estado" data-tipo={linea.estado.tipo}>
            <rect x={fin + 8} y={y - 14} width="190" height="28" rx="14" />
            <text x={fin + 103} y={y + 5} textAnchor="middle" fontSize="12.5" fontWeight="700">{linea.estado.texto}</text>
          </g>}
        </g>
      })}
      {ultima > 0 && <line x1={x(1)} y1="40" x2={x(ultima)} y2="40" stroke="#780026" strokeWidth="10" strokeLinecap="round" />}
      {versiones.map((version) => <g key={version}>
        <circle cx={x(version)} cy="40" r="17" fill={version === ultima ? '#780026' : '#fff'} stroke="#780026" strokeWidth="4" />
        <text x={x(version)} y="45" textAnchor="middle" fontSize="13" fontWeight="700" fill={version === ultima ? '#fff' : '#780026'}>v{version}</text>
        {version === ultima && <text x={x(version)} y="14" textAnchor="middle" fontSize="12" fontWeight="700" fill="#780026">actual</text>}
      </g>)}
    </svg>
  </div>
}

export function Tarjetas({ lineas, abrir, accion = 'Revisar' }: {
  lineas: Linea[]; abrir: (id: string) => void; accion?: string
}) {
  return <ul className="tarjetas">{lineas.map((linea) => <li key={linea.id} className="glass tarjeta-propuesta">
    <div className="tarjeta-autor"><Avatar nombre={linea.autor} /><strong>{linea.autor}</strong><Chip estado={linea.estado} /></div>
    <h3>{linea.titulo}</h3>
    <p className="record-muted">Partió de la versión {linea.desde}</p>
    <button type="button" className="button button-primary" onClick={() => abrir(linea.id)}>{accion} <ArrowRight size={16} /></button>
  </li>)}</ul>
}

/** Acceso rápido a lo pendiente, al lado del modelo. */
export function PanelPropuestas({ lineas, abrir, verTodas }: {
  lineas: Linea[]; abrir: (id: string) => void; verTodas: () => void
}) {
  const orden = [...lineas].sort((a, b) => Number(b.estado.tipo === 'decidir') - Number(a.estado.tipo === 'decidir'))
  return <aside className="glass panel-propuestas" aria-label="Propuestas por revisar">
    <header><h2>Por revisar</h2><span className="contador">{lineas.length}</span></header>
    {!lineas.length ? <p className="record-muted">No hay propuestas pendientes.</p> : <ul>
      {orden.map((linea) => <li key={linea.id}>
        <button type="button" data-tipo={linea.estado.tipo} onClick={() => abrir(linea.id)}>
          <span className="tarjeta-autor"><Avatar nombre={linea.autor} /><strong>{linea.titulo}</strong></span>
          <span className="record-muted">{linea.autor}</span>
          <Chip estado={linea.estado} />
        </button>
      </li>)}
    </ul>}
    <button type="button" className="button button-ver" onClick={verTodas}>Ver todas las propuestas <ArrowRight size={16} /></button>
  </aside>
}

export const sinDecidir = (linea: Linea) => !['publicada', 'descartada'].includes(linea.estado.tipo)
