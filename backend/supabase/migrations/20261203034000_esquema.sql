-- =====================================================================
-- BuildBranch · 1/3 · Esquema: tipos y tablas
-- Sigue el modelo de datos de docs/arquitectura.pdf.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Tipos (listas fijas de valores)
-- ---------------------------------------------------------------------
create type public.rol_proyecto      as enum ('propietario', 'coordinador', 'colaborador', 'lector');
create type public.estado_propuesta  as enum ('abierta', 'ajustes', 'aprobada', 'rechazada');
create type public.estado_revision   as enum ('procesando', 'lista', 'error');
create type public.estado_invitacion as enum ('pendiente', 'aceptada', 'vencida', 'cancelada');
create type public.tipo_cambio       as enum ('agregado', 'modificado', 'eliminado');
create type public.severidad_choque  as enum ('baja', 'media', 'alta');
create type public.estado_choque     as enum ('abierto', 'por_ajustar', 'cerrado');
create type public.tipo_decision     as enum ('aprobacion', 'ajustes', 'rechazo');
create type public.tipo_aviso        as enum (
  'nueva_propuesta', 'choque_detectado', 'decision',
  'propuesta_desactualizada', 'invitacion_aceptada', 'revision_error'
);
create type public.rol_mensaje       as enum ('usuario', 'asistente');

-- La disciplina es texto (no enum) porque el propietario puede agregar otras.
-- Valores base: arquitectura, estructuras, hidrosanitarias, electricas, mecanicas, coordinacion.

-- ---------------------------------------------------------------------
-- perfiles: datos de cada persona (id = el de Supabase Auth)
-- ---------------------------------------------------------------------
create table public.perfiles (
  id        uuid primary key references auth.users (id) on delete cascade,
  nombre    text not null,
  correo    text not null,
  empresa   text,
  creado_en timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- proyectos: el "repositorio"
-- ---------------------------------------------------------------------
create table public.proyectos (
  id                   uuid primary key default gen_random_uuid(),
  nombre               text not null check (length(trim(nombre)) > 0),
  descripcion          text,
  propietario_id       uuid not null references public.perfiles (id),
  version_principal_id uuid,  -- FK a versiones, se agrega más abajo
  archivado            boolean not null default false,
  creado_en            timestamptz not null default now()
);
create index on public.proyectos (propietario_id);

-- ---------------------------------------------------------------------
-- miembros: una fila por persona y proyecto
-- ---------------------------------------------------------------------
create table public.miembros (
  proyecto_id uuid not null references public.proyectos (id) on delete cascade,
  usuario_id  uuid not null references public.perfiles (id) on delete cascade,
  rol         public.rol_proyecto not null,
  disciplina  text not null check (length(trim(disciplina)) > 0),
  unido_en    timestamptz not null default now(),
  primary key (proyecto_id, usuario_id)
);
create index on public.miembros (usuario_id);
-- Un solo propietario por proyecto
create unique index miembros_un_propietario
  on public.miembros (proyecto_id) where rol = 'propietario';

-- ---------------------------------------------------------------------
-- invitaciones: código de un solo uso que vence en 7 días
-- ---------------------------------------------------------------------
create table public.invitaciones (
  id           uuid primary key default gen_random_uuid(),
  proyecto_id  uuid not null references public.proyectos (id) on delete cascade,
  correo       text not null check (correo = lower(trim(correo)) and correo like '%@%'),
  rol          public.rol_proyecto not null check (rol <> 'propietario'),
  disciplina   text not null check (length(trim(disciplina)) > 0),
  codigo       text not null unique default replace(gen_random_uuid()::text, '-', ''),
  vence_en     timestamptz not null default now() + interval '7 days',
  estado       public.estado_invitacion not null default 'pendiente',
  invitado_por uuid not null references public.perfiles (id),
  aceptada_por uuid references public.perfiles (id),
  aceptada_en  timestamptz,
  creado_en    timestamptz not null default now()
);
-- Una sola invitación pendiente por correo y proyecto
create unique index invitaciones_una_pendiente
  on public.invitaciones (proyecto_id, correo) where estado = 'pendiente';

-- ---------------------------------------------------------------------
-- versiones: historial de la versión principal (v1, v2…)
-- ---------------------------------------------------------------------
create table public.versiones (
  id           uuid primary key default gen_random_uuid(),
  proyecto_id  uuid not null references public.proyectos (id) on delete cascade,
  numero       integer not null check (numero > 0),
  revision_id  uuid not null,  -- FK a revisiones, se agrega más abajo
  aprobada_por uuid references public.perfiles (id),
  aprobada_en  timestamptz not null default now(),
  unique (proyecto_id, numero)
);

-- ---------------------------------------------------------------------
-- propuestas: la "rama"
-- ---------------------------------------------------------------------
create table public.propuestas (
  id              uuid primary key default gen_random_uuid(),
  proyecto_id     uuid not null references public.proyectos (id) on delete cascade,
  numero          integer not null check (numero > 0),
  titulo          text not null check (length(trim(titulo)) > 0),
  autor_id        uuid not null references public.perfiles (id),
  disciplina      text not null,
  base_version_id uuid not null references public.versiones (id),
  estado          public.estado_propuesta not null default 'abierta',
  desactualizada  boolean not null default false,
  creado_en       timestamptz not null default now(),
  actualizado_en  timestamptz not null default now(),
  unique (proyecto_id, numero)
);
create index on public.propuestas (proyecto_id, estado);
create index on public.propuestas (base_version_id);

-- ---------------------------------------------------------------------
-- revisiones: cada IFC subido, el "commit"
-- proyecto_id no está en la guía: se agrega porque la v1 no tiene propuesta
-- y así los permisos se resuelven sin rodeos.
-- ---------------------------------------------------------------------
create table public.revisiones (
  id           uuid primary key default gen_random_uuid(),
  proyecto_id  uuid not null references public.proyectos (id) on delete cascade,
  propuesta_id uuid references public.propuestas (id) on delete cascade,  -- vacío en la v1
  numero       integer not null check (numero > 0),
  archivo_ruta text not null,
  mensaje      text,
  subida_por   uuid not null references public.perfiles (id),
  estado       public.estado_revision not null default 'procesando',
  error        text,
  creado_en    timestamptz not null default now(),
  unique (propuesta_id, numero),
  check (estado <> 'error' or error is not null)
);
create index on public.revisiones (proyecto_id);

-- Referencias circulares, agregadas cuando ya existen las tablas
alter table public.versiones
  add constraint versiones_revision_fk
  foreign key (revision_id) references public.revisiones (id);
alter table public.proyectos
  add constraint proyectos_version_principal_fk
  foreign key (version_principal_id) references public.versiones (id) on delete set null;

-- ---------------------------------------------------------------------
-- elementos: elementos de cada revisión
-- ---------------------------------------------------------------------
create table public.elementos (
  id          bigint generated always as identity primary key,
  revision_id uuid not null references public.revisiones (id) on delete cascade,
  global_id   text not null,
  tipo_ifc    text not null,
  nombre      text,
  codigo      text,
  nivel       text,
  material    text,
  propiedades jsonb not null default '{}'::jsonb,
  huella      text,
  unique (revision_id, global_id)
);
create index on public.elementos (global_id);

-- ---------------------------------------------------------------------
-- cambios: el diff contra la versión base
-- ---------------------------------------------------------------------
create table public.cambios (
  id          bigint generated always as identity primary key,
  revision_id uuid not null references public.revisiones (id) on delete cascade,
  global_id   text not null,
  tipo        public.tipo_cambio not null,
  propiedades jsonb not null default '{}'::jsonb,  -- {"antes": {...}, "despues": {...}}
  unique (revision_id, global_id)
);
create index on public.cambios (global_id);

-- ---------------------------------------------------------------------
-- choques: cruces entre propuestas abiertas
-- ---------------------------------------------------------------------
create table public.choques (
  id          uuid primary key default gen_random_uuid(),
  proyecto_id uuid not null references public.proyectos (id) on delete cascade,
  revision_a  uuid not null references public.revisiones (id) on delete cascade,
  revision_b  uuid not null references public.revisiones (id) on delete cascade,
  global_id   text not null,
  severidad   public.severidad_choque not null default 'media',
  regla       text not null,
  propiedades jsonb not null default '{}'::jsonb,
  explicacion text,
  estado      public.estado_choque not null default 'abierto',
  creado_en   timestamptz not null default now(),
  check (revision_a <> revision_b)
);
create index on public.choques (proyecto_id, estado);
create index on public.choques (revision_a);
create index on public.choques (revision_b);

-- ---------------------------------------------------------------------
-- decisiones: aprobación, pedido de ajustes o rechazo
-- ---------------------------------------------------------------------
create table public.decisiones (
  id           uuid primary key default gen_random_uuid(),
  propuesta_id uuid not null references public.propuestas (id) on delete cascade,
  revision_id  uuid not null references public.revisiones (id) on delete cascade,
  tipo         public.tipo_decision not null,
  comentario   text,
  decidido_por uuid not null references public.perfiles (id),
  fecha        timestamptz not null default now(),
  -- Pedir ajustes o rechazar exige un comentario
  check (tipo = 'aprobacion' or length(trim(coalesce(comentario, ''))) > 0)
);
create index on public.decisiones (propuesta_id);

-- ---------------------------------------------------------------------
-- comentarios: conversación anclada a una propuesta o a un elemento
-- ---------------------------------------------------------------------
create table public.comentarios (
  id           uuid primary key default gen_random_uuid(),
  proyecto_id  uuid not null references public.proyectos (id) on delete cascade,
  propuesta_id uuid references public.propuestas (id) on delete cascade,
  global_id    text,
  autor_id     uuid not null references public.perfiles (id),
  texto        text not null check (length(trim(texto)) > 0),
  respuesta_a  uuid references public.comentarios (id) on delete cascade,
  creado_en    timestamptz not null default now(),
  check (propuesta_id is not null or global_id is not null)
);
create index on public.comentarios (proyecto_id, global_id);
create index on public.comentarios (propuesta_id);

-- ---------------------------------------------------------------------
-- avisos: dentro de la plataforma
-- ---------------------------------------------------------------------
create table public.avisos (
  id          uuid primary key default gen_random_uuid(),
  usuario_id  uuid not null references public.perfiles (id) on delete cascade,
  proyecto_id uuid references public.proyectos (id) on delete cascade,
  tipo        public.tipo_aviso not null,
  titulo      text not null,
  texto       text,
  enlace      text,
  leido       boolean not null default false,
  creado_en   timestamptz not null default now()
);
create index on public.avisos (usuario_id, leido, creado_en desc);

-- ---------------------------------------------------------------------
-- mensajes_asistente: conversación de cada persona con el asistente
-- ---------------------------------------------------------------------
create table public.mensajes_asistente (
  id           uuid primary key default gen_random_uuid(),
  proyecto_id  uuid not null references public.proyectos (id) on delete cascade,
  usuario_id   uuid not null references public.perfiles (id) on delete cascade,
  rol          public.rol_mensaje not null,
  texto        text not null,
  herramientas jsonb not null default '[]'::jsonb,
  creado_en    timestamptz not null default now()
);
create index on public.mensajes_asistente (proyecto_id, usuario_id, creado_en);

-- ---------------------------------------------------------------------
-- actividad: auditoría de quién hizo qué
-- ---------------------------------------------------------------------
create table public.actividad (
  id          bigint generated always as identity primary key,
  proyecto_id uuid not null references public.proyectos (id) on delete cascade,
  usuario_id  uuid references public.perfiles (id) on delete set null,
  accion      text not null,
  detalle     jsonb not null default '{}'::jsonb,
  fecha       timestamptz not null default now()
);
create index on public.actividad (proyecto_id, fecha desc);

-- ---------------------------------------------------------------------
-- Mantiene propuestas.actualizado_en al día
-- ---------------------------------------------------------------------
create function public.tocar_actualizado_en()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.actualizado_en := now();
  return new;
end;
$$;

create trigger propuestas_actualizado_en
  before update on public.propuestas
  for each row execute function public.tocar_actualizado_en();
