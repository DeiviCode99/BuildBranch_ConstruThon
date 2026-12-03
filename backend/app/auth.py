"""Sesión y permisos.

Aquí van las dependencias que usan todas las rutas:
- usuario_actual: lee el token (JWT) de Supabase Auth del encabezado Authorization
  y lo verifica. Sin token o con token inválido -> 401.
- requiere_rol(proyecto_id, roles): busca al usuario en `miembros`.
  No es miembro -> 404 (para no revelar que el proyecto existe).
  Es miembro pero su rol no alcanza -> 403.

Pendiente: implementarlas cuando exista el proyecto de Supabase (requiere pyjwt[crypto]).
"""
