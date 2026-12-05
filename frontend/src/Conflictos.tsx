import { useState } from 'react'
import { Box, Eye } from 'lucide-react'
import {
  buildBranchApi, type Conflicto, type Eleccion, type ElementoResumen, type EstadoFusion, type VistaPrevia,
} from './lib/api'
import { ModelViewer } from './ModelViewer'
import { VisorConflicto } from './VisorConflicto'

const tipos = {
  mismo_elemento: 'Mismo objeto, cambios distintos',
  eliminado_modificado: 'Eliminado contra modificado',
  colision: 'Colisión',
}

const metros = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 3 })

function medida(valor: number[] | null) {
  return valor ? valor.map((v, i) => `${'XYZ'[i]} ${metros.format(v)}`).join(' · ') + ' m' : '—'
}

function propiedades(elemento: ElementoResumen) {
  const planas: Record<string, string> = {}
  for (const [grupo, datos] of Object.entries(elemento.propiedades ?? {})) {
    for (const [nombre, valor] of Object.entries((datos ?? {}) as Record<string, unknown>)) {
      if (nombre !== 'id') planas[`${grupo} · ${nombre}`] = String(valor)
    }
  }
  return planas
}

/** Las filas que distinguen una versión de otra. */
function filas(columnas: (ElementoResumen | null)[]) {
  const valor = (elemento: ElementoResumen | null, leer: (e: ElementoResumen) => string) =>
    elemento ? leer(elemento) : 'No existe'
  const todas = new Set(columnas.flatMap((e) => (e ? Object.keys(propiedades(e)) : [])))
  const campos: [string, (e: ElementoResumen) => string][] = [
    ['Nombre', (e) => e.nombre ?? '—'], ['Tipo', (e) => e.tipo_ifc], ['Nivel', (e) => e.nivel ?? '—'],
    ['Material', (e) => e.material ?? '—'], ['Posición', (e) => medida(e.posicion)],
    ['Tamaño', (e) => medida(e.dimensiones)],
    ...[...todas].map((clave): [string, (e: ElementoResumen) => string] => [clave, (e) => propiedades(e)[clave] ?? '—']),
  ]
  return campos.map(([titulo, leer]) => ({ titulo, valores: columnas.map((e) => valor(e, leer)) }))
    .filter((fila) => new Set(fila.valores).size > 1)
}

function textoOpcion(conflicto: Conflicto, opcion: Eleccion) {
  if (conflicto.tipo === 'colision') {
    if (opcion === 'principal') return 'Dejar el objeto de la principal (no se aplica este cambio de la propuesta)'
    if (opcion === 'rama') return 'Dejar el de la propuesta (el de la principal vuelve a como estaba, o se quita si era nuevo)'
    return 'Conservar ambos: no es una colisión real'
  }
  if (conflicto.tipo === 'eliminado_modificado') {
    const eliminado = opcion === 'principal' ? !conflicto.principal : !conflicto.rama
    return `${eliminado ? 'Eliminarlo' : 'Conservarlo modificado'} (como en ${opcion === 'principal' ? 'la principal' : 'la propuesta'})`
  }
  return opcion === 'principal' ? 'Quedarnos con la versión principal' : 'Quedarnos con la propuesta'
}

function Tarjeta({ estado, conflicto, numero, token, alResolver }: {
  estado: EstadoFusion; conflicto: Conflicto; numero: number; token: string
  alResolver: (estado: EstadoFusion) => void
}) {
  const [ver, setVer] = useState(false)
  const [eleccion, setEleccion] = useState<Eleccion | null>(conflicto.eleccion)
  const [motivo, setMotivo] = useState(conflicto.motivo ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const colision = conflicto.tipo === 'colision'
  const principal = `Principal v${estado.version_principal_numero}`
  const columnas = colision ? [conflicto.rama, conflicto.principal] : [conflicto.base, conflicto.principal, conflicto.rama]
  const titulos = colision ? ['Objeto de la propuesta', `Objeto en ${principal}`] : ['Antes', principal, 'Propuesta']
  const cambiado = eleccion !== conflicto.eleccion || motivo !== (conflicto.motivo ?? '')

  async function guardar() {
    if (!eleccion) return
    if (eleccion === 'ambos' && !motivo.trim()) {
      setError('Explica por qué no es una colisión real.')
      return
    }
    setBusy(true)
    setError('')
    try {
      alResolver(await buildBranchApi.resolveConflict(estado, token, conflicto.clave, eleccion, motivo))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo guardar la elección.')
    } finally {
      setBusy(false)
    }
  }

  return <article className="record-card conflict-card" data-resolved={Boolean(conflicto.eleccion)}>
    <div className="record-heading">
      <div><h4>Conflicto {numero} · {conflicto.titulo}</h4><p className="record-muted">{tipos[conflicto.tipo]}</p></div>
      <span className="record-badge" data-status={conflicto.eleccion ? 'lista' : 'alta'}>
        {conflicto.eleccion ? 'Resuelto' : 'Pendiente'}
      </span>
    </div>
    <p>{conflicto.explicacion}</p>
    <div className="table-scroll"><table className="conflict-table">
      <thead><tr><th scope="col">Dato</th>{titulos.map((t) => <th scope="col" key={t}>{t}</th>)}</tr></thead>
      <tbody>{filas(columnas).map((fila) => <tr key={fila.titulo}>
        <th scope="row">{fila.titulo}</th>{fila.valores.map((v, i) => <td key={i}>{v}</td>)}
      </tr>)}</tbody>
    </table></div>
    <button type="button" className="button button-outline" onClick={() => setVer(!ver)}>
      <Box size={16} /> {ver ? 'Ocultar 3D' : 'Ver las dos versiones en 3D'}
    </button>
    {ver && <VisorConflicto estado={estado} conflicto={conflicto} token={token} />}
    {estado.puede_resolver ? <fieldset className="conflict-choices" disabled={busy}>
      <legend>¿Con cuál nos quedamos?</legend>
      {conflicto.opciones.map((opcion) => <label key={opcion}>
        <input type="radio" name={conflicto.clave} checked={eleccion === opcion} onChange={() => setEleccion(opcion)} />
        {textoOpcion(conflicto, opcion)}
      </label>)}
      <label className="conflict-reason">Motivo{eleccion === 'ambos' ? ' (obligatorio)' : ' (opcional)'}
        <textarea rows={2} maxLength={2000} value={motivo} onChange={(event) => setMotivo(event.target.value)} />
      </label>
      {error && <p className="form-error" role="alert">{error}</p>}
      <button type="button" className="button button-teal" disabled={!eleccion || !cambiado} onClick={() => void guardar()}>
        {busy ? 'Guardando…' : 'Guardar elección'}
      </button>
    </fieldset> : conflicto.eleccion
      ? <p><strong>Elegido:</strong> {textoOpcion(conflicto, conflicto.eleccion)}{conflicto.motivo && ` — ${conflicto.motivo}`}</p>
      : <p className="record-muted">El propietario o un coordinador debe elegir.</p>}
  </article>
}

/** Qué impide fusionar la propuesta y cómo resolverlo. */
export function Conflictos({ estado, token, alCambiar }: {
  estado: EstadoFusion; token: string; alCambiar: (estado: EstadoFusion) => void
}) {
  const [previa, setPrevia] = useState<VistaPrevia | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const total = estado.conflictos.length

  if (!estado.requiere_fusion) {
    return <p className="records-empty">La versión principal no ha cambiado desde que nació la propuesta: no hay conflictos.</p>
  }

  async function previsualizar() {
    setBusy(true)
    setError('')
    try {
      setPrevia(await buildBranchApi.previewMerge(estado.propuesta_id, token))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo generar la vista previa.')
    } finally {
      setBusy(false)
    }
  }

  return <div className="records-list">
    <p className={estado.pendientes ? 'form-error' : 'form-notice'} role="status">
      {!total ? `Sin conflictos: se puede fusionar con la v${estado.version_principal_numero} y se conservan los cambios de ambas.`
        : estado.pendientes ? `${estado.pendientes} de ${total} conflictos sin resolver. No se puede aprobar todavía.`
          : 'Todos los conflictos tienen una elección. Revisa el resultado antes de aprobar.'}
    </p>
    {estado.conflictos.map((conflicto, index) => <Tarjeta
      key={`${estado.rama_revision_id}/${estado.version_principal_id}/${conflicto.clave}`}
      estado={estado} conflicto={conflicto} numero={index + 1} token={token}
      alResolver={(nuevo) => { setPrevia(null); alCambiar(nuevo) }} />)}
    {!estado.pendientes && <>
      <button type="button" className="button button-outline" disabled={busy} onClick={() => void previsualizar()}>
        <Eye size={16} /> {busy ? 'Fusionando…' : 'Previsualizar el modelo fusionado'}
      </button>
      {error && <p className="form-error" role="alert">{error}</p>}
      {previa && <ModelViewer key={previa.ifc_url} revisionId={estado.rama_revision_id} enlaces={previa} token={token} mode="cambios" />}
    </>}
  </div>
}
