# Motor de planilla OLE con precisión local (20/12/2026)

Continúa la [revisión editable](revision-editable-mediciones-ole-20261220.md).
La planilla ordinaria se conserva; el nuevo motor se activa únicamente
mediante una operación explícita por partida, en la rama experimental.

## Datos y cálculo

`core/planilla_nativa_ole.py` vincula una revisión y relación concretas
a una partida vacía, con identidad de concepto y metrado coincidentes.
Conserva una instantánea de origen, versión de revisión, precisión propia,
detalle exacto y versión de edición activa. El cálculo Decimal se comparte
con el lector y la revisión, y no se altera el ajuste global de decimales.

- Las cuatro dimensiones originales conservan la diferencia entre cero
  y ausencia. En el cálculo ordinario de esta variante el primer factor
  se aplica tal cual; los ceros dimensionales posteriores son neutros.
- En filas E y las posteriores hasta P se evalúa la expresión aritmética
  restringida. No se convierte la expresión en una cantidad constante.
  G y P se mantienen y aportan cero en las variantes contrastadas.
- Cada edición recalcula el grupo entero, mantiene los identificadores
  de las filas y actualiza la cantidad de la partida. Se conservan
  tanto la instantánea activada como la revisión inicial y el binario.
- `metrados_detalle` se materializa con los valores originales,
  incluyendo ceros y comentarios. Se exige correspondencia exacta de
  los valores decimal/REAL antes de guardar y se verifica la lectura
  posterior. Las expresiones y marcas residen en la tabla nativa.
- Los triggers evitan escrituras ordinarias que cambien las filas,
  creen acero o alteren el metrado de una partida con planilla nativa.
  La operación específica desbloquea dentro de su savepoint y vuelve
  a bloquear antes de finalizar. Una edición fallida revierte todo.
  La multiplicación masiva omite estas partidas, al igual que otros
  tipos de planilla con reglas especiales. Se permite borrar la partida
  mediante la cascada normal de SQLite; el origen de revisión no se borra.

`core/database.py` incorpora la precisión de las planillas nativas en
`calcular_totales` y `get_insumos_para_partidas`. El cálculo histórico
se mantiene para partidas sin planilla nativa. Por ejemplo, 1,125 por
100 da 112,50 para una planilla de tres decimales aunque la configuración
general sea de dos (la ordinaria conserva 113,00). No se cambian impuestos,
precios o configuración del pie.

## Evidencia reproducible en SQLite

Originales del artefacto 17241456919: diez archivos con 41000.
Se activaron todos los grupos en partidas de ensayo que corresponden
explícitamente a los conceptos y cantidades nativas. La configuración
general permaneció en dos decimales durante el ensayo.

| Resultado | Grupos | Filas |
|---|---:|---:|
| Activación con el motor ordinario anterior, a precisión de origen | 212 | 660 |
| Recuperación de los grupos antes retenidos | 124 | 3.070 |
| Activación con motor nativo | 336 | 3.730 |
| Edición efectiva, recálculo y segunda reapertura | 336 | 3.730 |

Se comprobaron los 336 metrajes de partida editados contra el cálculo
económico del motor con PU de ensayo 100, a la precisión de cada planilla.
No constituye contraste de precios ni certificaciones contractuales.
Se verificó también la distribución de coste de un insumo de ensayo,
la persistencia después de cerrar/reabrir, las fórmulas, los ceros,
la identidad de filas, conflictos de versión, bloqueo de escrituras
incompatibles, rollback y eliminación en cascada. El comportamiento de
una planilla ordinaria con un factor cero se mantiene.

22 pruebas dirigidas locales superadas: 5 de motor nativo (incluidos
los originales), 5 de revisión, 4 de compresión, 5 de líneas y
3 de auditoría. El entorno no dispone de Werkzeug; se aisló
exclusivamente su autenticación con funciones que fallan si se llaman.
No se invocaron. Los ensayos emplearon esquema SQLite mínimo, el cálculo
real de cantidades y costes, y una etiqueta de impuesto de prueba;
el ejemplo de reparto usa un insumo simulado. No se ejecutó la
inicialización ni la interfaz completa.

```sh
OLE_ORIGINALES=/ruta/nativos/instalador-libre PYTHONPATH=. python -m unittest discover -s tests -p test_planilla_nativa_ole.py -v
OLE_ORIGINALES=/ruta/nativos/instalador-libre PYTHONPATH=. python -m unittest discover -s tests -p test_revision_mediciones_ole.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_compresion_dcl.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_mediciones_ole_41000.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_auditoria_mediciones_menfis.py -v
```

## Límites

El 100 % corresponde a los grupos de medición de esta muestra, no al
formato completo ni a una obra importada. No se activa un menú o
importador de producción. Antes de habilitarlo en aplicación se requiere
adaptar la interfaz (lectura, edición, representación de fórmulas y
precisión), las restantes rutas que calculan o muestran cantidades
(incluidos informes, exportaciones, copias, edición directa y
certificaciones), la inserción/borrado/reordenación de filas y la
desvinculación explícita. Los triggers evitan pérdidas por edición
ordinaria pero no sustituyen esa integración. No se ha comprobado
el comportamiento de todos los flujos de copia/traslado de proyectos.
Pendiente contrastar categorías de las obras y los campos económicos
con documentos independientes. No se modifica main ni se ejecuta
regresión general.
