-- Motor IFC: caja envolvente de cada elemento, en metros y coordenadas globales:
-- [min_x, min_y, min_z, max_x, max_y, max_z]. La usan el diff (posición) y los choques.
-- Es nullable: hay elementos sin geometría (o modelos procesados antes del motor).
alter table public.elementos
  add column if not exists bbox jsonb
  check (bbox is null or (jsonb_typeof(bbox) = 'array' and jsonb_array_length(bbox) = 6));

comment on column public.elementos.bbox is
  'Caja envolvente en metros: [min_x, min_y, min_z, max_x, max_y, max_z]';
