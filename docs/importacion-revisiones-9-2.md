# Importación parcial de las revisiones 12/9 y 10/2

Contraste real de las fuentes públicas con hashes fijados en contraste-jerarquias-9-2.yml. Ejecución 50152334098 superada: 799 grupos y 3804 líneas de ACU. En 12/9: 537 conciliados, 11 incompletos; en 10/2: 247 conciliados, 3 incompletos, uno discrepante (JURCAB). Se preservan las ausencias, valores adicionales, bases y diferencias de redondeo. La coincidencia del precio declarado no acredita una regla de edición.

## Persistencia parcial contrastada

En ejecución 50152887093, Linux y Windows superaron los dos originales, importación transaccional, recuperación íntegra por SHA-256, verificación de cada partida y de cada parcial editable, comprobación del pie, edición de cantidad y ACU, rollback forzado y restauración.

| Revisión | Capítulos | Partidas | PEM | Total con pie | ACU editables únicos | Ocurrencias de ACU editables | ACU archivados |
|---|---:|---:|---:|---:|---:|---:|---:|
| 12/9 | 80 | 623 | 2438841,83 | 3393648,40 | 448 | 463 | 100 |
| 10/2 | 35 | 317 | 1392644,80 | 1922406,88 | 158 | 167 | 93 |

Los grupos no representables no generan líneas ficticias. Mantienen su PU declarado y modelo de origen, con motivo de exclusión. Las clasificaciones de recursos son provisionales y la operación requiere confirmación del alcance. No crea mediciones, certificaciones activas ni biblioteca residual editable. No habilitar aún la importación general en interfaz.

## Ampliación a auxiliares enlazados

En 71141b8 se incorpora selección de un subgrafo acíclico de auxiliares representables, orden topológico y enlaces reales sub_partida_id. Los auxiliares no entran en la vista de partidas presupuestarias y sus precios se propagan a los padres mediante el motor existente. Los auxiliares simultáneamente presentes como partidas presupuestarias se excluyen por ahora para evitar copias económicas independientes. Se añaden pruebas unitarias de representabilidad, ciclos, ausencias, máscaras y redondeos y contraste de persistencia/edición de auxiliares. La ejecución 50153471535 está pendiente al escribir este registro; no sustituir los recuentos anteriores hasta obtener su resultado.

## Pendiente

- Verificación de nuevas reglas de bases porcentuales y diferencias de redondeo en 87 líneas (80 y 7 respectivamente).
- Reglas de edición de porcentajes con máscara, datos ausentes y JURCAB.
- Auxiliares compartidos con partidas del presupuesto y clasificación definitiva.
- Mediciones, certificaciones, biblioteca residual, interfaz y regresión de la nueva revisión.
- Versiones recientes con factores de expresión, subtotales jerárquicos y órdenes de cambio: se necesitan muestras verificables. No interpretar automáticamente fechas de obra como versión de formato.

La rama principal no se modifica.
