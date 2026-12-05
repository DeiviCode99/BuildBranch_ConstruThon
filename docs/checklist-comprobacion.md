# Lista de comprobación

Recorrido manual sobre el entorno real. Marca cada casilla; si algo no coincide, anota qué
viste.

## 0. Preparación

- [ ] La migración `20261205090000_fusion.sql` está aplicada (`npx supabase db push --remote` desde `backend/`)
- [ ] La API responde en `/health` y en `/docs` aparecen las rutas `/propuestas/{id}/fusion`
- [ ] El frontend apunta a esa API
- [ ] Hay cuentas de demo (`python -m scripts.sembrar_demo`)
- [ ] Usas un proyecto **nuevo**, sin propuestas anteriores

## 1. Equipo y roles

- [ ] Como propietario, invitas un correo nuevo como colaborador: aparece en "Invitaciones pendientes"
- [ ] "Copiar enlace" copia una dirección `/invitaciones/…`
- [ ] En una ventana de incógnito, abres el enlace, te registras con ese correo y aceptas
- [ ] La persona aparece en el equipo con su rol y disciplina
- [ ] Aceptar con otro correo muestra "Esta invitación es para otro correo"
- [ ] Cancelas una invitación pendiente y su enlace deja de servir
- [ ] Cambias el rol y la disciplina de un miembro y se mantienen al recargar
- [ ] Quitas un miembro y ya no ve el proyecto
- [ ] Un colaborador y un lector no ven el formulario de invitar ni los controles de rol
- [ ] Un coordinador solo puede invitar colaboradores y lectores

## 2. Preparar los casos

- [ ] El coordinador sube `samples/conflictos/00-base.ifc` como v1 y queda "Lista"
- [ ] Se crean las propuestas `a-estructuras`, `b-fusion-limpia`, `c-mismo-objeto`, `d-eliminado` y `e-colision`, todas antes de aprobar ninguna
- [ ] Todas quedan "Lista"
- [ ] En "Conflictos" aparecen conflictos potenciales entre propuestas

## 3. Comparar modelos (en `a-estructuras`)

- [ ] "Original" muestra la v1 y "Nueva" muestra la propuesta
- [ ] "Superpuesta" colorea lo movido, lo agregado y los datos, con silueta de la posición anterior
- [ ] "Lado a lado": al girar una vista, la otra la sigue
- [ ] La lista separa Agregado (columna C-01), Movido (pared P-02) y Datos (viga V-12)
- [ ] Al tocar un cambio, la cámara se acerca al objeto

## 4. Aprobar la primera

- [ ] Dice que no hay conflictos porque la principal no cambió
- [ ] Al aprobar nace la v2
- [ ] Las otras propuestas muestran "La principal avanzó" y sus autores reciben aviso

## 5. Fusión limpia (`b-fusion-limpia`)

- [ ] Dice "Sin conflictos: se puede fusionar con la v2"
- [ ] La vista previa muestra los cambios de A **y** los de B
- [ ] Al aprobar nace la v3
- [ ] Descargas la última versión y en el visor de tu herramienta BIM están la columna C-01, la pared P-04 y la pared P-03 con material Bloque

## 6. Mismo objeto (`c-mismo-objeto`)

- [ ] Muestra un conflicto en la pared P-02 con tres posiciones: antes, principal y propuesta
- [ ] El 3D muestra las tres y las capas se prenden y apagan
- [ ] "Aprobar" está deshabilitado
- [ ] Un colaborador ve el conflicto pero no puede elegir
- [ ] El coordinador elige "Quedarnos con la propuesta" y se habilita la aprobación
- [ ] La vista previa muestra la pared en la posición elegida
- [ ] Al aprobar, la nueva versión conserva la columna y los cambios anteriores

## 7. Eliminado contra modificado (`d-eliminado`)

- [ ] Muestra que la principal cambió la viga V-12 y la propuesta la eliminó
- [ ] Las opciones son "Conservarlo modificado" y "Eliminarlo"
- [ ] La vista previa respeta la elección

## 8. Colisión (`e-colision`)

- [ ] Explica que el ducto D-01 atraviesa 200 mm la columna C-01 y marca la zona en 3D
- [ ] Hay tres opciones; "Conservar ambos" exige un motivo
- [ ] La vista previa respeta la elección

## 9. Que las elecciones caduquen

- [ ] Con un conflicto ya resuelto, el autor sube otra revisión: vuelve a quedar pendiente
- [ ] Con un conflicto ya resuelto, se aprueba otra propuesta: vuelve a quedar pendiente

## 10. Asistente y avisos

- [ ] "¿Hay conflictos potenciales?" responde distinguiéndolos de las interferencias
- [ ] Los avisos dicen "interferencia" o "conflicto potencial" según el caso

## 11. Con sus propios archivos

- [ ] Con un IFC real exportado dos veces sin cambios, la propuesta no muestra cambios
- [ ] Con un cambio pequeño en un modelo real, la fusión se genera y abre en su herramienta BIM
- [ ] El tiempo de aprobación con fusión es aceptable para la demo
