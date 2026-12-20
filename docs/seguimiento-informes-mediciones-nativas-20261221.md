# Seguimiento de informes de mediciones nativas — 21/12/2026

Rama de integración: `candidato-integracion-nativa`. Commit comprobado: `9e9fe2bb149f4c07634b85d27608be9295822e88`.

## Avances efectivos

- Proyección de informe basada en la planilla activa verificada por el motor; preserva marca, texto original, expresión vigente, cuatro factores, ausencias, ceros explícitos, parciales y total exacto con precisión local.
- Hoja XLSX «Metrados nativos» separada de las mediciones convencionales, también llamada por el expediente completo. Valores numéricos cuando son representables en la precisión de la hoja de cálculo; resto como texto exacto. Los comentarios y las expresiones nunca son fórmulas ejecutables. Exportación desde el editor habilitada.
- Informe HTML con representación de la misma planilla; impresión desde el editor todavía bloqueada hasta comprobar el PDF final. La ruta de PDF antigua y la exportación de proyecto SQLite rechazan planillas nativas en vez de perder sus expresiones y origen.
- Pruebas específicas: 14 correctas (motor, revisión y representación de informes); las cuatro nuevas incluyen reapertura XLSX y contraste HTML de 10 originales, 336 planillas y 3730 líneas, precisión local, texto no ejecutable, proyecto mixto, subpresupuesto y protección del fichero de destino. Las pruebas usaron sustitutos que rechazan cualquier llamada de autentificación o renderizado Qt en el entorno local; se ejecutaron los exportadores XLSX y HTML, no la aplicación gráfica.

## Pendiente

Validación de los PDF finales con PySide6 y revisión de paginación/legibilidad; conversión ODS real, informes globales de presupuesto con precisión local, exportación BC3 y transporte reversible de revisiones nativas en SQLite. No se ha activado ninguna importación general ni se han lanzado regresiones globales. Sin cambio en main.
