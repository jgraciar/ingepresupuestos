# Contraste de las bases de recursos porcentuales PZH (2026-12-21)

Código probado y publicado en `candidato-integracion-nativa`: 720944551d3b545fd1d2331678354a613744e104.
Base: 9d937685c8dec36f137ab274df9a2fa03ef53cb9.
Continuación del contraste de detalle de medición. Evidencia por huellas en `evidencia-bases-porcentuales-pzh-20261221.json`. No se redistribuyen los originales.

## Regla de cálculo contrastada

En la variante probada, un recurso de clase 9 y un solo signo % en su código es porcentual; la clase 9 sola no basta. La cadena anterior al signo % selecciona las líneas anteriores con ese prefijo, incluidas otras líneas porcentuales. El prefijo vacío selecciona todas. Se usa el orden de intercambio BC3, no el orden físico ni el índice nativo. Tasa BC3 = precio del concepto / 100; cantidad PZH = base / 100. Las 559 cantidades presentes de OB-3 concilian exactamente o dentro del ruido IEEE-754 corroborado (346 exactas y 213 con diferencia binaria). Para el parcial se redondean la cantidad a tres decimales, el precio a dos y el producto a dos. La cantidad calculada a partir de la base exacta evita que el ruido binario altere un redondeo en empate. La función compara identidades completas, factores unitarios, cantidades, precios al céntimo y grupos completos. No activa el modelo editable ni cambia su política general.

OB-3: 591 porcentajes, 178 con máscara no vacía, 413 vacía. Se concilian las 559 bases de cantidad presente; otras 32 tienen base cero y cantidad nativa ausente. De estas 591, 70 dependen de condiciones explícitas (precio ausente frente a cero BC3, cantidad ausente frente a cero BC3 o base cero con cantidad ausente). No se escribe cero en los campos nativos. Se verifica por separado que las 1.098 identidades de precio presente coinciden al céntimo con BC3; otras 4 tienen precio ausente frente a cero.

## Contraste real de grupos

| Muestra | Grupos | Coincidencia sin condición | Coincidencia condicionada | Diferencia de suma | No unívocos |
|---|---:|---:|---:|---:|---:|
| OB-3 | 384 | 343 | 40 | 1 | 0 |
| OB-2 | 109 | 66 | 10 | 19 | 14 |
| M-A | 15.516 | 11.931 | 3.585 | 0 | 0 |
| M-2011 | 16.319 | 12.664 | 3.655 | 0 | 0 |
| M-2011 (copia) | 16.319 | 12.662 | 3.654 | 0 | 3 |

M-A y M-2011 reproducen todas sus sumas con la política contrastada, salvando las ausencias documentadas. La copia de M-2011 no es una muestra independiente. En OB-2 las 19 diferencias corresponden a descompuestos cuya suma es cero mientras su precio declarado es positivo; los 14 grupos no unívocos no se reconstruyen. En OB-3 se reproducen los 35 grupos de capítulo/raíz (33 sin condiciones, 2 condicionados), incluido su PEM de 842.818,85. De 349 descomposiciones de clase 5, 348 concilian (310 sin condición, 38 condicionadas) y una declara 277,00 frente a una suma de 133,01. El original preserva ambos importes. No se inventan recursos por la diferencia de 143,99. La precisión de 3 es una hipótesis global contrastada: con 2 decimales concilian 122 grupos de 384; con 4 o 5 concilian 341. No se selecciona una precisión distinta por fila para forzar el cierre.

## Reproducción y validación

`PYTHONPATH=. python scripts/auditar_bases_porcentuales_pzh.py PZH BC3 --decimales-cantidad 3`

Sin --detalle se producen huellas y recuentos; con --detalle figuran condiciones, bases y parciales. Se limita el cálculo a factores unitarios, códigos unívocos y formas contrastadas; cualquier línea no conciliada invalida las bases a las que afecta. Se diferencian cantidades ausentes de cero y las bases dependientes de hipótesis documentales.

10 pruebas nuevas; 91 pruebas PZH aprobadas, 8 omitidas por falta de sus muestras originales. Las dos funciones de autenticación no disponibles se sustituyeron por funciones que fallan si se llaman; no se ejercitó autenticación. Cinco parejas reales probadas, incluida una copia de seguridad. No se ejecutó regresión general o GUI. No se modifica la rama principal.

Siguiente: trasladar a un modelo PZH editable de forma explícita los capítulos y partidas conciliados, conservar las relaciones y mediciones originales, archivar los análisis incompatibles o no representables y no confundir hipótesis documentales con cantidades nativas. La fase 97 y las certificaciones reales siguen pendientes de evidencia.
