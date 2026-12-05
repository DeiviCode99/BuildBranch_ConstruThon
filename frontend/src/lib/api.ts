export interface Project {
  id: string
  nombre: string
  descripcion?: string | null
  version_principal_id?: string | null
  archivado?: boolean
  mi_rol?: string
  mi_disciplina?: string
  propuestas_abiertas?: number
  choques_abiertos?: number
  creado_en?: string
}

export interface Proposal {
  id: string
  proyecto_id: string
  numero: number
  titulo: string
  autor_id: string
  disciplina: string
  base_version_id: string
  estado: string
  desactualizada: boolean
  creado_en: string
  actualizado_en?: string
}

export interface ClashRevision {
  id: string
  numero: number
  estado: string
  propuesta: Pick<Proposal, 'id' | 'numero' | 'titulo'> | null
}

export interface Clash {
  id: string
  revision_a: string
  revision_b: string
  global_id: string
  severidad: string
  regla: string
  propiedades: Record<string, unknown>
  explicacion?: string | null
  estado: string
  creado_en: string
  revision_a_detalle?: ClashRevision | null
  revision_b_detalle?: ClashRevision | null
}

export interface ProjectVersion {
  id: string
  numero: number
  revision_id: string
  aprobada_por?: string | null
  aprobada_en: string
}

export interface ProposalCreated {
  propuesta: Proposal
  revision: {
    id: string
    proyecto_id: string
    propuesta_id?: string | null
    numero: number
    estado: string
    creado_en: string
  }
}

export interface Revision {
  id: string
  proyecto_id: string
  propuesta_id?: string | null
  numero: number
  estado: string
  mensaje?: string | null
  error?: string | null
  creado_en: string
}

export interface ProposalDetail {
  propuesta: Proposal
  revisiones: Revision[]
  cambios: { global_id: string; tipo: string; propiedades: Record<string, unknown> }[]
  choques: Clash[]
  decisiones: { id: string; tipo: string; comentario?: string | null; fecha: string }[]
}

export interface ProjectComment {
  id: string
  propuesta_id?: string | null
  global_id?: string | null
  autor_id: string
  texto: string
  creado_en: string
}

export interface Notice {
  id: string
  proyecto_id?: string | null
  tipo: string
  titulo: string
  texto?: string | null
  enlace?: string | null
  leido: boolean
  creado_en: string
}

export interface ProjectMember {
  usuario_id: string
  nombre: string
  rol: string
  disciplina: string
  empresa?: string | null
}

export interface AssistantReference {
  id: string
  tipo: 'propuesta' | 'version' | 'choque'
  numero: number | null
  titulo: string
}

export interface AssistantMessage {
  id: string
  rol: 'usuario' | 'asistente'
  texto: string
  referencias: AssistantReference[]
}

/** Enlaces firmados (vencen en unos minutos) al IFC y a geometria.json de una revisión. */
export interface RevisionModel {
  revision_id: string
  estado: string
  ifc_url: string
  geometria_url: string | null
  vence_en_segundos: number
}

const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')

export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message)
  }
}

async function request<T>(path: string, token?: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  if (token) headers.set('Authorization', 'Bearer ' + token)

  const response = await fetch(API_URL + path, { ...init, headers })
  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = await response.json() as { detail?: string | { msg?: string }[] }
      if (typeof body.detail === 'string') detail = body.detail
      if (Array.isArray(body.detail)) detail = body.detail.map((item) => item.msg || 'Dato inválido').join(', ')
    } catch {
      // Keep the HTTP status text when the response is not JSON.
    }
    throw new ApiError(response.status, detail || 'Error de conexión con BuildBranch')
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const buildBranchApi = {
  health: () => request<{ estado: string }>('/health'),
  me: (token: string) => request<{ id: string; correo?: string | null }>('/yo', token),
  projects: (token: string) => request<Project[]>('/proyectos', token),
  createProject: (token: string, nombre: string, descripcion: string) =>
    request<Project>('/proyectos', token, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nombre, descripcion: descripcion || null }),
    }),
  project: (id: string, token: string) => request<Project>('/proyectos/' + id, token),
  updateProject: (id: string, token: string, nombre: string, descripcion: string) =>
    request<Project>('/proyectos/' + id, token, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nombre, descripcion: descripcion || null }),
    }),
  deleteProject: (id: string, token: string) =>
    request<{ archivos_pendientes: number }>('/proyectos/' + id, token, { method: 'DELETE' }),
  members: (id: string, token: string, signal?: AbortSignal) =>
    request<ProjectMember[]>('/proyectos/' + id + '/miembros', token, { signal }),
  assistantHistory: (id: string, token: string, signal?: AbortSignal) =>
    request<AssistantMessage[]>('/proyectos/' + id + '/asistente', token, { signal }),
  askAssistant: (id: string, token: string, mensaje: string, signal?: AbortSignal) =>
    request<{ respuesta: string; referencias: AssistantReference[] }>('/proyectos/' + id + '/asistente', token, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mensaje }),
      signal,
    }),
  proposals: (projectId: string, token: string) =>
    request<Proposal[]>('/proyectos/' + projectId + '/propuestas', token),
  uploadInitialVersion: (projectId: string, token: string, file: File, message: string) => {
    const form = new FormData()
    form.set('archivo', file)
    if (message.trim()) form.set('mensaje', message.trim())
    return request<Revision>('/proyectos/' + projectId + '/versiones', token, {
      method: 'POST',
      body: form,
    })
  },
  createProposal: (projectId: string, token: string, title: string, file: File, message: string) => {
    const form = new FormData()
    form.set('titulo', title)
    form.set('archivo', file)
    if (message.trim()) form.set('mensaje', message.trim())
    return request<ProposalCreated>('/proyectos/' + projectId + '/propuestas', token, {
      method: 'POST',
      body: form,
    })
  },
  proposal: (id: string, token: string, signal?: AbortSignal) =>
    request<ProposalDetail>('/propuestas/' + id, token, { signal }),
  uploadRevision: (id: string, token: string, archivo: File, mensaje: string) => {
    const body = new FormData()
    body.set('archivo', archivo)
    if (mensaje.trim()) body.set('mensaje', mensaje.trim())
    return request<Revision>('/propuestas/' + id + '/revisiones', token, { method: 'POST', body })
  },
  reprocessRevision: (id: string, token: string) =>
    request<Revision>('/revisiones/' + id + '/procesar', token, { method: 'POST' }),
  decideProposal: (id: string, token: string, tipo: 'aprobacion' | 'ajustes' | 'rechazo', comentario?: string) =>
    request<{ decision: { tipo: string }; propuesta: Proposal; version_nueva?: number | null }>('/propuestas/' + id + '/decision', token, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tipo, comentario: comentario || null }),
    }),
  clashes: (projectId: string, token: string) =>
    request<Clash[]>('/proyectos/' + projectId + '/choques', token),
  versions: (projectId: string, token: string) =>
    request<ProjectVersion[]>('/proyectos/' + projectId + '/versiones', token),
  revisionModel: (revisionId: string, token: string, signal?: AbortSignal) =>
    request<RevisionModel>('/revisiones/' + revisionId + '/modelo', token, { signal }),
  comments: (projectId: string, token: string, proposalId: string) =>
    request<ProjectComment[]>('/proyectos/' + projectId + '/comentarios?propuesta_id=' + encodeURIComponent(proposalId), token),
  createComment: (projectId: string, token: string, proposalId: string, texto: string) =>
    request<ProjectComment>('/proyectos/' + projectId + '/comentarios', token, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ propuesta_id: proposalId, texto }),
    }),
  notices: (token: string) => request<Notice[]>('/avisos', token),
  markNoticesRead: (token: string, ids?: string[]) =>
    request<{ marcados: number }>('/avisos/leer', token, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(ids?.length ? { ids } : {}),
    }),
}
