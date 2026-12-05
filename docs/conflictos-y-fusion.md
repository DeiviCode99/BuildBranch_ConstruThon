# Cambios, conflictos y fusión

Este documento reemplaza lo que `arquitectura.pdf` dice sobre choques, aprobación y
"actualizar base".

## Tres cosas distintas

| Término | Qué es | ¿Bloquea? |
|---|---|---|
| **Cambio** | Lo que una propuesta hizo respecto a su base: agregar, eliminar, mover, redimensionar o editar datos | No |
| **Interferencia** | Un objeto de la propuesta cruza uno que ya estaba en la base. Es una observación de diseño | No |
| **Conflicto** | Algo que impide juntar la propuesta con la versión principal sin preguntar | Sí |

## Conflictos

Se calculan comparando tres estados por `GlobalId`: **base** (de donde nació la propuesta),
**principal** (la versión actual) y **propuesta** (su última revisión).

| Tipo | Cuándo | Opciones |
|---|---|---|
| Mismo objeto | Las dos lo cambiaron de forma distinta | La principal · La propuesta |
| Eliminado contra modificado | Una lo eliminó y la otra lo modificó | Eliminarlo · Conservarlo modificado |
| Colisión | Un objeto agregado o movido por la propuesta cruza uno agregado o movido por la principal | La principal · La propuesta · Ambos (con motivo) |

Mientras dos propuestas siguen abiertas, esos cruces se muestran como **conflictos
potenciales**: avisan y no bloquean.

No son conflicto: hacer exactamente el mismo cambio, cambiar objetos distintos que no se
cruzan, ni un cambio de datos que no mueve nada.

## Resolver y aprobar

1. El propietario, o un coordinador que no sea el autor, elige en cada conflicto.
2. La elección queda atada a la revisión y a la versión principal que se vieron: si llega
   otra revisión o cambia la principal, hay que volver a elegir.
3. Se puede previsualizar el modelo fusionado antes de aprobar.
4. Al aprobar, la API genera el IFC fusionado partiendo de la principal, lo vuelve a leer y
   comprueba que cada objeto quedó como se eligió. Ese archivo es la nueva versión.

Si la principal no cambió desde que nació la propuesta, se publica el IFC de la propuesta
tal cual.

En una colisión:

- **La principal:** ese cambio de la propuesta no se aplica.
- **La propuesta:** el objeto de la principal vuelve a como estaba en la base, o se quita si
  era nuevo.
- **Ambos:** se conservan los dos; sirve para falsas colisiones.

## Límites

- La forma de cada objeto se compara por su caja envolvente. Un hueco o un giro que no la
  cambie no se detecta, y una colisión puede ser falsa (por eso existe "Ambos").
- Las dependencias entre objetos no se analizan: por ejemplo, eliminar un muro al que otra
  propuesta le puso una ventana.
- La base de una propuesta no cambia al subir revisiones. Si el autor trabaja sobre una
  versión principal más nueva y **deshace** algo que ella agregó, ese deshacer no se detecta:
  conviene hacerlo en una propuesta nueva.
- Los dos archivos deben usar el mismo esquema IFC y las mismas unidades.
- Un reexportado puede cambiar propiedades que nadie tocó y generar conflictos de datos.

## Modelos de prueba

`samples/conflictos/` (se regeneran con `python -m scripts.generar_ejemplos` desde
`backend/`). Sube `00-base` como v1, crea las cinco propuestas y aprueba primero
`a-estructuras`:

| Archivo | Qué debe pasar después de aprobar `a-estructuras` |
|---|---|
| `b-fusion-limpia` | Sin conflictos: se fusiona y conserva los cambios de ambas |
| `c-mismo-objeto` | Conflicto: las dos mueven la pared P-02 |
| `d-eliminado` | Conflicto: elimina la viga V-12 que A cambió de material |
| `e-colision` | Colisión: su ducto D-01 cruza la columna C-01 de A |

Crea las cinco **antes** de aprobar la primera, para que todas partan de la v1.
