# Fase 7: vinculación explícita de mediciones IC v17 y auditoría integrada

## Corpus original y recuperación

Se han reabierto los ZIP originales de los artefactos 17240902989,
17244025091 y 17241122454. Se han desindexado de nuevo 56 estados
(tripletes y revisiones DBZ; incluyen duplicados y revisiones).
Un triplete sigue incompleto por falta de IDX y queda fuera.
Se recuperan 43 223 apariciones de IC v17 y 188 de IC v16.
No significa que todos los campos de los conceptos estén interpretados.
Las referencias explícitas de medición examinadas se encuentran
en registros IC v17 de tipo 3.

Se identifica una ventana de relación mediante el código de concepto hijo
precedido por indicador 01 y longitud u16, el código existente en el mismo
índice, la marca 01 0e 00 y clave MEDIC/MEDCER de 14 bytes.
En variantes MEDIC la referencia empieza 56 bytes después del fin del
código hijo; en MEDCER histórico, 68 bytes después. Se comprueban
también los campos de control, cuatro doubles finitos desde el
desplazamiento 6 tras el código hijo y dos bytes cero tras la referencia.
Los textos de unidad, resumen y descripción se han delimitado antes
de buscar las ventanas. No se asigna un vínculo mediante coincidencia
de cantidad; las referencias ambiguas, ausentes o duplicadas se notifican.
No se afirma que se haya interpretado el registro IC completo.

| Familia de medición | Referencias recuperadas |
|---|---:|
| MEDIC | 229 |
| MEDCER | 32 |
| Total (apariciones por estado) | 261 |

Las 261 referencias se asocian a un único par padre/hijo existente
y al registro de medición original, sin huérfanas ni duplicadas.

El cuarto double de relación coincide con el puesto 4 de MEDIC y
el puesto 2 de MEDCER (puestos numerados desde cero). 258 coincidencias
exactas y tres diferencias limitadas al residuo de representación
binaria (7,11e-15 aproximadamente). La comparación no cambia los
valores originales. Los otros dos pares candidatos muestran que los
puestos no pueden deducirse solo por coincidencia numérica.

| Comparación, índices desde cero | Exactas | Residuo binario | Diferencias |
|---|---:|---:|---:|
| MEDIC, double 1 / puesto 0 | 152 | 3 | 74 |
| MEDIC, double 2 / puesto 3 | 195 | 3 | 31 |
| MEDIC, double 3 / puesto 4 | 226 | 3 | 0 |
| MEDCER, double 1 / puesto 0 | 32 | 0 | 0 |
| MEDCER, double 2 / puesto 0 | 32 | 0 | 0 |
| MEDCER, double 3 / puesto 2 | 32 | 0 | 0 |

## Contraste con BC3

Se contrastaron los cuatro pares homónimos del artefacto 17241122454
con el lector BC3 existente. Se busca la relación por el código padre
y el hijo explícitos, no por el precio o rendimiento. Los dos primeros
doubles de las relaciones coinciden con factor y rendimiento de ~D.

| Archivo | Relaciones contrastadas | Coincidencias |
|---|---:|---:|
| Escuela | 2 | 2 |
| Aseos públicos | 5 | 5 |
| Viviendas 11 y 12, inicial | 15 | 15 |
| Viviendas 11 y 12, corregida | 15 | 15 |
| Total | 37 | 37 |

Se conservan los candidatos numéricos y diferencias; la coincidencia
se mide a seis decimales. No se equiparan los otros valores a los
rendimientos BC3 ni se garantiza que los archivos homónimos sean
siempre la misma revisión. No se deduce cuál es el puesto contractual
en toda obra.

## Medición residual

La tabla TBLME_00000015 de garageQtesCORREC.dbd se asocia a la
relación IC02 -> ICENC010, revestimiento de mortero de cemento (m²),
medición MEDIC_00000005. Sus cuatro valores de relación son
1; 47,019; 73,404; 0. En los estados del ejercicio paramétrico,
los valores son 1; 47,019; 47,019; 47,019 y las tablas de medición
se recalculan correctamente. En el ejercicio modificado, 73,404
se lee tanto en el puesto 3 de MEDIC como en el tercer double
de la relación; no es una errata aislada de lectura. El puesto 4
es 0 y no tiene tabla. El cálculo de las líneas y del subtotal
especial aún no reproduce 73,404. Se mantiene la cantidad original
y se conserva el estado pendiente del cálculo, sin forzar una fórmula.

## Auditoría coordinada

La nueva entrada de solo lectura combina economía v24/v19,
tablas detalladas, referencias de IC y certificaciones de resumen v5/v6
de una misma base. Permite partir de un par IDX/DAT validado
o de cada instantánea de un DBZ; no mezcla revisiones. El BC3
opcional se contrasta únicamente contra el estado al que corresponde.
Las configuraciones MEDIC_*_CFG se mantienen separadas.
Un resumen ausente no se transforma en una certificación de cero.
No se generalizan las familias de certificación simultáneas.

Resultado de ejecutar sobre los 56 estados originales, precisión
de medición de contraste de tres decimales:

- 56 cabeceras económicas leídas.
- 480 puestos con tabla conciliados, 1 pendiente.
- 261 referencias vinculadas sin errores.
- 6 estados con certificaciones conciliadas (2 v5, 4 v6), 1 estado
  con cabecera v6 y cero periodos, 49 sin cabecera de certificación.
  Los seis estados no equivalen a seis obras independientes.

86 pruebas dirigidas superadas (13 nuevas). No se activa persistencia,
no se fusiona con main ni se ejecuta la validación general.
El siguiente paso es contrastar el nivel semántico de los puestos y
los campos de aplicación efectiva del pie económico y conectar
los resultados con la proyección editable existente en la rama
candidata, sin perder las diferencias y metadatos de origen.
