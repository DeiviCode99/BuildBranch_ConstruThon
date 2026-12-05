/** Cómo se le dicen las cosas a una persona: sin códigos, sin nombres de clase IFC, sin coordenadas. */
import type { ProposalDetail } from './api'

const TIPOS: Record<string, string> = {
  IfcWall: 'Pared', IfcWallStandardCase: 'Pared', IfcColumn: 'Columna', IfcBeam: 'Viga', IfcSlab: 'Losa',
  IfcDoor: 'Puerta', IfcWindow: 'Ventana', IfcRoof: 'Cubierta', IfcStair: 'Escalera',
  IfcPipeSegment: 'Tubería', IfcDuctSegment: 'Ducto',
}

export const tipoObjeto = (tipo: unknown) => (typeof tipo === 'string' && TIPOS[tipo]) || 'Elemento'

/** Limpia textos guardados antes (avisos, cruces) que todavía traen clases IFC o los nombres viejos. */
export function limpiar(texto: string) {
  return texto
    .replace(/ \(Ifc\w+\)/g, '')
    .replace(/\bde la versión principal\b/g, 'del modelo oficial')
    .replace(/\ba la versión principal\b/g, 'al modelo oficial')
    .replace(/\bLa versión principal\b/g, 'El modelo oficial')
    .replace(/\bla versión principal\b/g, 'el modelo oficial')
    .replace(/\bversión principal\b/gi, 'modelo oficial')
    .replace(/quedó desactualizada/g, 'es de antes del último cambio oficial')
}

const DISCIPLINAS: Record<string, string> = {
  arquitectura: 'Arquitectura', estructuras: 'Estructuras', hidrosanitarias: 'Hidrosanitarias',
  electricas: 'Eléctricas', mecanicas: 'Mecánicas', coordinacion: 'Coordinación',
}

export const disciplina = (valor: string) => DISCIPLINAS[valor] ?? valor.charAt(0).toUpperCase() + valor.slice(1)

export const fecha = (valor: string) =>
  new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(valor))

const numero = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 })

export const distancia = (metros: number) =>
  metros >= 0.995 ? `${numero.format(metros)} m` : `${Math.round(metros * 100)} cm`

export const medidas = (valores: number[] | null | undefined) =>
  valores ? `${valores.map((valor) => numero.format(valor)).join(' × ')} m` : '—'

export const separacion = (a: number[], b: number[]) => Math.hypot(...a.map((valor, i) => valor - b[i]))

type Datos = {
  nombre?: string | null; codigo?: string | null; tipo_ifc?: string; nivel?: string | null
  material?: string | null; posicion?: number[] | null; dimensiones?: number[] | null
}

export const nombreObjeto = (datos: Datos | null | undefined) =>
  datos?.nombre || datos?.codigo || `${tipoObjeto(datos?.tipo_ifc)} sin nombre`

export const CLASES = {
  agregado: { titulo: 'Agregado', signo: '+', color: '#006a63' },
  eliminado: { titulo: 'Eliminado', signo: '−', color: '#b91c1c' },
  movido: { titulo: 'Movido', signo: '→', color: '#1d4ed8' },
  redimensionado: { titulo: 'Cambió de tamaño', signo: '↔', color: '#7c3aed' },
  datos: { titulo: 'Cambió material o datos', signo: '✎', color: '#b45309' },
} as const

export type Clase = keyof typeof CLASES

export interface CambioLegible {
  id: string; nombre: string; nivel: string; clases: Clase[]; frases: string[]
}

export function cambioLegible(cambio: ProposalDetail['cambios'][number]): CambioLegible {
  const antes = cambio.propiedades.antes as Datos | null | undefined
  const despues = cambio.propiedades.despues as Datos | null | undefined
  const actual = despues ?? antes
  const marcadas = cambio.propiedades.clases as Clase[] | undefined
  const clases: Clase[] = cambio.tipo !== 'modificado' ? [cambio.tipo as Clase]
    : marcadas?.length ? marcadas : ['datos']
  const frases = clases.map((clase) => {
    if (clase === 'agregado') {
      return `Es nuevo${despues?.material ? `, de ${despues.material.toLowerCase()}` : ''}. Mide ${medidas(despues?.dimensiones)}.`
    }
    if (clase === 'eliminado') return 'Se quitó del modelo.'
    if (clase === 'movido') {
      return antes?.posicion && despues?.posicion
        ? `Se movió ${distancia(separacion(antes.posicion, despues.posicion))}.` : 'Se movió.'
    }
    if (clase === 'redimensionado') return `Antes medía ${medidas(antes?.dimensiones)}; ahora ${medidas(despues?.dimensiones)}.`
    return antes?.material !== despues?.material
      ? `Cambió de ${antes?.material ?? 'sin material'} a ${despues?.material ?? 'sin material'}.`
      : 'Cambiaron datos del objeto, sin moverlo.'
  })
  return { id: cambio.global_id, nombre: nombreObjeto(actual), nivel: actual?.nivel || 'Sin piso asignado', clases, frases }
}
