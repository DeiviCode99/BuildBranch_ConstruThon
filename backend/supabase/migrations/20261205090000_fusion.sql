-- =====================================================================
-- BuildBranch · Fusión de propuestas
--
-- - La base de una propuesta ya no se mueve al subir una revisión.
-- - Los conflictos se calculan al momento; aquí solo se guarda lo que la
--   persona eligió, atado a la revisión y a la versión principal con las que
--   lo vio: si cualquiera cambia, hay que volver a elegir.
-- - Al aprobar sobre una principal que cambió, la nueva versión es el IFC
--   fusionado (revisiones.fusion_de).
-- =====================================================================

alter table public.revisiones
  add column fusion_de uuid references public.propuestas (id) on delete cascade;

create table public.resoluciones (
  id                   uuid primary key default gen_random_uuid(),
  proyecto_id          uuid not null references public.proyectos (id) on delete cascade,
  propuesta_id         uuid not null references public.propuestas (id) on delete cascade,
  revision_id          uuid not null references public.revisiones (id) on delete cascade,
  version_principal_id uuid not null references public.versiones (id) on delete cascade,
  clave                text not null,
  eleccion             text not null check (eleccion in ('principal', 'rama', 'ambos')),
  motivo               text,
  decidido_por         uuid not null references public.perfiles (id),
  fecha                timestamptz not null default now(),
  unique (revision_id, version_principal_id, clave),
  -- Declarar falsa una colisión exige explicar por qué
  check (eleccion <> 'ambos' or length(trim(coalesce(motivo, ''))) > 0)
);
create index on public.resoluciones (propuesta_id);

alter table public.resoluciones enable row level security;
create policy "miembros ven resoluciones" on public.resoluciones
  for select to authenticated using (privado.es_miembro(proyecto_id));
grant select on public.resoluciones to authenticated;
grant all on public.resoluciones to service_role;

create or replace function public.agregar_revision(
  p_propuesta uuid,
  p_revision  uuid,
  p_archivo   text,
  p_mensaje   text,
  p_usuario   uuid
)
returns public.revisiones
language plpgsql
set search_path = ''
as $$
declare
  propuesta public.propuestas;
  proyecto  public.proyectos;
  anterior  uuid;
  nueva     public.revisiones;
begin
  select * into propuesta from public.propuestas where id = p_propuesta for update;
  if not found then
    raise exception using errcode = 'P0001', message = 'no_encontrado',
      detail = 'Propuesta no encontrada';
  end if;
  if propuesta.autor_id <> p_usuario then
    raise exception using errcode = 'P0001', message = 'prohibido',
      detail = 'Solo el autor de la propuesta sube revisiones';
  end if;
  if propuesta.estado not in ('abierta', 'ajustes') then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'La propuesta ya fue aprobada o rechazada';
  end if;
  select * into proyecto from public.proyectos where id = propuesta.proyecto_id;
  if proyecto.archivado then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'El proyecto está archivado';
  end if;

  select id into anterior from public.revisiones
  where propuesta_id = p_propuesta order by numero desc limit 1;

  insert into public.revisiones (id, proyecto_id, propuesta_id, numero, archivo_ruta, mensaje, subida_por)
  values (
    p_revision, propuesta.proyecto_id, p_propuesta,
    (select coalesce(max(numero), 0) + 1 from public.revisiones where propuesta_id = p_propuesta),
    p_archivo, p_mensaje, p_usuario
  )
  returning * into nueva;

  update public.choques
  set estado = 'cerrado'
  where estado <> 'cerrado' and (revision_a = anterior or revision_b = anterior);

  -- La base NO se mueve: la fusión compara base, principal y rama. Moverla aquí permitía
  -- que un archivo sin los cambios aprobados los borrara al aprobarse.
  update public.propuestas set estado = 'abierta' where id = p_propuesta;

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (propuesta.proyecto_id, p_usuario, 'subir_revision',
          jsonb_build_object('propuesta_id', p_propuesta, 'revision_id', p_revision, 'numero', nueva.numero));

  return nueva;
end;
$$;

drop function public.decidir_propuesta(uuid, public.tipo_decision, text, uuid);

create function public.decidir_propuesta(
  p_propuesta  uuid,
  p_tipo       public.tipo_decision,
  p_comentario text,
  p_usuario    uuid,
  p_revision_fusion   uuid default null,  -- IFC fusionado que genera la API
  p_revision_origen   uuid default null,  -- revisión de la propuesta con la que se fusionó
  p_version_principal uuid default null   -- versión principal con la que se fusionó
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
  a_publicar    uuid;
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
    if p_revision_fusion is null
       and propuesta.base_version_id <> proyecto.version_principal_id then
      raise exception using errcode = 'P0001', message = 'conflicto',
        detail = 'La versión principal cambió: hay que fusionar la propuesta antes de aprobarla';
    end if;
    if p_revision_fusion is not null and (
      p_version_principal is distinct from proyecto.version_principal_id
      or p_revision_origen is distinct from ultima.id
      or not exists (
        select 1 from public.revisiones r
        where r.id = p_revision_fusion and r.fusion_de = p_propuesta and r.estado = 'lista'
      )
    ) then
      raise exception using errcode = 'P0001', message = 'conflicto',
        detail = 'La propuesta o la versión principal cambiaron mientras se fusionaba. '
                 'Revisa los conflictos y vuelve a aprobar';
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
    -- Pasa a ser principal el IFC fusionado o, si la principal no había cambiado, la revisión
    a_publicar := coalesce(p_revision_fusion, ultima.id);
    select coalesce(max(numero), 0) + 1 into version_nueva
    from public.versiones where proyecto_id = proyecto.id;

    insert into public.versiones (proyecto_id, numero, revision_id, aprobada_por)
    values (proyecto.id, version_nueva, a_publicar, p_usuario)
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
           'Se aprobó la v' || version_nueva || '. Revisa si tu propuesta tiene conflictos con ella.',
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

revoke execute on function public.decidir_propuesta(uuid, public.tipo_decision, text, uuid, uuid, uuid, uuid)
  from public, anon, authenticated;
grant execute on function public.decidir_propuesta(uuid, public.tipo_decision, text, uuid, uuid, uuid, uuid)
  to service_role;
