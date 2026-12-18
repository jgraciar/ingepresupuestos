# Auditoría binaria: MEN CFB v3 y certificaciones de variante 6

Fecha: 2026-12-18. Fase 7. Implementaciones de lectura y contraste; no habilitan
la importación a la base de datos de la aplicación.

## MEN

Artefacto de muestras del repositorio: 17241456919.
SHA-256 del ZIP: `2df4358dce00776e122c158bf57b769d0b9a2065de2700e6aab715375c297596`.
Se leyeron los 17 archivos MEN con firma CFB v3. Otros dos archivos de
macros de formato Jet son copias idénticas y no son obras CFB: se rechazan.
No se ejecutaron ni se redistribuyen macros ni archivos de terceros.

El contenedor sigue la especificación pública MS-CFB (FAT, mini FAT,
directorio; <https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-cfb/>).
El lector rechaza cadenas cíclicas, solapamientos, referencias fuera del
archivo, directorios inalcanzables y variantes no comprobadas.

| Tabla | Evidencia contrastada |
|---|---|
| 30000 / c30000 / i30000 | Conceptos de 148 bytes; índice de registros y códigos de 16 bytes; unidad, resumen, precio (double en 124), cantidad agregada (double en 132). |
| 20000 / c20000 | Relaciones de 100 bytes; identificadores de padre e hijo, código, cantidad double en 44. |
| 40006 | Índice de relaciones salientes; orden lógico contrastado con el multiconjunto de cada padre. |
| 40000 | Bloques de texto; 1514 decodificados en CP1252, dos comprimidos conservados sin interpretar. |
| 41000 | 336 bloques asociados a relaciones activas; contenido íntegro conservado. |
| GENCAB | Cabecera conservada; aún no se interpreta. |

Las listas de huecos distinguen registros eliminados de registros activos.
Resultado agregado: 3236 conceptos, 5252 relaciones, 322 huecos de conceptos,
990 huecos de relaciones y 23 referencias a identificadores no resueltos.
No se inventan conceptos de destino. Las 19 raíces con relaciones (17
archivos, dos incluyen una segunda raíz) concilian por suma de parciales
redondeados a céntimos. La coincidencia no implica conciliación de todos
los desgloses: existen discrepancias en capítulos y/o descomposiciones.
La moneda de los ejemplos no está confirmada.

| Muestra | Conceptos | Relaciones | Importe raíz principal |
|---|---:|---:|---:|
| Cam02 | 82 | 111 | 0,00 |
| Cen02 | 1607 | 2134 | 0,00 |
| ana | 77 | 160 | 118300,59 |
| cap | 21 | 20 | 0,00 |
| chequeo | 11 | 10 | 0,00 |
| ejemplo | 585 | 1317 | 687342,87 |
| emedos | 63 | 74 | 0,00 |
| fenie | 73 | 82 | 0,00 |
| inge | 78 | 137 | 31772,78 |
| inge1 | 80 | 139 | 32147,60 |
| obra | 78 | 161 | 119496,23 |
| oferta | 77 | 152 | 107054,56 |
| oferta1 | 77 | 152 | 105379,34 |
| oferta2 | 77 | 152 | 115406,99 |
| oferta3 | 77 | 152 | 101673,94 |
| script | 83 | 113 | 0,00 |
| urba | 90 | 186 | 215054,19 |

Pendiente: compresión, significado de los bloques de mediciones y cabecera
económica, porcentajes, referencias especiales, contraste independiente
contra exportaciones y conexión a los importadores.

## Certificaciones: muestra didáctica con estados antes/después

Artefacto 17240203396.
SHA-256: `4eee3cd1962c83c96f7ab326d7761e908a3c8f1b5e6b9b2d40af992676284f3a`.
Se leyeron ambos tripletes DBD/IDX/DAT completos y seis pares históricos DBZ
(2 + 4), usando el lector de contenedor ya disponible en la rama candidata
de importación nativa. El código de esta aportación recibe registros
primarios desindexados; todavía no está conectado al flujo de importación.

El lector anterior rechazaba MEDIC v6 y condiciones v24. Se documentan
las estructuras observadas, sin extender el significado de campos opacos:

- DG_DATOSBDARQ v24: 248 bytes; GG en 67, BI en 75, impuesto en 83 y
  retención en 147 (double little-endian). Coinciden con el PDF (16 %, 6 %,
  20 %, 5 %). Variante limitada a etiqueta TVA observada; no se presupone que
  la estructura sea idéntica en otros idiomas/versiones.
- DG_DATCERTIF v6: número de periodos en 32; entradas de 46 bytes a partir
  de 36; impuesto en +1, acumulado en +9 y fecha en +25 (día/mes/año con
  desplazamiento de 1900, contrastado con el CSV). Se conserva la entrada.
- MEDIC v6: puestos con marcador 02 01, dos doubles, referencia opcional a
  TBLME; cola sin certificación de 14 bytes o cola con precio y puesto
  acumulado. Las magnitudes auxiliares y los indicadores se conservan; no se
  atribuye semántica a cada puesto intermedio. Se recalcula cada importe
  multiplicando el último puesto por el precio, con redondeo decimal a 2.
- Ausencia de DG_DATCERTIF y cabecera de cero periodos son estados distintos.

| Estado | Partidas con certificación | Acumulado binario | Recalculado |
|---|---:|---:|---:|
| Inicial y dos copias | 0 | ausente | 0,00 |
| Copia corregida 00 | 0 | 0,00 | 0,00 |
| Copia 01 (30/10/2020) | 4 | 2654,39 | 2654,39 |
| Copia 02 (30/11/2020) | 13 | 18509,97 | 18509,97 |
| Copia 03 y base corregida (31/12/2020) | 15 | 26145,08 | 26145,08 |

Los incrementos, 2654,39 / 15855,58 / 7635,11, concilian con el CSV del
artefacto. El PDF del periodo segundo declara base acumulada 18509,97;
GG 2961,60; BI 1110,60; subtotal 22582,17; impuesto 4516,43; retención sobre
base 925,50; líquido acumulado 26173,10; anterior 3724,10; líquido del
periodo 22449,00. No se generaliza la fórmula de retención a España.
Es un ejercicio documentado, no una prueba de pago efectivo.

Pendiente: contraste línea a línea con la exportación BC3, interpretación de
tablas de medición, historial de cantidades por periodo, integración,
variantes económicas españolas e importación persistente validada.
Artefacto adicional 17240902989 descargado e inventariado; lectura interna
pendiente. No se distribuyen archivos de terceros ni se modifican fuentes.

## Pruebas

`PYTHONPATH=. python -m unittest discover -s tests -p test_lectura_men.py`
(11 pruebas) y
`PYTHONPATH=. python -m unittest discover -s tests -p test_certificacion_nativa_v6.py`
(8 pruebas). Se verificaron los originales independientemente de los
fixtures sintéticos. Sin validación global ni integración en main.
