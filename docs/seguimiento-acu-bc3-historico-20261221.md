# ACU autónomos históricos BC3 — 21/12/2026

Código validado: `135f7733709d4c61f2471bb033fbdfc626d72c1a` en `candidato-integracion-nativa`.

## Resultado en OB-3 (sin cargar PZH)
- 350 partidas, de las cuales 349 disponen de descomposición D original.
- Antes: 41 análisis archivados, 309 partidas con ACU según el importador general (incluida una línea de precio directo artificial).
- Ahora: 348 ACU originales editables, 1 análisis original archivado y 1 partida de precio directo sin D. Se recuperaron exactamente 40 de los 41 archivados anteriores.
- 1.587 líneas de ACU activas, 590 líneas porcentuales dinámicas, 117 recursos de tipo 0 proyectados provisionalmente como material, 10 líneas con unidad UD cuya interpretación porcentual se verifica por código, tasa y precio completo. Los porcentajes no se congelan como importes monetarios.
- El análisis restante declara PU de 277,00 €, pero la suma reproducible de sus componentes es 133,01 €. No se ajustan cantidades ni se inventan diferencias; permanece archivado.
- PEM 842.818,85 €, ningún PU activo inconsistente; las 350 planillas y 1.255 líneas de medición siguen disponibles.
- Exportación BC3 de mediciones sin cambios idéntica al original. Tras editar una unidad: PEM 842.854,83 €, importación de la revisión con 348 ACU activos, 1 archivo y nueva exportación idéntica.

## Modalidad
`guardar_presupuesto_bc3(..., politica_precios='declarados', mediciones_historicas=True, acu_historicos=True)`. CLI: `PYTHONPATH=. python scripts/planillas_bc3_historicas.py BASE.db importar ARCHIVO.bc3 --acu-historicos --confirmar`. Es optativa; el comportamiento anterior se mantiene.

Se exige la variante con registro K contrastado, precisión global 2/2/4 y descomposición de hojas con factor uno. Para porcentajes se utiliza la máscara del código fuente, sobre líneas anteriores incluidas otras porcentuales, redondeo base/100 a tres decimales y tasa a precio de dos decimales. Se verifica el cálculo independiente Decimal, el motor editable y cada parcial materializado. La unidad original UD se acepta exclusivamente si el código, la tasa, naturaleza y total encajan, y la alternativa ordinaria no reproduce el mismo PU. Se archivan ambigüedades, auxiliares anidados, factores o reglas fuera de alcance. Código, unidad y naturaleza originales quedan documentados; el tipo 0 de hoja no se considera una naturaleza demostrada.

No se fusionan recursos por descripción ni se normalizan o rellenan precios: se preservan los códigos fuente y se añaden sufijos de colisión compatibles con las máscaras. Esta modalidad no enriquece la biblioteca CU general. La evidencia de cada ACU se persiste en `bc3_acu_historicos` junto a los IDs y parciales comprobados; la fuente BC3 sigue íntegra y la edición de mediciones mantiene sus protecciones. La huella de revisión incluye la evidencia. La edición de rendimiento de un análisis sintético reproduce dinámicamente ambos porcentajes y el PEM. La edición de ACU aún **no** puede exportarse por el modo de revisión de mediciones; se rechaza para no perderla.

## Pruebas
140 pruebas dirigidas BC3/PZH/OLE: 130 superadas, 10 omitidas por ausencia de muestras. Tres pruebas específicas de ACU histórico: caso sintético de máscara, redondeo, colisión de código, edición, precio directo; rechazo de unidad ambigua y precisión incompatible; obra real comparada con el modo anterior. Las tres se repitieron tras ampliar la verificación de ida y vuelta de la revisión de mediciones con ACU activados. Sin regresión general ni validación Qt; entorno sin Werkzeug, sustituto que falla si se utiliza autenticación (no ejercitada). No se publican las muestras originales.

Pendiente: revisar documentalmente el ACU discrepante si se consigue otra versión de la obra, exportar cambios de rendimientos y precios de ACU con conservación de fuente y dependencias, e integrar edición en Qt.
