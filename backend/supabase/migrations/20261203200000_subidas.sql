-- =====================================================================
-- BuildBranch · Subidas: versión inicial, propuestas y revisiones
--
-- La API sube primero el IFC a Storage y luego llama a estas funciones,
-- que registran todo de forma atómica. Errores con la convención de
-- app/servicios/bd.py (no_encontrado · prohibido · conflicto).
-- Solo la API (service_role) puede ejecutarlas.
-- =====================================================================

-- ---------------------------------------------------------------------
-- registrar_version_inicial: la v1 del proyecto. Después de la v1, la
-- versión principal solo cambia por aprobación de una propuesta.
-- ---------------------------------------------------------------------
create function public.registrar_version_inicial(
  p_proyecto uuid,
  p_revision uuid,
  p_archivo  text,
  p_mensaje  text,
  p_usuario  uuid
)
returns public.revisiones
language plpgsql
set search_path = ''
as $$
declare
  proyecto public.proyectos;
  nueva    public.revisiones;
  version  uuid;
begin
  select * into proyecto from public.proyectos where id = p_proyecto for update;
  if not found then
    raise exception using errcode = 'P0001', message = 'no_encontrado',
      detail = 'Proyecto no encontrado';
  end if;
  if proyecto.archivado then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'El proyecto está archivado';
  end if;
  if proyecto.version_principal_id is not null then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'El proyecto ya tiene versión inicial; los cambios entran por propuestas';
  end if;

  insert into public.revisiones (id, proyecto_id, propuesta_id, numero, archivo_ruta, mensaje, subida_por)
  values (p_revision, p_proyecto, null, 1, p_archivo, p_mensaje, p_usuario)
  returning * into nueva;

  insert into public.versiones (proyecto_id, numero, revision_id, aprobada_por)
  values (p_proyecto, 1, p_revision, p_usuario)
  returning id into version;

  update public.proyectos set version_principal_id = version where id = p_proyecto;

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (p_proyecto, p_usuario, 'subir_version_inicial', jsonb_build_object('revision_id', p_revision));

  return nueva;
end;
$$;

-- ---------------------------------------------------------------------
-- crear_propuesta: la "rama". Parte de la versión principal actual,
-- trae su primera revisión y avisa a propietario y coordinadores.
-- El proyecto se bloquea (FOR UPDATE) para numerar sin repetir.
-- ---------------------------------------------------------------------
create function public.crear_propuesta(
  p_proyecto   uuid,
  p_revision   uuid,
  p_titulo     text,
  p_mensaje    text,
  p_archivo    text,
  p_autor      uuid,
  p_disciplina text
)
returns jsonb
language plpgsql
set search_path = ''
as $$
declare
  proyecto  public.proyectos;
  propuesta public.propuestas;
  revision  public.revisiones;
begin
  select * into proyecto from public.proyectos where id = p_proyecto for update;
  if not found then
    raise exception using errcode = 'P0001', message = 'no_encontrado',
      detail = 'Proyecto no encontrado';
  end if;
  if proyecto.archivado then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'El proyecto está archivado';
  end if;
  if proyecto.version_principal_id is null then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'Primero hay que subir la versión inicial del proyecto';
  end if;

  insert into public.propuestas (proyecto_id, numero, titulo, autor_id, disciplina, base_version_id)
  values (
    p_proyecto,
    (select coalesce(max(numero), 0) + 1 from public.propuestas where proyecto_id = p_proyecto),
    p_titulo, p_autor, p_disciplina, proyecto.version_principal_id
  )
  returning * into propuesta;

  insert into public.revisiones (id, proyecto_id, propuesta_id, numero, archivo_ruta, mensaje, subida_por)
  values (p_revision, p_proyecto, propuesta.id, 1, p_archivo, p_mensaje, p_autor)
  returning * into revision;

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (p_proyecto, p_autor, 'crear_propuesta',
          jsonb_build_object('propuesta_id', propuesta.id, 'numero', propuesta.numero, 'titulo', p_titulo));

  insert into public.avisos (usuario_id, proyecto_id, tipo, titulo, texto, enlace)
  select m.usuario_id, p_proyecto, 'nueva_propuesta',
         'Nueva propuesta #' || propuesta.numero,
         p_titulo || ' (' || p_disciplina || ')',
         '/propuestas/' || propuesta.id
  from public.miembros m
  where m.proyecto_id = p_proyecto
    and m.rol in ('propietario', 'coordinador')
    and m.usuario_id <> p_autor;

  return jsonb_build_object('propuesta', to_jsonb(propuesta), 'revision', to_jsonb(revision));
end;
$$;

-- ---------------------------------------------------------------------
-- agregar_revision: el autor sube un IFC corregido a su propuesta.
-- - Los choques de la revisión anterior se cierran (el motor recalcula).
-- - Si había pedido de ajustes, la propuesta vuelve a "abierta".
-- - Si estaba desactualizada, pasa a partir de la versión principal
--   actual ("actualizar base", el rebase de BuildBranch).
-- ---------------------------------------------------------------------
create function public.agregar_revision(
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

  update public.propuestas
  set estado = 'abierta',
      base_version_id = case when desactualizada then proyecto.version_principal_id else base_version_id end,
      desactualizada = false
  where id = p_propuesta;

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (propuesta.proyecto_id, p_usuario, 'subir_revision',
          jsonb_build_object('propuesta_id', p_propuesta, 'revision_id', p_revision, 'numero', nueva.numero));

  return nueva;
end;
$$;

revoke execute on function public.registrar_version_inicial(uuid, uuid, text, text, uuid)
  from public, anon, authenticated;
grant execute on function public.registrar_version_inicial(uuid, uuid, text, text, uuid)
  to service_role;

revoke execute on function public.crear_propuesta(uuid, uuid, text, text, text, uuid, text)
  from public, anon, authenticated;
grant execute on function public.crear_propuesta(uuid, uuid, text, text, text, uuid, text)
  to service_role;

revoke execute on function public.agregar_revision(uuid, uuid, text, text, uuid)
  from public, anon, authenticated;
grant execute on function public.agregar_revision(uuid, uuid, text, text, uuid)
  to service_role;
