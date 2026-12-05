import { buildBranchApi } from './api'

/** Baja el IFC de una versión con un nombre que se entienda. */
export async function descargarRevision(revisionId: string, token: string, proyecto: string, numero: number) {
  const model = await buildBranchApi.revisionModel(revisionId, token)
  const url = new URL(model.ifc_url)
  const nombre = proyecto.replace(/[^\p{L}\p{N}_-]+/gu, '-').replace(/^-+|-+$/g, '') || 'proyecto'
  url.searchParams.set('download', `${nombre}-v${numero}.ifc`)
  const link = document.createElement('a')
  link.href = url.href
  link.referrerPolicy = 'no-referrer'
  document.body.append(link)
  link.click()
  link.remove()
}
