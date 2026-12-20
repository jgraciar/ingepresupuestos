# Exportación BC3 de mediciones nativas — 21/12/2026

Rama candidata: `candidato-integracion-nativa`. Commit comprobado: `c57ba6535d61141249689e0c8dff32bcef73b6ca`.

## Cambios

- Incorporación selectiva de los tres componentes de exportación ya desarrollados en `exportacion-bc3` (referencia `a77a7b1b6a17dc60685d8191640c7c09ae40c65e`), adaptados al motor nativo y a la configuración de precisión disponible en la rama candidata. No se fusionó la rama completa ni se cambió su contenido.
- Conversión económica explícitamente autorizada con `permitir_mediciones_equivalentes=True`. Una fila nativa produce una línea ordinaria BC3: conserva las cuatro dimensiones si el producto exacto reproduce su parcial sin fórmula o ceros neutros; en otro caso conserva el parcial exacto como cantidad. Comentario con fila, marca, precisión, cuatro factores, expresión y texto original, escapando los separadores reservados.
- DS y DSP suficientes para las planillas nativas, sin aumentar la precisión de valoración que se aplica a las partidas ordinarias. Una conversión nativa no genera líneas de extensión tipo 3; ante redondeos mixtos ordinarios que las exigirían, rechaza la exportación.
- El lector identifica las líneas equivalentes, comprueba los parciales contra los totales y el rendimiento y avisa de que no son planillas nativas editables. La persistencia rechaza una configuración de precisión insuficiente, sin cambiar preferencias globales. La copia SQLite sigue siendo el formato reversible.

Referencia de estándar consultada: [FIEBDC-3/2024, registros K y M, pp. 6-7 y 22-23](https://www.fiebdc.es/web2/datos/uploads/Formato-FIEBDC-3-2024.pdf). No se atribuye semántica estándar a las marcas de origen.

## Contraste

22 pruebas específicas correctas, cuatro nuevas. Se generó y releyó un BC3 estructurado de contraste con conceptos neutrales y las mediciones de 10 originales, 336 planillas y 3730 filas; cada parcial y cada cantidad concilió y se interpretó el presupuesto generado mediante el importador. Una prueba independiente usó el adaptador SQLite real en un proyecto mixto, comprobando el coste directo, precisión y protección del fichero existente. Se verificaron fórmulas, ceros explícitos, caracteres reservados, ausencia de extensiones en exportaciones nativas, detección de alteración y rechazo por precisión insuficiente. Esquema local reducido; sustitutos de autenticación y Qt que rechazan llamadas a esas funciones.

## Pendiente

Validación de la incorporación al escritorio y persistencia completa de BC3 en una instalación, contraste con otras aplicaciones, compatibilidad de los informes globales con precisión local y verificación gráfica PDF/ODS. No se ha modificado main ni iniciado la regresión general. No se afirma una exportación BC3 nativa reversible.
