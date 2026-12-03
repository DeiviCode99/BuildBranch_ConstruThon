-- =====================================================================
-- BuildBranch · Invitaciones: crear y aceptar de forma atómica
--
-- Convención de errores (la API los traduce a HTTP en app/servicios/bd.py):
--   raise exception using errcode = 'P0001', message = '<tipo>', detail = '<texto>'
--   <tipo>: no_encontrado (404) · prohibido (403) · conflicto (409)
-- Solo la API (service_role) puede ejecutar estas funciones.
-- =====================================================================

-- ---------------------------------------------------------------------
-- crear_invitacion: valida que la persona no sea miembro ni tenga otra
-- invitación pendiente, crea la invitación y la registra en actividad.
-- Las reglas de rol (quién puede invitar a quién) las revisa la API.
-- ---------------------------------------------------------------------
create function public.crear_invitacion(
  p_proyecto     uuid,
  p_correo       text,
  p_rol          public.rol_proyecto,
  p_disciplina   text,
  p_invitado_por uuid
)
returns public.invitaciones
language plpgsql
set search_path = ''
as $$
declare
  nueva public.invitaciones;
begin
  if exists (
    select 1
    from public.miembros m
    join public.perfiles p on p.id = m.usuario_id
    where m.proyecto_id = p_proyecto and lower(p.correo) = p_correo
  ) then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'Esa persona ya es miembro del proyecto';
  end if;

  -- Una invitación vencida no debe bloquear invitar de nuevo
  update public.invitaciones
  set estado = 'vencida'
  where proyecto_id = p_proyecto and correo = p_correo
    and estado = 'pendiente' and vence_en <= now();

  if exists (
    select 1 from public.invitaciones
    where proyecto_id = p_proyecto and correo = p_correo and estado = 'pendiente'
  ) then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'Ya hay una invitación pendiente para ese correo';
  end if;

  insert into public.invitaciones (proyecto_id, correo, rol, disciplina, invitado_por)
  values (p_proyecto, p_correo, p_rol, p_disciplina, p_invitado_por)
  returning * into nueva;

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (p_proyecto, p_invitado_por, 'invitar',
          jsonb_build_object('correo', p_correo, 'rol', p_rol, 'disciplina', p_disciplina));

  return nueva;
end;
$$;

-- ---------------------------------------------------------------------
-- aceptar_invitacion: bloquea la invitación (FOR UPDATE) para que dos
-- aceptaciones simultáneas no la usen dos veces, agrega al miembro, marca
-- la invitación como aceptada y avisa a quien invitó.
-- ---------------------------------------------------------------------
create function public.aceptar_invitacion(
  p_codigo  text,
  p_usuario uuid,
  p_correo  text
)
returns jsonb
language plpgsql
set search_path = ''
as $$
declare
  inv    public.invitaciones;
  nombre text;
begin
  select * into inv from public.invitaciones where codigo = p_codigo for update;

  if not found then
    raise exception using errcode = 'P0001', message = 'no_encontrado',
      detail = 'La invitación no existe';
  end if;
  if inv.estado <> 'pendiente' then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'La invitación ya fue usada o cancelada';
  end if;
  if inv.vence_en <= now() then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'La invitación venció; pide una nueva';
  end if;
  if lower(trim(coalesce(p_correo, ''))) <> inv.correo then
    raise exception using errcode = 'P0001', message = 'prohibido',
      detail = 'Esta invitación es para otro correo';
  end if;
  if exists (
    select 1 from public.miembros where proyecto_id = inv.proyecto_id and usuario_id = p_usuario
  ) then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'Ya eres miembro de este proyecto';
  end if;

  insert into public.miembros (proyecto_id, usuario_id, rol, disciplina)
  values (inv.proyecto_id, p_usuario, inv.rol, inv.disciplina);

  update public.invitaciones
  set estado = 'aceptada', aceptada_por = p_usuario, aceptada_en = now()
  where id = inv.id;

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (inv.proyecto_id, p_usuario, 'aceptar_invitacion',
          jsonb_build_object('invitacion_id', inv.id, 'rol', inv.rol, 'disciplina', inv.disciplina));

  select p.nombre into nombre from public.perfiles p where p.id = p_usuario;
  insert into public.avisos (usuario_id, proyecto_id, tipo, titulo, texto, enlace)
  values (inv.invitado_por, inv.proyecto_id, 'invitacion_aceptada',
          'Aceptaron tu invitación',
          coalesce(nombre, inv.correo) || ' se unió como ' || inv.rol,
          '/proyectos/' || inv.proyecto_id);

  return jsonb_build_object('proyecto_id', inv.proyecto_id, 'rol', inv.rol, 'disciplina', inv.disciplina);
end;
$$;

revoke execute on function public.crear_invitacion(uuid, text, public.rol_proyecto, text, uuid)
  from public, anon, authenticated;
grant execute on function public.crear_invitacion(uuid, text, public.rol_proyecto, text, uuid)
  to service_role;

revoke execute on function public.aceptar_invitacion(text, uuid, text)
  from public, anon, authenticated;
grant execute on function public.aceptar_invitacion(text, uuid, text)
  to service_role;
