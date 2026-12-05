import { useState } from 'react'
import { ArrowLeft, ArrowRight, X } from 'lucide-react'
import { colorDe, Mapa, type Linea } from './Mapa'

const GRIS = '#78716c'
const OFICIAL = '#780026'

interface Pared { x: number; color: string; texto: string; hueco?: boolean }

/** El edificio visto desde arriba, para que cada paso se vea además de leerse. */
function Plano({ paredes, descripcion }: { paredes: Pared[]; descripcion: string }) {
  return <svg className="historia-plano" viewBox="-14 -14 628 428" role="img" aria-label={descripcion}>
    <rect x="0" y="0" width="600" height="400" fill="#fff" stroke="#8c7072" strokeWidth="10" />
    {[[15, 15], [290, 15], [565, 15], [15, 365], [290, 365], [565, 365]].map(([x, y]) =>
      <rect key={`${x}-${y}`} x={x} y={y} width="20" height="20" fill="#a8a29e" />)}
    {paredes.map((pared) => <g key={pared.texto}>
      <rect x={pared.x * 50} y="75" width="9" height="200" rx="3" fill={pared.hueco ? 'none' : pared.color}
        stroke={pared.color} strokeWidth={pared.hueco ? 3 : 1} strokeDasharray={pared.hueco ? '7 5' : undefined} />
      <text x={pared.x * 50 + 4} y={pared.hueco ? 300 : 62} textAnchor="middle" fontSize="20" fontWeight="700" fill={pared.color}>{pared.texto}</text>
    </g>)}
  </svg>
}

const abierta = (autor: string, titulo: string, texto = 'Por revisar', tipo: Linea['estado']['tipo'] = 'espera'): Linea =>
  ({ id: autor, autor, titulo, desde: 1, estado: { tipo, texto } })
const publicada = (autor: string, titulo: string, hasta: number): Linea =>
  ({ id: autor, autor, titulo, desde: 1, hasta, estado: { tipo: 'publicada', texto: 'Publicada' } })

const ana = colorDe('Ana')
const luis = colorDe('Luis')

const PASOS: { titulo: string; texto: string; version: number; lineas: Linea[]; paredes: Pared[] }[] = [
  { titulo: 'Hay un solo modelo oficial', version: 1, lineas: [],
    texto: 'Es el que vale para todo el equipo y para la obra. Hoy está en la versión 1.',
    paredes: [{ x: 4, color: GRIS, texto: 'Pared' }] },
  { titulo: 'Cada persona trabaja en su propia copia', version: 1,
    texto: 'Ana y Luis descargan la versión 1. Pueden cambiar lo que quieran sin afectar a nadie.',
    lineas: [abierta('Ana', 'su copia', 'Trabajando'), abierta('Luis', 'su copia', 'Trabajando')],
    paredes: [{ x: 4, color: GRIS, texto: 'Pared' }] },
  { titulo: 'Entregan su propuesta', version: 1,
    texto: 'Ana mueve la pared hacia la derecha y Luis mueve la misma pared hacia la izquierda. El modelo oficial todavía no cambia.',
    lineas: [abierta('Ana', 'pared a la derecha'), abierta('Luis', 'pared a la izquierda')],
    paredes: [{ x: 4, color: GRIS, texto: 'Oficial', hueco: true }, { x: 6, color: ana, texto: 'Ana' }, { x: 2, color: luis, texto: 'Luis' }] },
  { titulo: 'Se publica la de Ana', version: 2,
    texto: 'La coordinación la revisa y la publica. Nace la versión 2: la pared oficial queda donde Ana la puso.',
    lineas: [publicada('Ana', 'publicada', 2), abierta('Luis', 'pared a la izquierda')],
    paredes: [{ x: 6, color: OFICIAL, texto: 'Oficial' }, { x: 2, color: luis, texto: 'Luis' }] },
  { titulo: 'Luis tocó lo mismo: hay que elegir', version: 2,
    texto: 'El sistema no decide solo ni borra el trabajo de nadie. Pregunta: ¿la pared de Ana o la de Luis?',
    lineas: [publicada('Ana', 'publicada', 2), abierta('Luis', 'la misma pared', '⚠ Falta decidir', 'decidir')],
    paredes: [{ x: 6, color: OFICIAL, texto: '¿Esta?' }, { x: 2, color: luis, texto: '¿O esta?' }] },
  { titulo: 'Se elige y se publica', version: 3,
    texto: 'Se escoge la de Luis. Nace la versión 3, que conserva todo lo demás que ya estaba publicado.',
    lineas: [publicada('Ana', 'publicada', 2), publicada('Luis', 'publicada', 3)],
    paredes: [{ x: 2, color: OFICIAL, texto: 'Oficial' }] },
]

export function Historia({ cerrar }: { cerrar: () => void }) {
  const [paso, setPaso] = useState(0)
  const actual = PASOS[paso]

  return <div className="modal-backdrop">
    <section className="glass dialog historia" role="dialog" aria-modal="true" aria-labelledby="historia-titulo">
      <header><h2 id="historia-titulo">Cómo trabaja el equipo</h2>
        <button type="button" className="button button-icon" aria-label="Cerrar la explicación" onClick={cerrar}><X size={20} /></button>
      </header>
      <div className="historia-puntos" aria-hidden="true">
        {PASOS.map((item, i) => <span key={item.titulo} data-hecho={i <= paso} />)}
      </div>
      <div className="historia-relato" aria-live="polite">
        <h3>{paso + 1}. {actual.titulo}</h3><p>{actual.texto}</p>
      </div>
      <div className="historia-dibujos">
        <Mapa lineas={actual.lineas} ultima={actual.version} minimo={600} />
        <figure>
          <Plano paredes={actual.paredes} descripcion={actual.texto} />
          <figcaption className="record-muted">El edificio visto desde arriba.</figcaption>
        </figure>
      </div>
      <footer>
        <button type="button" className="button button-outline" disabled={!paso} onClick={() => setPaso(paso - 1)}>
          <ArrowLeft size={16} /> Anterior
        </button>
        <span className="record-muted">Paso {paso + 1} de {PASOS.length}</span>
        <button type="button" className="button button-primary"
          onClick={() => (paso < PASOS.length - 1 ? setPaso(paso + 1) : cerrar())}>
          {paso < PASOS.length - 1 ? 'Siguiente' : 'Entendido'} <ArrowRight size={16} />
        </button>
      </footer>
    </section>
  </div>
}

/** Pregunta una sola vez a cada cuenta si quiere la explicación. */
export function Bienvenida({ cuenta, verHistoria }: { cuenta: string; verHistoria: () => void }) {
  const clave = `buildbranch-bienvenida:${cuenta}`
  const [visible, setVisible] = useState(() => !localStorage.getItem(clave))
  if (!visible) return null

  function responder(quiere: boolean) {
    localStorage.setItem(clave, quiere ? 'vista' : 'omitida')
    setVisible(false)
    if (quiere) verHistoria()
  }

  return <div className="modal-backdrop">
    <section className="glass dialog" role="dialog" aria-modal="true" aria-labelledby="bienvenida-titulo">
      <h2 id="bienvenida-titulo">¿Es tu primera vez?</h2>
      <p>En un minuto te mostramos cómo varias personas cambian el mismo edificio sin pisarse el trabajo.</p>
      <p className="record-muted">Si la omites, puedes verla cuando quieras en <strong>Mis proyectos</strong>, con el botón <strong>¿Cómo funciona?</strong></p>
      <div className="record-links">
        <button type="button" className="button button-primary" onClick={() => responder(true)}>Sí, muéstrame</button>
        <button type="button" className="button button-outline" onClick={() => responder(false)}>Ahora no</button>
      </div>
    </section>
  </div>
}
