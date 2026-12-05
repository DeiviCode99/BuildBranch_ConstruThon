-- =====================================================================
-- BuildBranch · 2/3 · Seguridad por filas (RLS)
--
-- Cómo se reparte la seguridad:
-- - La API escribe con la clave de servicio, que se salta la RLS, y revisa
--   rol y disciplina en Python antes de cada acción.
-- - Desde el navegador (clave pública + sesión del usuario) solo se LEE, y
--   solo lo de los proyectos donde la persona es miembro. La única escritura
--   directa permitida es marcar los propios avisos como leídos.
-- - Una tabla con RLS y sin política para una acción la niega: por eso
--   insertar, editar o borrar desde el navegador queda bloqueado.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Funciones de apoyo en un esquema que la API REST no expone.
-- Son SECURITY DEFINER para consultar miembros sin caer en recursión de RLS.
-- ---------------------------------------------------------------------
create schema if not exists privado;
revoke all on schema privado from public;
grant usage on schema privado to authenticated;

create function privado.es_miembro(p_proyecto uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.miembros m
    where m.proyecto_id = p_proyecto
      and m.usuario_id = (select auth.uid())
  );
$$;

create function privado.rol_en(p_proyecto uuid)
returns public.rol_proyecto
language sql stable security definer
set search_path = ''
as $$
  select m.rol from public.miembros m
  where m.proyecto_id = p_proyecto
    and m.usuario_id = (select auth.uid());
$$;

create function privado.tiene_rol(p_proyecto uuid, p_roles public.rol_proyecto[])
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select coalesce(privado.rol_en(p_proyecto) = any (p_roles), false);
$$;

create function privado.es_miembro_revision(p_revision uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select privado.es_miembro(r.proyecto_id)
  from public.revisiones r where r.id = p_revision;
$$;

create function privado.es_miembro_propuesta(p_propuesta uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select privado.es_miembro(p.proyecto_id)
  from public.propuestas p where p.id = p_propuesta;
$$;

-- ¿La persona p_otro comparte algún proyecto con el usuario actual?
create function privado.comparte_proyecto(p_otro uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.miembros yo
    join public.miembros otro on otro.proyecto_id = yo.proyecto_id
    where yo.usuario_id = (select auth.uid())
      and otro.usuario_id = p_otro
  );
$$;

revoke all on all functions in schema privado from public;
grant execute on all functions in schema privado to authenticated;

-- ---------------------------------------------------------------------
-- Activar RLS en todas las tablas
-- ---------------------------------------------------------------------
alter table public.perfiles           enable row level security;
alter table public.proyectos          enable row level security;
alter table public.miembros           enable row level security;
alter table public.invitaciones       enable row level security;
alter table public.versiones          enable row level security;
alter table public.propuestas         enable row level security;
alter table public.revisiones         enable row level security;
alter table public.elementos          enable row level security;
alter table public.cambios            enable row level security;
alter table public.choques            enable row level security;
alter table public.decisiones         enable row level security;
alter table public.comentarios        enable row level security;
alter table public.avisos             enable row level security;
alter table public.mensajes_asistente enable row level security;
alter table public.actividad          enable row level security;

-- ---------------------------------------------------------------------
-- Lectura
-- ---------------------------------------------------------------------

-- Mi perfil y el de quienes comparten proyecto conmigo
create policy "ver perfiles propios o de compañeros" on public.perfiles
  for select to authenticated
  using (id = (select auth.uid()) or privado.comparte_proyecto(id));

-- Todos los miembros (incluido el lector) ven el proyecto y su contenido
create policy "miembros ven el proyecto" on public.proyectos
  for select to authenticated using (privado.es_miembro(id));

create policy "miembros ven a los miembros" on public.miembros
  for select to authenticated using (privado.es_miembro(proyecto_id));

create policy "miembros ven versiones" on public.versiones
  for select to authenticated using (privado.es_miembro(proyecto_id));

create policy "miembros ven propuestas" on public.propuestas
  for select to authenticated using (privado.es_miembro(proyecto_id));

create policy "miembros ven revisiones" on public.revisiones
  for select to authenticated using (privado.es_miembro(proyecto_id));

create policy "miembros ven elementos" on public.elementos
  for select to authenticated using (privado.es_miembro_revision(revision_id));

create policy "miembros ven cambios" on public.cambios
  for select to authenticated using (privado.es_miembro_revision(revision_id));

create policy "miembros ven choques" on public.choques
  for select to authenticated using (privado.es_miembro(proyecto_id));

create policy "miembros ven decisiones" on public.decisiones
  for select to authenticated using (privado.es_miembro_propuesta(propuesta_id));

create policy "miembros ven comentarios" on public.comentarios
  for select to authenticated using (privado.es_miembro(proyecto_id));

-- Invitaciones y auditoría: solo quienes administran el proyecto
create policy "propietario y coordinador ven invitaciones" on public.invitaciones
  for select to authenticated
  using (privado.tiene_rol(proyecto_id, array['propietario', 'coordinador']::public.rol_proyecto[]));

create policy "propietario y coordinador ven la actividad" on public.actividad
  for select to authenticated
  using (privado.tiene_rol(proyecto_id, array['propietario', 'coordinador']::public.rol_proyecto[]));

-- Cada persona ve solo sus avisos y su conversación con el asistente
create policy "cada quien ve sus avisos" on public.avisos
  for select to authenticated using (usuario_id = (select auth.uid()));

create policy "cada quien ve su conversación con el asistente" on public.mensajes_asistente
  for select to authenticated
  using (usuario_id = (select auth.uid()) and privado.es_miembro(proyecto_id));

-- ---------------------------------------------------------------------
-- Escritura directa desde el navegador: solo marcar avisos propios como leídos
-- ---------------------------------------------------------------------
create policy "cada quien marca sus avisos" on public.avisos
  for update to authenticated
  using (usuario_id = (select auth.uid()))
  with check (usuario_id = (select auth.uid()));

-- Además de la política, solo se permite tocar la columna "leido"
revoke update on public.avisos from authenticated;
grant update (leido) on public.avisos to authenticated;
