# Mediciones de formatos modernos — 2026-12-17

Se recuperaron los archivos públicos de la ejecución [50049201288](https://github.com/jgraciar/ingepresupuestos/actions/runs/50049201288), artefacto 17114021432, y se ejecutó localmente el lector `core/mediciones_modernas.py` sobre cuatro binarios completos y los dos catálogos de Madrid 2026.

| Obra | Familia/revisión | Conceptos | Relaciones leídas por el lector anterior | Registros de medición | Con comentario | Con dimensiones | Referencias incompletas |
|---|---|---:|---|---:|---:|---:|---:|
| Proyecto modificado Navarra 2022 | 12/0 | 282 | 280 | 306 | 112 | 300 | 0 |
| San Jorge 2020 | 10/2 | 1709 | Rechazo: concepto de relación ausente | 544 | 289 | 500 | 1 |
| Descalzos derribo 2025 | 12/11 | 1995 | 3504 | 1534 | 870 | 1185 | 0 |
| Descalzos 2025 sin adjuntos | 12/9 | 1819 | Rechazo: valor de relación incoherente | 1202 | 817 | 1105 | 0 |
| Total obras | | 5805 | | 3586 | 2088 | 3090 | 1 |

La tabla de mediciones es de tipo 6 en familia 10 (un índice de 44 bytes con claves y puntero) y de tipo 5 en familia 12 (dos índices recíprocos de ocho bytes). Las cabeceras miden 8 y 16 bytes respectivamente. Los 3586 registros tienen longitudes coherentes, identificadores sin duplicados, punteros válidos y terminador. Se leen claves, comentarios y las cuatro dimensiones observadas en etiquetas 15–18/16–19; los valores ausentes se mantienen como None. Los dos catálogos no tienen esta tabla y devuelven cero registros.

Contraste de parejas padre/hijo con BC3: Navarra 2022, 167 de 167; San Jorge, 311 de 312; Descalzos sin adjuntos, 236 de 236; derribo, 41 de 277. El BC3 de derribo contiene solo 106 parejas M frente a 277 nativas; no se puede asumir equivalencia de revisiones. El BC3 puede incluir registros M sin líneas explícitas. La referencia incompleta de San Jorge (padre 2.2, hijo 107087) queda señalada y no se autoriza su importación. Los rechazos del lector de relaciones revelan variantes adicionales que deben estudiarse, no suprimirse.

Todos los registros tienen un sufijo que comienza en etiqueta 20 y sigue pendiente de interpretación económica (indicadores, valores acumulados, fases y otros campos); no se inventan cantidades ni certificaciones. Tres pruebas unitarias nuevas superadas localmente. El trabajo no autoriza la importación editable ni publica muestras originales. Queda pendiente contraste de dimensiones y parciales con BC3, variantes de relaciones y certificaciones.
