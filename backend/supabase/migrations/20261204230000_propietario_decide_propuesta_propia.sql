-- =====================================================================
-- BuildBranch · Decisión sobre una propuesta (las reglas de rama protegida)
--
-- Todo ocurre en una transacción, con la propuesta y el proyecto
-- bloqueados (FOR UPDATE): dos coordinadores aprobando a la vez no
-- pueden crear dos versiones principales.
-- Errores con la convención de app/servicios/bd.py. Solo service_role.
-- =====================================================================

create or replace function public.decidir_propuesta(
  p_propuesta  uuid,
  p_tipo       public.tipo_decision,
  p_comentario text,
  p_usuario    uuid
)
returns jsonb
language plpgsql
set search_path = ''
as $$
declare
  propuesta     public.propuestas;
  proyecto      public.proyectos;
  rol           public.rol_proyecto;
  ultima        public.revisiones;
  decision      public.decisiones;
  version_nueva integer;
  version_id    uuid;
  nuevo_estado  public.estado_propuesta;
begin
  select * into propuesta from public.propuestas where id = p_propuesta for update;
  if not found then
    raise exception using errcode = 'P0001', message = 'no_encontrado',
      detail = 'Propuesta no encontrada';
  end if;

  -- Quién decide
  select m.rol into rol from public.miembros m
  where m.proyecto_id = propuesta.proyecto_id and m.usuario_id = p_usuario;
  if rol is null or rol not in ('propietario', 'coordinador') then
    raise exception using errcode = 'P0001', message = 'prohibido',
      detail = 'Solo el propietario o un coordinador deciden propuestas';
  end if;
  if propuesta.autor_id = p_usuario and rol <> 'propietario' then
    raise exception using errcode = 'P0001', message = 'prohibido',
      detail = 'Solo el propietario puede decidir sobre su propia propuesta';
  end if;

  select * into proyecto from public.proyectos where id = propuesta.proyecto_id for update;
  if proyecto.archivado then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'El proyecto está archivado';
  end if;

  -- En qué estado se puede decidir
  if propuesta.estado not in ('abierta', 'ajustes') then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'La propuesta ya fue decidida';
  end if;
  if p_tipo in ('aprobacion', 'ajustes') and propuesta.estado <> 'abierta' then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'Solo se aprueba o se piden ajustes sobre una propuesta abierta; '
               'falta que el autor suba la revisión con los ajustes';
  end if;

  select * into ultima from public.revisiones
  where propuesta_id = p_propuesta order by numero desc limit 1;

  if p_tipo = 'aprobacion' then
    if propuesta.desactualizada or propuesta.base_version_id <> proyecto.version_principal_id then
      raise exception using errcode = 'P0001', message = 'conflicto',
        detail = 'La propuesta está desactualizada: el autor debe subir una revisión '
                 'sobre la versión principal actual';
    end if;
    if ultima.estado <> 'lista' then
      raise exception using errcode = 'P0001', message = 'conflicto',
        detail = 'La última revisión todavía no está lista (se está procesando o tuvo un error)';
    end if;
  end if;

  -- Registrar la decisión
  insert into public.decisiones (propuesta_id, revision_id, tipo, comentario, decidido_por)
  values (p_propuesta, ultima.id, p_tipo, p_comentario, p_usuario)
  returning * into decision;

  nuevo_estado := case p_tipo
    when 'aprobacion' then 'aprobada'
    when 'ajustes' then 'ajustes'
    else 'rechazada'
  end;
  update public.propuestas set estado = nuevo_estado where id = p_propuesta
  returning * into propuesta;

  if p_tipo = 'aprobacion' then
    -- La última revisión pasa a ser la nueva versión principal (no se unen modelos)
    select coalesce(max(numero), 0) + 1 into version_nueva
    from public.versiones where proyecto_id = proyecto.id;

    insert into public.versiones (proyecto_id, numero, revision_id, aprobada_por)
    values (proyecto.id, version_nueva, ultima.id, p_usuario)
    returning id into version_id;

    update public.proyectos set version_principal_id = version_id where id = proyecto.id;

    -- Las demás propuestas vivas quedan desactualizadas y sus autores reciben aviso
    with afectadas as (
      update public.propuestas
      set desactualizada = true
      where proyecto_id = proyecto.id
        and id <> p_propuesta
        and estado in ('abierta', 'ajustes')
        and not desactualizada
      returning id, numero, autor_id
    )
    insert into public.avisos (usuario_id, proyecto_id, tipo, titulo, texto, enlace)
    select a.autor_id, proyecto.id, 'propuesta_desactualizada',
           'Tu propuesta #' || a.numero || ' quedó desactualizada',
           'Se aprobó la v' || version_nueva || '. Sube una revisión sobre la versión principal actual.',
           '/propuestas/' || a.id
    from afectadas a;

    -- Los choques con la propuesta aprobada se resuelven del lado de la otra
    update public.choques
    set estado = 'por_ajustar'
    where estado = 'abierto' and (revision_a = ultima.id or revision_b = ultima.id);
  elsif p_tipo = 'rechazo' then
    -- Una propuesta rechazada ya no compite: sus choques dejan de importar
    update public.choques
    set estado = 'cerrado'
    where estado <> 'cerrado' and (revision_a = ultima.id or revision_b = ultima.id);
  end if;

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (proyecto.id, p_usuario, 'decidir',
          jsonb_build_object('propuesta_id', p_propuesta, 'tipo', p_tipo,
                             'comentario', p_comentario, 'version_nueva', version_nueva));

  insert into public.avisos (usuario_id, proyecto_id, tipo, titulo, texto, enlace)
  values (
    propuesta.autor_id, proyecto.id, 'decision',
    case p_tipo
      when 'aprobacion' then 'Aprobaron tu propuesta #' || propuesta.numero
      when 'ajustes' then 'Piden ajustes en tu propuesta #' || propuesta.numero
      else 'Rechazaron tu propuesta #' || propuesta.numero
    end,
    coalesce(p_comentario, 'Ahora es la v' || version_nueva),
    '/propuestas/' || p_propuesta
  );

  return jsonb_build_object(
    'decision', to_jsonb(decision),
    'propuesta', to_jsonb(propuesta),
    'version_nueva', version_nueva
  );
end;
$$;

revoke execute on function public.decidir_propuesta(uuid, public.tipo_decision, text, uuid)
  from public, anon, authenticated;
grant execute on function public.decidir_propuesta(uuid, public.tipo_decision, text, uuid)
  to service_role;
