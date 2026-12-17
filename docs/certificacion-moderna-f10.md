# Certificaciones de familia 10, revisión 2 — 2026-12-17

Muestra oficial recuperada de la ejecución 50049201288: presupuesto San Jorge 2020. El calendario y las relaciones económicas fueron leídos localmente sobre el binario íntegro mediante `core/certificacion_moderna_f10.py`. No se publica el original.

- Tabla 3: 55 registros, tres índices recíprocos de 16, 10 y 9 bytes; 12 fechas de clase 5 con número de fase 1–12, correspondientes a los cierres mensuales de 2011. Otras 43 fechas de distintas clases se conservan; no se confunden con certificaciones emitidas.
- Tabla 8: 351 registros, tres índices recíprocos de 47, 44 y 11 bytes. Se comprobaron longitudes, identificadores, punteros y claves completas. 343 registros de clase 1 y ocho de clase 2.
- Dos fases con importe registrado: 31/01/2011 (4683,65), 28/02/2011 (123,32). Suma 4806,97 a dos decimales. Los importes de calendario (8/1) coinciden con la relación raíz de clase 2 (7/1) y su acumulado de clase 1. Las fases 3–12 del calendario no tienen importe en dicho campo.
- En la relación 11.01/10UMOB004 la fase 1, clase 2, contiene cantidad 26,1 (6/1); la medición secundaria con indicador 1 coincide. En la relación 12/07USV100 la fase 2 contiene cantidad 2 y su medición secundaria con indicador 2 coincide. No se mezcla con cantidades presupuestarias.
- Se preservan las etiquetas no interpretadas. Los datos monetarios son valores nativos sin modificación; los importes anteriores se muestran a dos decimales.

La muestra contiene datos explícitos de certificación; todavía no acredita por sí sola que las certificaciones se emitieran o pagaran. No se dispone de documentos de certificación independientes de esta obra para verificar sus pies, impuestos o fechas de emisión. Queda pendiente reconstruir los importes por partida, la jerarquía (hay una relación adicional 02/12 que no debe sumarse indiscriminadamente), el pie económico y la persistencia editable; la variante moderna de familia 12 aún requiere muestra con certificaciones pobladas. No se modifica main.

## Conciliación por partida y fase

Se ejecutó localmente el módulo `core/auditoria_certificacion_f10.py` sobre el original de San Jorge recuperado del artefacto 17114021432. Las dos partidas alcanzables desde la raíz de la fase coinciden con sus mediciones secundarias (indicador principal 3, índice de fase 1 o 2). El precio actual de concepto de índice 1 reproduce los importes declarados mediante ROUND_HALF_UP a dos decimales:

| Fase | Partida | Cantidad | Precio actual índice 1 | Importe recalculado | Importe raíz/calendario |
|---|---|---:|---:|---:|---:|
| 1 | 11.01/10UMOB004 | 26,1 | 179,45 | 4683,65 | 4683,65 |
| 2 | 12/07USV100 | 2 | 61,66 | 123,32 | 123,32 |
| Total | | | | 4806,97 | 4806,97 |

El acumulado de índice 1 del concepto raíz es también 4806,97. La fase 2 contiene además la relación 02/12 de 89,84, fuera de la rama alcanzable desde la raíz de esa fase. Se conserva separada; no se suma, no se elimina ni se determina su significado sin evidencia. Las diez fases sin importe se mantienen como fechas sin cantidad monetaria. El módulo devuelve importacion_autorizada=False y no altera los originales.

Los precios empleados son los de concepto presentes en el archivo, no una prueba independiente del precio histórico. Las relaciones de clase 2 contienen también valores de índice 0 diferentes (3497,60 y 98,46), que no se sustituyen ni se interpretan como precios certificados. El contraste no acredita emisión, pago, impuestos o pie de certificación. Tres pruebas unitarias nuevas superadas localmente; pendiente validación automática, recuperación del pie y persistencia de archivo histórico. No se modifica main.

## Persistencia del historial de revisión

Se incorporó `core/archivo_certificacion_f10.py`. Se ejecutó localmente con el binario íntegro de San Jorge (2245952 bytes, SHA-256 e5a1cdcbd937f175c7e5ffefcb86ed4624cb63090f6ebfa479c351eed599582b). El modelo JSON versionado contiene 55 fechas, 351 relaciones por fase, 544 mediciones y la auditoría de las doce fases. Tamaño del modelo: 371681 bytes; SHA-256 279d8e9b789f554ce9660c97a94713ad11683c81dd31e717cb414e93b5e20bef. Los bytes se codifican explícitamente como hexadecimal y los decimales como texto decimal etiquetado.

La prueba real creó una base SQLite temporal, archivó dos veces la fuente sin duplicarla, cerró la conexión, reabrió la base y recuperó exactamente el objeto preparado (original y modelo byte a byte). Se mantuvo el acumulado 4806,97 y las diez fases sin importe como valores nulos. Tres pruebas unitarias adicionales superadas localmente: persistencia y reapertura, confirmación y rollback exterior, rechazo de fuente alterada, modelo no reproducible y modificación posterior del modelo. Las pruebas unitarias aíslan lectores; el ensayo real anterior utiliza los lectores completos en la copia local de trabajo. Validación automática de la revisión publicada pendiente.

La tabla archivos_certificacion_f10 es un archivo de revisión independiente, no una importación editable ni un alta de periodos de certificación activos. No se resuelven por ello los precios históricos, el pie, las relaciones secundarias o la validación externa. No se modifica main ni se publican originales.
