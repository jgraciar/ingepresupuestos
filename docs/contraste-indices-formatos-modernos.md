# Contraste de índices de formatos modernos — 2026-12-17

Se han analizado localmente dos contenedores nativos del mismo cuadro público de precios de Madrid 2026, acompañados de su BC3. Se mantiene la muestra fuera del repositorio.

| Campo | Familia 10, revisión 25 | Familia 12, revisión 12 |
|---|---:|---:|
| Tamaño (bytes) | 47288124 | 39341669 |
| Directorio (offset absoluto) | 1152 | 1347 |
| Inicio de conceptos | 1355 | 1558 |
| Registros | 42567 | 42567 |
| Códigos distintos | 42567 | 42567 |
| Códigos coincidentes con BC3 (normalizando # final) | 42554 | 42554 |
| Registros nativos adicionales | 13 | 13 |
| Registros con anexo opaco | 17475 | 17475 |

La primera tabla tiene dos índices recíprocos de punteros relativos al comienzo de la tabla. Familia 10: índices de 26 y 9 bytes, encabezado de registro de 12 bytes; familia 12: índices de 8 y 8 bytes, encabezado de 16 bytes. El primer índice de familia 10 conserva también el código. Ambos conjuntos de punteros coinciden sin duplicados. Los anexos se delimitan con el siguiente puntero y se preservan sin atribuirles un esquema no comprobado.

El módulo core/indice_conceptos_moderno.py se ejecutó localmente sobre los dos archivos completos con los resultados anteriores. Se superaron además tres pruebas unitarias de estructura y rechazo de corrupción. Siguiente paso: interpretar campos de concepto y precios por variante, verificar relaciones, mediciones y certificaciones sobre obras reales independientes. El lector de índices no autoriza aún una importación editable ni demuestra compatibilidad con todas las revisiones.
