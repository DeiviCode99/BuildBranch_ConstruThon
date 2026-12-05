-- =====================================================================
-- BuildBranch · Volver a una versión anterior (como git revert)
--
-- No se borra nada: restaurar la vN crea una versión nueva que apunta al
-- mismo modelo (revisión) de la vN y pasa a ser la principal. El historial
-- queda completo y una restauración también se puede deshacer.
-- Como al aprobar: las propuestas vivas quedan desactualizadas y sus autores
-- reciben aviso. Solo el propietario o un coordinador. Solo service_role.
-- =====================================================================

alter table public.versiones
  add column restaurada_de uuid references public.versiones (id) on delete set null;

comment on column public.versiones.restaurada_de is
  'Si la versión nació de restaurar otra, cuál fue';

create function public.restaurar_version(
  p_proyecto   uuid,
  p_version    uuid,
  p_comentario text,
  p_usuario    uuid
)
returns jsonb
language plpgsql
set search_path = ''
as $$
declare
  proyecto      public.proyectos;
  rol           public.rol_proyecto;
  anterior      public.versiones;
  nueva         public.versiones;
  estado_modelo public.estado_revision;
  version_nueva integer;
begin
  select m.rol into rol from public.miembros m
  where m.proyecto_id = p_proyecto and m.usuario_id = p_usuario;
  if rol is null or rol not in ('propietario', 'coordinador') then
    raise exception using errcode = 'P0001', message = 'prohibido',
      detail = 'Solo el propietario o un coordinador restauran versiones';
  end if;

  -- Bloquea el proyecto: una restauración y una aprobación a la vez no
  -- pueden crear dos versiones principales.
  select * into proyecto from public.proyectos where id = p_proyecto for update;
  if not found then
    raise exception using errcode = 'P0001', message = 'no_encontrado',
      detail = 'Proyecto no encontrado';
  end if;
  if proyecto.archivado then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'El proyecto está archivado';
  end if;

  select * into anterior from public.versiones
  where id = p_version and proyecto_id = p_proyecto;
  if not found then
    raise exception using errcode = 'P0001', message = 'no_encontrado',
      detail = 'Versión no encontrada';
  end if;
  if anterior.id = proyecto.version_principal_id then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'Esa versión ya es la versión principal';
  end if;
  select r.estado into estado_modelo from public.revisiones r where r.id = anterior.revision_id;
  if estado_modelo is distinct from 'lista' then
    raise exception using errcode = 'P0001', message = 'conflicto',
      detail = 'El modelo de esa versión no está listo: reprocésalo antes de restaurarla';
  end if;

  select coalesce(max(numero), 0) + 1 into version_nueva
  from public.versiones where proyecto_id = p_proyecto;

  insert into public.versiones (proyecto_id, numero, revision_id, aprobada_por, restaurada_de)
  values (p_proyecto, version_nueva, anterior.revision_id, p_usuario, anterior.id)
  returning * into nueva;

  update public.proyectos set version_principal_id = nueva.id where id = p_proyecto;

  -- Las propuestas vivas parten de otra principal: quedan desactualizadas
  with afectadas as (
    update public.propuestas
    set desactualizada = true
    where proyecto_id = p_proyecto
      and estado in ('abierta', 'ajustes')
      and not desactualizada
    returning id, numero, autor_id
  )
  insert into public.avisos (usuario_id, proyecto_id, tipo, titulo, texto, enlace)
  select a.autor_id, p_proyecto, 'propuesta_desactualizada',
         'Tu propuesta #' || a.numero || ' quedó desactualizada',
         'Se restauró la v' || anterior.numero || ' como v' || version_nueva
           || '. Revisa tu propuesta sobre la versión principal actual.',
         '/propuestas/' || a.id
  from afectadas a;

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (p_proyecto, p_usuario, 'restaurar',
          jsonb_build_object('version_restaurada', anterior.numero,
                             'version_nueva', version_nueva,
                             'comentario', p_comentario));

  return jsonb_build_object('version', to_jsonb(nueva));
end;
$$;

revoke execute on function public.restaurar_version(uuid, uuid, text, uuid)
  from public, anon, authenticated;
grant execute on function public.restaurar_version(uuid, uuid, text, uuid)
  to service_role;
