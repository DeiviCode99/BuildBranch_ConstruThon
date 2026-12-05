-- =====================================================================
-- BuildBranch · Perfil al entrar con Google
--
-- Supabase Auth guarda los datos de Google en raw_user_meta_data con
-- full_name y name (no con nombre, que es lo que manda nuestro signUp).
-- Sin esto, quien entra con Google quedaría con el inicio de su correo
-- como nombre. Orden: nombre (registro propio) → full_name → name → correo.
-- =====================================================================

create or replace function privado.crear_perfil()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
  insert into public.perfiles (id, correo, nombre, empresa)
  values (
    new.id,
    new.email,
    coalesce(
      nullif(trim(new.raw_user_meta_data ->> 'nombre'), ''),
      nullif(trim(new.raw_user_meta_data ->> 'full_name'), ''),
      nullif(trim(new.raw_user_meta_data ->> 'name'), ''),
      split_part(new.email, '@', 1)
    ),
    nullif(trim(new.raw_user_meta_data ->> 'empresa'), '')
  );
  return new;
end;
$$;

revoke all on function privado.crear_perfil() from public, authenticated;
