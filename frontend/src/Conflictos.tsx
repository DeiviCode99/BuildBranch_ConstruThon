import { useState } from 'react'
import { Box } from 'lucide-react'
import {
  buildBranchApi, type Conflicto, type Eleccion, type ElementoResumen, type EstadoFusion,
} from './lib/api'
import { distancia, limpiar, medidas, nombreObjeto, separacion, tipoObjeto } from './lib/palabras'

/** Las filas que distinguen una versión de otra, dichas sin coordenadas. */
function filas(columnas: (ElementoResumen | null)[], referencia: ElementoResumen | null) {
  const propiedades = (elemento: ElementoResumen) => {
    const planas: Record<string, string> = {}
    for (const datos of Object.values(elemento.propiedades ?? {})) {
      for (const [nombre, valor] of Object.entries((datos ?? {}) as Record<string, unknown>)) {
        if (nombre !== 'id') planas[nombre] = String(valor)
      }
    }
    return planas
  }
  const extra = new Set(columnas.flatMap((e) => (e ? Object.keys(propiedades(e)) : [])))
  const lugar = (e: ElementoResumen) => {
    if (!referencia?.posicion || !e.posicion) return '—'
    const movido = separacion(referencia.posicion, e.posicion)
    return movido < 0.01 ? 'Donde estaba' : `A ${distancia(movido)} de donde estaba`
  }
  const campos: [string, (e: ElementoResumen) => string][] = [
    ['Qué es', (e) => tipoObjeto(e.tipo_ifc)], ['Piso', (e) => e.nivel ?? '—'], ['Material', (e) => e.material ?? '—'],
    ...(referencia ? [['Ubicación', lugar] as [string, (e: ElementoResumen) => string]] : []),
    ['Tamaño', (e) => medidas(e.dimensiones)],
    ...[...extra].map((clave): [string, (e: ElementoResumen) => string] => [clave, (e) => propiedades(e)[clave] ?? '—']),
  ]
  return campos.map(([titulo, leer]) => ({ titulo, valores: columnas.map((e) => (e ? leer(e) : 'No existe')) }))
    .filter((fila) => new Set(fila.valores).size > 1)
}

function opcionEnPalabras(conflicto: Conflicto, opcion: Eleccion, autor: string): [string, string] {
  if (conflicto.tipo === 'colision') {
    const nuevo = nombreObjeto(conflicto.rama)
    const oficial = nombreObjeto(conflicto.principal)
    if (opcion === 'principal') return [`Quedarnos con ${oficial}`, `${nuevo} no se agrega ni se mueve.`]
    if (opcion === 'rama') return [`Quedarnos con ${nuevo}`, `${oficial} vuelve a como estaba antes, o se quita si era nuevo.`]
    return ['Dejar los dos', 'Solo si en la obra no se chocan. Debes explicar por qué.']
  }
  if (conflicto.tipo === 'eliminado_modificado') {
    if (!conflicto.rama) {
      return opcion === 'principal' ? ['Conservarlo', 'Se queda como está en el modelo oficial.']
        : ['Eliminarlo', `Se quita, como propone ${autor}.`]
    }
    return opcion === 'principal' ? ['Dejarlo eliminado', 'Se queda como está en el modelo oficial.']
      : ['Recuperarlo', `Vuelve, como lo propone ${autor}.`]
  }
  return opcion === 'principal' ? ['Como está en el modelo oficial', 'Este cambio de la propuesta no se aplica.']
    : [`Como lo propone ${autor}`, 'Reemplaza lo que hay en el modelo oficial.']
}

const QUE_PASA: Record<Conflicto['tipo'], string> = {
  mismo_elemento: 'Los dos cambiaron el mismo objeto',
  eliminado_modificado: 'Uno lo eliminó y el otro lo cambió',
  colision: 'Dos objetos ocupan el mismo espacio',
}

function Tarjeta({ estado, conflicto, autor, token, viendo, ver, alResolver }: {
  estado: EstadoFusion; conflicto: Conflicto; autor: string; token: string
  viendo: boolean; ver: () => void; alResolver: (estado: EstadoFusion) => void
}) {
  const [eleccion, setEleccion] = useState<Eleccion | null>(conflicto.eleccion)
  const [motivo, setMotivo] = useState(conflicto.motivo ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const colision = conflicto.tipo === 'colision'
  const columnas = colision ? [conflicto.rama, conflicto.principal] : [conflicto.base, conflicto.principal, conflicto.rama]
  const titulos = colision ? ['Lo nuevo', 'Lo que ya está'] : ['Antes', 'Oficial', 'Propuesta']

  async function guardar(valor: Eleccion) {
    setBusy(true)
    setError('')
    try {
      alResolver(await buildBranchApi.resolveConflict(estado, token, conflicto.clave, valor, motivo))
    } catch (reason) {
      setEleccion(conflicto.eleccion)
      setError(reason instanceof Error ? reason.message : 'No se pudo guardar la elección.')
    } finally {
      setBusy(false)
    }
  }

  function elegir(opcion: Eleccion) {
    setEleccion(opcion)
    if (opcion !== 'ambos') void guardar(opcion)
  }

  return <article className="decision" data-resuelta={Boolean(conflicto.eleccion)}>
    <div className="record-heading">
      <div><p className="record-muted">{QUE_PASA[conflicto.tipo]}</p><h4>{limpiar(conflicto.titulo)}</h4></div>
      <button type="button" className="button button-ver" aria-pressed={viendo} onClick={ver}>
        <Box size={16} /> {viendo ? 'Mostrándose en el 3D' : 'Verlo en el 3D'}
      </button>
    </div>
    <p>{limpiar(conflicto.explicacion)}</p>
    {estado.puede_resolver ? <fieldset className="opciones" disabled={busy}>
      <legend>¿Qué se queda?</legend>
      {conflicto.opciones.map((opcion) => {
        const [titulo, detalle] = opcionEnPalabras(conflicto, opcion, autor)
        const elegida = eleccion === opcion
        return <button key={opcion} type="button" className="opcion" data-opcion={opcion} aria-pressed={elegida} onClick={() => elegir(opcion)}>
          <strong>{elegida && conflicto.eleccion === opcion ? '✓ ' : ''}{titulo}</strong><span>{detalle}</span>
        </button>
      })}
      {eleccion === 'ambos' && <>
        <label>¿Por qué no se chocan?
          <textarea rows={2} maxLength={2000} value={motivo} onChange={(event) => setMotivo(event.target.value)} />
        </label>
        <button type="button" className="button button-teal" disabled={!motivo.trim()} onClick={() => void guardar('ambos')}>
          {busy ? 'Guardando…' : 'Dejar los dos'}
        </button>
      </>}
      {busy && <p role="status">Guardando…</p>}
    </fieldset> : conflicto.eleccion
      ? <p><strong>Se eligió:</strong> {opcionEnPalabras(conflicto, conflicto.eleccion, autor)[0]}{conflicto.motivo && ` — ${conflicto.motivo}`}</p>
      : <p className="record-muted">Esto lo elige el propietario o un coordinador.</p>}
    {error && <p className="form-error" role="alert">{error}</p>}
    <details className="mas-detalles">
      <summary>Comparar los datos</summary>
      <div className="table-scroll"><table className="conflict-table">
        <thead><tr><th scope="col">Dato</th>{titulos.map((t) => <th scope="col" key={t}>{t}</th>)}</tr></thead>
        <tbody>
          {colision && <tr><th scope="row">Nombre</th>{columnas.map((e, i) => <td key={i}>{nombreObjeto(e)}</td>)}</tr>}
          {filas(columnas, colision ? null : conflicto.base).map((fila) => <tr key={fila.titulo}>
            <th scope="row">{fila.titulo}</th>{fila.valores.map((v, i) => <td key={i}>{v}</td>)}
          </tr>)}
        </tbody>
      </table></div>
    </details>
  </article>
}

/** Lo que hay que elegir antes de poder publicar. */
export function Conflictos({ estado, autor, token, viendo, ver, alCambiar }: {
  estado: EstadoFusion; autor: string; token: string
  viendo: string | null; ver: (clave: string) => void; alCambiar: (estado: EstadoFusion) => void
}) {
  if (!estado.conflictos.length) {
    return <p className="record-muted">No hay nada que elegir. Al publicar se conserva todo lo que ya está en el modelo oficial.</p>
  }
  return <div className="records-list">{estado.conflictos.map((conflicto) => <Tarjeta
    key={`${estado.rama_revision_id}/${estado.version_principal_id}/${conflicto.clave}`}
    estado={estado} conflicto={conflicto} autor={autor} token={token}
    viendo={viendo === conflicto.clave} ver={() => ver(conflicto.clave)} alResolver={alCambiar} />)}</div>
}
