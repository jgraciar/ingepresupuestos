# Auditoría económica de formatos modernos — 2026-12-17

Se ejecutó localmente `auditar_economia_moderna()` sobre los dos binarios completos del catálogo Madrid 2026. Los resultados son idénticos entre ambas variantes. Tres pruebas unitarias adicionales superadas localmente.

| Comprobación | Cada variante |
|---|---:|
| Grupos no capítulo con precio declarado | 17427 |
| Coincidencia exacta del recálculo a dos decimales | 17249 |
| Diferencias de -0,01 | 170 |
| Diferencias de -0,02 | 7 |
| Diferencias de -0,04 | 1 |
| Grupos no capítulo sin precio declarado, excluidos del recálculo | 2 |
| Relaciones de clase 9 en grupos auditados | 19370 |
| Bases porcentuales coincidentes con suma anterior | 19334 |
| Bases porcentuales no conciliadas | 36 |
| Cantidades/precios ausentes dentro de grupos auditados | 0 / 0 |

Hipótesis de contraste: orden físico, tres decimales para cantidad, dos para precio y parcial (ROUND_HALF_UP); normalización previa del ruido binario del precio a diez decimales. Se conserva el dato original. No es una regla universal ni una autorización de importación.

Contraste exploratorio con el BC3 en la variante 10: 19358 de 19370 relaciones porcentuales coinciden con precio del concepto dividido entre 100. Las doce excepciones corresponden al mismo código porcentual, con cantidad BC3 cero y precio de concepto 6. El campo 5/0 representa una base monetaria escalada para las relaciones porcentuales observadas; no un rendimiento general. Las otras 130 discrepancias anteriores se concentran en relaciones entre capítulos: 127 presentan cantidad nativa 1 frente a 0 y un sufijo opaco común; tres carecen del valor 5/0 frente a 1 en BC3. No se asigna significado a los indicadores sin corroborarlo con otra muestra.

Pendiente: resolver las 178 diferencias de precio, 36 bases y 2 grupos sin precio; comprobar el tratamiento de los doce porcentajes excepcionales y los indicadores de capítulos; contrastar obras y no solo catálogos. No se añaden originales ni se modifica main.

## Actualización: conciliación reproducida de los redondeos

El 17 de diciembre se ejecutó el lector y la auditoría corregida sobre `madrid2026.PrestoObra` y `madrid2026.Presto` completos, recuperados localmente del archivo de muestras. Al normalizar también la cantidad a diez decimales antes de aplicar ROUND_HALF_UP a tres, las 178 diferencias desaparecen en ambas variantes. Ejemplo: 2,6774999999999993 → 2,6775000000 → 2,678. El dato de origen se conserva; no se introducen correcciones específicas por partida. Con esta regla quedan inicialmente veinte bases porcentuales distintas de la suma anterior en orden físico. La partición estable de componentes ordinarios antes de porcentuales conserva el orden relativo dentro de ambos grupos y concilia las veinte restantes.

| Comprobación | Cada variante |
|---|---:|
| Descompuestos con precio | 17427 |
| Descompuestos con diferencia cero | 17427 |
| Bases porcentuales | 19370 |
| Bases conciliadas | 19370 |
| Grupos sin precio declarado | 2 (`###`, `R_A_I_Z`) |

Se trata de una hipótesis de cálculo corroborada en las dos representaciones del mismo catálogo, no dos obras independientes. No se resuelven por ello las doce diferencias de porcentaje exportado a BC3 ni las 130 relaciones entre capítulos: siguen pendientes de interpretación y contraste. Tampoco se autoriza aún importación editable ni se extrapola a otros catálogos con reglas de precisión diferentes. Se añaden casos de prueba para puntos medios y componentes insertados después del porcentaje.
