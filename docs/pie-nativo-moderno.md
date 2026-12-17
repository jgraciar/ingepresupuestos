# Lectura nativa del pie económico — 2026-12-17

Sustituye la conclusión provisional de docs/inventario-fases-modernas.md sobre la falta de localización de los porcentajes. No se requieren cambios de cabecera ni parejas modificadas para estas variantes.

En familia 10/revisión 2, tabla 31, el nombre de variable es el campo 1, el valor textual el campo 2 y la descripción el campo 3. En familia 12/revisiones 0, 9, 10, 11, la tabla 24 contiene identificador, nombre y descripción; la tabla 30 almacena los valores por ese mismo identificador. Los cuatro registros económicos presentan tipo 5 y el valor binario IEEE 754 de 64 bits little-endian. El lector une las tablas por identificador, no por posición física. Los nombres de origen son PorGastosGenerales, PorBenIndustrial, PorIVAEjecución y PorIVA. Identificadores de las cuatro muestras de familia 12: sufijos 0020140, 0020141, 0020142 y 0020143.

| Muestra | GG | BI | IVA ejecución | IVA general |
|---|---:|---:|---:|---:|
| San Jorge 10/2 | 13 | 6 | 16 | Ausente |
| Navarra 12/0 | 6 | 9 | 0 | 0 |
| Descalzos sin adjuntos 12/9 | 10 | 5 | 21 | 21 |
| Arlegui 12/10 | 10 | 6 | 21 | 21 |
| Descalzos derribo 12/11 | 0 | 0 | 0 | 0 |

Lectura local efectiva de los cinco originales con core/pie_nativo_moderno.py. Los datos se contrastan con el PDF de Navarra (6/9, PEM 382106,37, GG 22926,38, BI 34389,57, total 439422,32), el PDF de Arlegui (10/6/21, aunque corresponde a otra revisión económica con PEM superior en 3000) y los registros K de los dos BC3 de Descalzos (10/5/21 y 0/0/0). El BC3 de Navarra y el de San Jorge no trasladan esos porcentajes; no sustituir el valor nativo por el de un exportado. No inferir el IVA general de San Jorge.

Como cálculo de contraste, aplicando GG y BI por separado al PEM y el IVA de ejecución sobre la suma:

| Obra | PEM | GG | BI | Antes de IVA | IVA | Total |
|---|---:|---:|---:|---:|---:|---:|
| Navarra | 382106,37 | 22926,38 | 34389,57 | 439422,32 | 0,00 | 439422,32 |
| Arlegui | 147405,85 | 14740,59 | 8844,35 | 170990,79 | 35908,07 | 206898,86 |
| Descalzos sin adjuntos | 2438841,83 | 243884,18 | 121942,09 | 2804668,10 | 588980,30 | 3393648,40 |
| Descalzos derribo | 347922,66 | 0,00 | 0,00 | 347922,66 | 0,00 | 347922,66 |

El cálculo no acredita por sí mismo el método de aplicación del impuesto en todas las variantes o las certificaciones. Falta trasladar el pie a proyectos editables, validar el motor con cada obra y comprobar otros rubros, descuentos y regímenes fiscales. Se conservan las ausencias distintas de cero. Main intacta.
