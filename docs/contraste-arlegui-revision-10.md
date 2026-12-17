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

## Cierre del ensayo económico y de mediciones

El lector core/proyeccion_revision_10.py conserva ocurrencias por pareja padre/hijo y ruta ordinal, cantidades ausentes y original íntegro. Los índices adicionales se mantienen en el binario; no se interpretan como certificaciones. De las 283 líneas, 238 concilian con dimensiones y parcial a dos decimales; las otras 45 carecen tanto de dimensiones como de parcial y se proyectan como líneas vacías de importe cero. Las 120 parejas concilian con el metrado proyectado (119 con subtotal nativo; una sin subtotal ni cantidad). Se conservan las 96 cantidades ausentes en el mapa de procedencia.

La ejecución [50132193348](https://github.com/jgraciar/ingepresupuestos/actions/runs/50132193348) superó el ensayo SQLite en Linux y Windows. Resultado Linux: 236 filas (20 capítulos, 216 partidas), 216 textos extensos persistidos, 120 partidas medidas, 283 líneas, 45 códigos de partida distintos. PEM 147405,85; edición de cantidad 147410,65; edición de línea de medición 150113,05; ambos restauran 147405,85. La edición de una ocurrencia no cambia la hermana de otro capítulo. Se verifican todos los importes individuales, los textos y la recuperación del original por SHA-256. El flujo [50132291606](https://github.com/jgraciar/ingepresupuestos/actions/runs/50132291606) añade las tres pruebas unitarias antes del ensayo; Linux superado, Windows y macOS pendientes de confirmar al registrar este resultado.

Estado: ensayo económico, textos y mediciones de esta muestra cerrado en Linux/Windows; macOS pendiente. No equivale a importador público integrado en interfaz, ni a interpretación del pie nativo, certificaciones, otros archivos de revisión 10 o coincidencia con el PDF de otra versión. Mantener importacion_autorizada=False hasta el cierre de esos alcances. Main intacta.
