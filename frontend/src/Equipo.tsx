import { useEffect, useState, type FormEvent } from 'react'
import { Copy, Mail, Send, Trash2, UserPlus, X } from 'lucide-react'
import { buildBranchApi, type Invitation, type ProjectMember } from './lib/api'
import { roleName } from './DesignShell'
import { disciplina as especialidad } from './lib/palabras'

const ROLES = ['coordinador', 'colaborador', 'lector']
const DISCIPLINAS = ['arquitectura', 'estructuras', 'hidrosanitarias', 'electricas', 'mecanicas', 'coordinacion']
const CLAVE = 'buildbranch-invitacion'

/** Guarda el código del enlace /invitaciones/{codigo} para usarlo después de iniciar sesión. */
export function recordarInvitacion() {
  const codigo = window.location.pathname.match(/^\/invitaciones\/([\w-]+)\/?$/)?.[1]
  if (codigo) {
    localStorage.setItem(CLAVE, codigo)
    window.history.replaceState(null, '', '/')
  }
}

export const invitacionPendiente = () => localStorage.getItem(CLAVE)

export function AceptarInvitacion({ token, correo, alAceptar }: {
  token: string; correo: string; alAceptar: (projectId: string) => void
}) {
  const [codigo, setCodigo] = useState(invitacionPendiente)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  if (!codigo) return null

  function descartar() {
    localStorage.removeItem(CLAVE)
    setCodigo(null)
  }

  async function aceptar() {
    setBusy(true)
    setError('')
    try {
      const { proyecto_id } = await buildBranchApi.acceptInvitation(codigo!, token)
      descartar()
      alAceptar(proyecto_id)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo aceptar la invitación.')
    } finally {
      setBusy(false)
    }
  }

  return <div className="modal-backdrop">
    <div className="glass dialog" role="dialog" aria-modal="true" aria-labelledby="invite-title">
      <header><h2 id="invite-title">Tienes una invitación</h2>
        <button type="button" className="button button-icon" aria-label="Cerrar" onClick={descartar}><X size={20} /></button>
      </header>
      <p>Te invitaron a un proyecto de BuildBranch. Entraste como <strong>{correo}</strong>.</p>
      {error && <p className="form-error" role="alert">{error}</p>}
      <button type="button" className="button button-primary" disabled={busy} onClick={() => void aceptar()}>
        {busy ? 'Uniéndote…' : 'Aceptar invitación'}
      </button>
    </div>
  </div>
}

const enlaceDe = (invitacion: Invitation) => `${window.location.origin}/invitaciones/${invitacion.codigo}`

/** Si el servidor no pudo enviar el correo: abre el correo de quien invita con el mensaje listo. */
const correoDe = (invitacion: Invitation) => `mailto:${invitacion.correo}?subject=${encodeURIComponent(
  'Te invitaron a un proyecto en BuildBranch')}&body=${encodeURIComponent(
  `Hola,\n\nTe invito a unirte a mi proyecto en BuildBranch. Acepta la invitación con este enlace:\n${enlaceDe(invitacion)}\n\n`
  + `Entra o crea tu cuenta con este mismo correo (${invitacion.correo}).`)}`

/** El equipo del proyecto. Cada rol ve solo lo que puede hacer; la API lo vuelve a validar. */
export function Equipo({ projectId, token, role, accountId, archived }: {
  projectId: string; token: string; role?: string; accountId: string; archived?: boolean
}) {
  const [members, setMembers] = useState<ProjectMember[] | null>(null)
  const [invitations, setInvitations] = useState<Invitation[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [version, setVersion] = useState(0)
  const [sinCorreo, setSinCorreo] = useState<Invitation | null>(null)
  const isOwner = role === 'propietario' && !archived
  const canInvite = (role === 'propietario' || role === 'coordinador') && !archived
  const roles = role === 'propietario' ? ROLES : ROLES.filter((item) => item !== 'coordinador')

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      buildBranchApi.members(projectId, token, controller.signal),
      canInvite ? buildBranchApi.invitations(projectId, token, controller.signal) : Promise.resolve([]),
    ]).then(([nextMembers, nextInvitations]) => {
      setMembers(nextMembers)
      setInvitations(nextInvitations)
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'No se pudo cargar el equipo.')
    })
    return () => controller.abort()
  }, [projectId, token, canInvite, version])

  async function run(action: () => Promise<string>) {
    setBusy(true)
    setError('')
    setNotice('')
    setSinCorreo(null)
    try {
      setNotice(await action())
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo completar la acción.')
    } finally {
      setBusy(false)
      setVersion((value) => value + 1)
    }
  }

  async function copy(invitation: Invitation) {
    try {
      await navigator.clipboard.writeText(enlaceDe(invitation))
      setNotice('Enlace copiado.')
    } catch {
      setNotice('Copia este enlace: ' + enlaceDe(invitation))
    }
  }

  function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    void run(async () => {
      const created = await buildBranchApi.invite(projectId, token, String(fields.get('correo')).trim(),
        String(fields.get('rol')), String(fields.get('disciplina')).trim(), fields.get('enviar') === 'on')
      form.reset()
      if (created.correo_enviado) return `Invitación enviada a ${created.correo}.`
      if (created.correo_enviado === false) {
        setSinCorreo(created)
        return `Invitación creada, pero el correo no salió: ${created.motivo_correo ?? 'error desconocido'}. `
          + `Envía este enlace a ${created.correo}: ${enlaceDe(created)}`
      }
      return `Invitación creada. Envía este enlace a ${created.correo}: ${enlaceDe(created)}`
    })
  }

  function send(invitation: Invitation) {
    void run(async () => {
      try {
        await buildBranchApi.sendInvitation(projectId, token, invitation.id)
      } catch (reason) {
        setSinCorreo(invitation)
        throw reason
      }
      return `Invitación enviada a ${invitation.correo}.`
    })
  }

  if (!members) return error ? <p role="alert">{error}</p> : <p role="status">Cargando equipo…</p>

  return <div className="records-list">
    {error && <p className="form-error" role="alert">{error}</p>}
    {notice && <p className="form-notice" role="status">{notice}</p>}
    {sinCorreo && <div className="record-links">
      <a className="button button-outline" href={correoDe(sinCorreo)}><Mail size={16} /> Enviarla desde mi correo</a>
    </div>}
    {canInvite && <form className="record-card invite-form" onSubmit={invite}>
      <label>Correo<input name="correo" type="email" required placeholder="nombre@empresa.com" /></label>
      <label>Rol<select name="rol" defaultValue="colaborador">
        {roles.map((item) => <option key={item} value={item}>{roleName(item)}</option>)}
      </select></label>
      <label>Especialidad<input name="disciplina" list="disciplinas" required maxLength={50} /></label>
      <button className="button button-primary" disabled={busy}><UserPlus size={17} /> Invitar</button>
      <label className="invite-enviar"><input name="enviar" type="checkbox" defaultChecked />
        Enviarle la invitación por correo</label>
    </form>}
    <datalist id="disciplinas">{DISCIPLINAS.map((item) => <option key={item} value={item} />)}</datalist>

    <ul className="member-list">{members.map((member) => {
      const editable = isOwner && member.usuario_id !== accountId
      return <li key={`${member.usuario_id}/${member.rol}/${member.disciplina}`}>
        <div><strong>{member.nombre}</strong>
          <p>{member.correo} · {especialidad(member.disciplina)}{member.empresa && ` · ${member.empresa}`}</p></div>
        {editable ? <div className="member-actions">
          <select aria-label={`Rol de ${member.nombre}`} defaultValue={member.rol} disabled={busy}
            onChange={(event) => void run(async () => {
              await buildBranchApi.updateMember(projectId, token, member.usuario_id, { rol: event.target.value })
              return 'Rol actualizado.'
            })}>
            {ROLES.map((item) => <option key={item} value={item}>{roleName(item)}</option>)}
          </select>
          <input aria-label={`Disciplina de ${member.nombre}`} list="disciplinas" defaultValue={member.disciplina}
            disabled={busy} maxLength={50} onBlur={(event) => {
              const disciplina = event.target.value.trim()
              if (disciplina && disciplina !== member.disciplina) void run(async () => {
                await buildBranchApi.updateMember(projectId, token, member.usuario_id, { disciplina })
                return 'Disciplina actualizada.'
              })
            }} />
          <button type="button" className="button button-icon" aria-label={`Quitar a ${member.nombre}`} disabled={busy}
            onClick={() => {
              if (window.confirm(`¿Quitar a ${member.nombre} del proyecto?`)) void run(async () => {
                await buildBranchApi.removeMember(projectId, token, member.usuario_id)
                return `${member.nombre} salió del proyecto.`
              })
            }}><Trash2 size={17} /></button>
        </div> : <span className="pill">{roleName(member.rol)}</span>}
      </li>
    })}</ul>

    {canInvite && invitations.length > 0 && <>
      <h3>Invitaciones pendientes</h3>
      <ul className="member-list">{invitations.map((invitation) => <li key={invitation.id}>
        <div><strong><Mail size={15} aria-hidden="true" /> {invitation.correo}</strong>
          <p>{roleName(invitation.rol)} · {especialidad(invitation.disciplina)}</p></div>
        <div className="member-actions">
          <button type="button" className="button button-outline" disabled={busy} onClick={() => send(invitation)}>
            <Send size={16} /> Enviar por correo
          </button>
          <button type="button" className="button button-outline" onClick={() => void copy(invitation)}>
            <Copy size={16} /> Copiar enlace
          </button>
          {(role === 'propietario' || invitation.rol !== 'coordinador') &&
            <button type="button" className="button button-outline" disabled={busy} onClick={() => void run(async () => {
              await buildBranchApi.cancelInvitation(projectId, token, invitation.id)
              return 'Invitación cancelada.'
            })}>Cancelar</button>}
        </div>
      </li>)}</ul>
    </>}
  </div>
}
