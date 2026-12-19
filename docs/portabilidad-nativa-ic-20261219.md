# Intercambio de presupuestos nativos IC en SQLite — 19/12/2026

## Alcance

La exportación de un proyecto a un archivo .db independiente y la importación
selectiva desde ese archivo conservan sus datos editables y su instantánea
IC de procedencia. No se vuelve a materializar el original ni se sustituyen
las partidas editadas. Se mantienen los decimales de cada proyecto y los
grupos de ACU vinculados. Se reasignan los identificadores locales de las
partidas, subpresupuestos, recursos, líneas y fórmulas, su composición por
índices y la asignación de fórmulas a subpresupuestos.

- La exportación usa un archivo temporal y sustituye el destino al terminar.
  Se impide seleccionar la propia base activa como destino u origen.
- No se incluyen usuarios ni credenciales. El propietario del proyecto
  nativo se asigna a un usuario activo de la instalación receptora. Los
  identificadores de usuarios de dos bases distintas no son equivalentes.
- Los recursos nativos se copian de manera exclusiva aunque coincidan sus
  descripciones o códigos operativos con otros del catálogo. Los códigos
  originales permanecen en la procedencia. Los recursos de procedencia sin
  líneas operativas también se conservan.
- La instantánea y los registros se releen y se verifican por sus huellas y
  auditoría. Los binarios de origen, si estaban archivados, se copian
  íntegros. Una instantánea idéntica puede compartirse entre proyectos,
  pero no los recursos editables. Una discrepancia cancela el intercambio.
- La importación adjunta el archivo en modo solo lectura y revierte toda la
  transacción ante un fallo. La exportación nativa comprueba claves foráneas.

## Contraste dirigido

Con el índice de 56 instantáneas de los artefactos descargados:

| Comprobación | Resultado |
| --- | ---: |
| Presupuestos con proyección conciliada | 41 |
| Exportación e importación .db | 41/41 |
| Reapertura y recálculo conciliados | 41/41 |
| ACU recalculados | 216 |
| Instantáneas sin presupuesto conciliado (no materializadas) | 15 |
| Exportaciones con el conjunto binario IDX/DAT/DBD original archivado | 1 |
| Exportaciones con el DBZ original archivado | 1 |

La prueba comprueba los registros, el resultado de la auditoría, la
precisión, los recuentos de procedencia, los importes de las partidas y
los totales antes y después del recálculo. Para las demás instantáneas,
la fuente archivada en esta prueba son los registros decodificados, no
el fichero binario íntegro. Los casos con dos escenarios económicos
posibles usan explícitamente el directo exclusivamente en el contraste,
sin implantar esa elección como valor automático.

Cinco pruebas unitarias adicionales cubren colisiones de catálogo,
edición, repetición de la copia, fórmulas, propietario local, rechazo de
manipulación, exportación atómica, auxiliares vinculados y precisión
de un proyecto histórico. Suite local: 217 pruebas unittest correctas.
El entorno local carece de PySide6, Werkzeug y pytest: se han ejecutado
las funciones SQLite reales con sustituciones que no ejecutan la
autenticación ni Qt. No se ha ejecutado la prueba pytest con seed ni la
interfaz de escritorio. No se considera validación general de la fase.

## Pendiente

Comparar certificar y trasladar una obra real con certificaciones
registradas. El intercambio de imágenes de especificaciones externas,
todos los datos de planificación y la exportación BC3 no se han
verificado mediante muestras reales de esos tipos en este contraste.
