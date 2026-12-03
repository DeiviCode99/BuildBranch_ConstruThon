"""Cliente de Supabase (Postgres y Storage) para la API.

La API usa la clave de servicio, que se salta la RLS: por eso cada ruta revisa
permisos con app.auth antes de leer o escribir. La RLS protege lo que el frontend
lee directo de Supabase (por ejemplo, los avisos en vivo).

Pendiente: crear el cliente con SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY
cuando se agregue `supabase` a requirements.txt.
"""
