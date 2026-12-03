"""Motor IFC (responsable: rol 1).

Contrato con la API: cuando se sube un IFC, la API guarda el archivo en Storage,
crea la revisión en estado "procesando" y llama en segundo plano a
procesar_revision(revision_id). El motor debe, en orden:

1. Leer elementos, piso, material y propiedades (IfcOpenShell) -> tabla elementos.
2. Generar la geometría para el visor -> Storage (geometria.json).
3. Comparar con la versión base por GlobalId -> tabla cambios.
4. Cruzar con la última revisión de cada propuesta abierta -> tabla choques.
5. Dejar la revisión en "lista", o en "error" con un mensaje claro.

Quién la llama: app/servicios/procesamiento.py (procesar_en_segundo_plano).
- Si termina sin marcar la revisión, se marca "lista" automáticamente.
- Si lanza una excepción, la revisión queda en "error" con el texto de la excepción
  y quien subió el archivo recibe un aviso: escribe mensajes que entienda una persona
  (por ejemplo, raise ValueError("El IFC no tiene IfcProject")).
- La ruta del archivo está en revisiones.archivo_ruta, dentro del bucket "proyectos".
  La geometría va en la misma carpeta: {proyecto_id}/revisiones/{revision_id}/geometria.json
"""


def procesar_revision(revision_id: str) -> None:
    """Procesa un IFC subido. Pendiente: lo implementa el Motor IFC."""
    raise NotImplementedError("Motor IFC pendiente")
