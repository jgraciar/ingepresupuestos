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


## Coeficiente porcentual a tres decimales y conceptos sin naturaleza

La ampliación de auxiliares superó Linux, Windows y macOS en 50153471535: 644 grupos editables (454 de 12/9 y 190 de 10/2, incluidos 16 auxiliares).

En los dos originales se comprobaron localmente 748 líneas porcentuales con coeficiente explícito: en todas, la base observada coincide con la suma de parciales de la máscara correspondiente y el coeficiente redondeado coincide con ROUND(base/100,3). Son 709 líneas de 12/9 y 39 de 10/2. En 87 líneas el parcial calculado redondeando dicho coeficiente difiere del porcentaje directo. Se añaden las modalidades explícitas %prev3 y %ci_prev3 al motor, sin modificar %prev ni %ci_prev históricos. Se admite solo máscara vacía y base de todos los anteriores comprobada. El precio/base mostrado es el coeficiente efectivo multiplicado por 100. Se adapta la fórmula de comparativos Excel y el reconocimiento de costes indirectos en el complemento español; su regresión queda pendiente.

La ejecución 50155690067 superó Linux (10 pruebas unitarias, dos originales persistidos, edición y restauración):
- 12/9: 525 ACU de partidas, 3 auxiliares, 20 archivados.
- 10/2: 183 ACU de partidas, 13 auxiliares, 55 archivados.
- Total 724 de 799 grupos editables; PEM y pie intactos.

Contraste adicional: las 75 líneas de clase 9 ordinaria de 10/2 tienen tipo 0 en el BC3 independiente (naturaleza no asignada) y sus unidades coinciden. Las 34 ocurrencias ordinarias sin unidad (31 de 12/9, 3 de 10/2) también se exportan con unidad vacía. Se admite su cálculo cuando cantidad y precio constan, conservando la unidad vacía y la clase de origen en el mapa. La asignación MAT del motor para conceptos sin naturaleza es provisional, no acredita clasificación. Estimación local de selección: 775 de 799 grupos editables; no es una validación de persistencia. Ejecución 50156080589 en cola al registrar este texto.

JURCAB: se verificó de nuevo el concepto 1.15 (identificador 176) y la relación 1737. El concepto no tiene precio, unidad ni resumen y la relación no contiene valores de cantidad (campo 5); los campos adicionales no acreditan una cantidad presupuestaria. El BC3 confirma ausencia de descripción y precio/cantidad cero. No se asigna 1,15 a un precio por coincidir con el código ni se inventa el desglose de 1,55.

Pendientes: máscaras no vacías (F y U), líneas sin coeficiente explícito, discrepancia JURCAB, auxiliares compartidos y clasificación definitiva. Las reglas recientes posteriores a 2024 requieren nuevas muestras. Main intacta.
