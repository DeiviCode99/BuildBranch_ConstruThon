-- =====================================================================
-- BuildBranch · 3/3 · Archivos, tiempo real y creación de perfiles
-- =====================================================================

-- ---------------------------------------------------------------------
-- Storage: bucket privado para IFC y geometría
-- Rutas: {proyecto_id}/revisiones/{revision_id}/original.ifc
--        {proyecto_id}/revisiones/{revision_id}/geometria.json
-- Sin políticas sobre storage.objects: nadie lee ni sube directo desde el
-- navegador. La API sube con la clave de servicio y entrega enlaces firmados
-- que vencen en minutos (GET /revisiones/{id}/modelo).
-- ---------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit)
values ('proyectos', 'proyectos', false, 52428800)  -- 50 MB por archivo
on conflict (id) do nothing;

-- ---------------------------------------------------------------------
-- Realtime: avisos en la campana y estado de procesamiento de revisiones.
-- Realtime respeta la RLS: cada quien recibe solo lo que puede leer.
-- ---------------------------------------------------------------------
alter publication supabase_realtime add table public.avisos;
alter publication supabase_realtime add table public.revisiones;

-- ---------------------------------------------------------------------
-- Perfil automático al registrarse en Supabase Auth.
-- El frontend puede mandar nombre y empresa en options.data del signUp.
-- ---------------------------------------------------------------------
create function privado.crear_perfil()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
  insert into public.perfiles (id, correo, nombre, empresa)
  values (
    new.id,
    new.email,
    coalesce(nullif(trim(new.raw_user_meta_data ->> 'nombre'), ''), split_part(new.email, '@', 1)),
    nullif(trim(new.raw_user_meta_data ->> 'empresa'), '')
  );
  return new;
end;
$$;

revoke all on function privado.crear_perfil() from public, authenticated;

create trigger al_crear_usuario
  after insert on auth.users
  for each row execute function privado.crear_perfil();
