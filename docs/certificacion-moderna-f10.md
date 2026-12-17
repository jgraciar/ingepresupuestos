# Certificaciones de familia 10, revisión 2 — 2026-12-17

Muestra oficial recuperada de la ejecución 50049201288: presupuesto San Jorge 2020. El calendario y las relaciones económicas fueron leídos localmente sobre el binario íntegro mediante `core/certificacion_moderna_f10.py`. No se publica el original.

- Tabla 3: 55 registros, tres índices recíprocos de 16, 10 y 9 bytes; 12 fechas de clase 5 con número de fase 1–12, correspondientes a los cierres mensuales de 2011. Otras 43 fechas de distintas clases se conservan; no se confunden con certificaciones emitidas.
- Tabla 8: 351 registros, tres índices recíprocos de 47, 44 y 11 bytes. Se comprobaron longitudes, identificadores, punteros y claves completas. 343 registros de clase 1 y ocho de clase 2.
- Dos fases con importe registrado: 31/01/2011 (4683,65), 28/02/2011 (123,32). Suma 4806,97 a dos decimales. Los importes de calendario (8/1) coinciden con la relación raíz de clase 2 (7/1) y su acumulado de clase 1. Las fases 3–12 del calendario no tienen importe en dicho campo.
- En la relación 11.01/10UMOB004 la fase 1, clase 2, contiene cantidad 26,1 (6/1); la medición secundaria con indicador 1 coincide. En la relación 12/07USV100 la fase 2 contiene cantidad 2 y su medición secundaria con indicador 2 coincide. No se mezcla con cantidades presupuestarias.
- Se preservan las etiquetas no interpretadas. Los datos monetarios son valores nativos sin modificación; los importes anteriores se muestran a dos decimales.

La muestra contiene datos explícitos de certificación; todavía no acredita por sí sola que las certificaciones se emitieran o pagaran. No se dispone de documentos de certificación independientes de esta obra para verificar sus pies, impuestos o fechas de emisión. Queda pendiente reconstruir los importes por partida, la jerarquía (hay una relación adicional 02/12 que no debe sumarse indiscriminadamente), el pie económico y la persistencia editable; la variante moderna de familia 12 aún requiere muestra con certificaciones pobladas. No se modifica main.
