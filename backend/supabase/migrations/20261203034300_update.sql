create function public.crear_proyecto(
  p_nombre      text,
  p_descripcion text,
  p_propietario uuid,
  p_disciplina  text
)
returns public.proyectos
language plpgsql
set search_path = ''
as $$
declare
  nuevo public.proyectos;
begin
  insert into public.proyectos (nombre, descripcion, propietario_id)
  values (p_nombre, p_descripcion, p_propietario)
  returning * into nuevo;

  insert into public.miembros (proyecto_id, usuario_id, rol, disciplina)
  values (nuevo.id, p_propietario, 'propietario', p_disciplina);

  insert into public.actividad (proyecto_id, usuario_id, accion, detalle)
  values (nuevo.id, p_propietario, 'crear_proyecto', jsonb_build_object('nombre', p_nombre));

  return nuevo;
end;
$$;

revoke execute on function public.crear_proyecto(text, text, uuid, text) from public, anon, authenticated;
grant execute on function public.crear_proyecto(text, text, uuid, text) to service_role;