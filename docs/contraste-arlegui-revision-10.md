# Contraste de obra de pavimentación, familia 12/revisión 10

Muestra pública: expediente de Arlegui (Galar), 2401161315466177C6E6, recuperado en ejecución [50130904599](https://github.com/jgraciar/ingepresupuestos/actions/runs/50130904599).
SHA-256 del archivo nativo: 12a159156fd438c4c46b7e85eee70bd8a65822334e190557e351067c976e351e.
SHA-256 del PDF: e4f1de36aa6ab23375e723a7acc9ca39539a7f5cfdb7287720baeb7155eacdd3.
No incorporar los binarios al repositorio.

## Conciliación

El lector de índices, conceptos, relaciones en modo revisión y mediciones de la revisión 1ad3993 lee el original sin modificaciones. 77 conceptos, 239 relaciones y 283 registros de medición con referencias completas. La raíz económica VS tiene 20 capítulos y subcapítulos, 216 relaciones de partidas con 45 códigos distintos; tres relaciones adicionales pertenecen a la estructura interna. No hay análisis de precios bajo las partidas de clase 5.

| Concepto | Nativo | PDF |
|---|---:|---:|
| Firmes | 142154,92 | 142154,92 |
| Contraincendios | Ausente | 3000,00 |
| Residuos | 1502,25 | 1502,25 |
| Seguridad y salud | 3748,68 | 3748,68 |
| PEM | 147405,85 | 150405,85 |

Se recalcularon todos los 20 capítulos y la raíz mediante cantidad y precio de partida redondeados, parcial a dos decimales y suma jerárquica. Tanto con dos como con tres decimales en cantidad se obtiene el importe nativo en todos los capítulos. No es prueba para elegir una precisión general. La diferencia documental es un capítulo ausente, no un fallo del lector. No imponer pie económico del PDF al archivo nativo sin evidencia adicional.

## Nuevas condiciones de importación

- La identidad de la partida debe incluir capítulo y código; la clave de concepto sola pierde ocurrencias. No hay duplicados de pareja padre/hijo en las 216 relaciones de partidas.
- 96 relaciones de partidas carecen del valor 5/0 y terminan en 00; la hipótesis de proyección con cantidad cero concilia todos los capítulos, pero debe preservar la ausencia nativa. 9 relaciones de 1.2 contienen además índice 1 con valor 1; su significado queda pendiente.
- 283 líneas de medición en 120 parejas. El lector de acumulados suma los subtotales de índice 0 y reproduce las cantidades de 119 parejas a dos decimales. En 01.09/6.1 están ausentes el subtotal y la cantidad de relación; no inventarlos.
- Los sufijos de las 283 líneas se leen completos; 238 tienen al menos una regla de parcial compatible, las restantes requieren clasificar las ausencias o la regla de cálculo. La ausencia de expresiones explícitas en esta muestra no generaliza a otras variantes.
- Pendiente: proyección y persistencia de partidas repetidas, interpretación de índices adicionales, edición de mediciones y contraste con documentación de la misma versión. No se autoriza importación general ni se modifica main.
