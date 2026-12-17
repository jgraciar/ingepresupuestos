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

## Campos numéricos de medición: contraste posterior

Ejecutado localmente `core/acumulados_mediciones_modernas.py` sobre los cuatro originales recuperados del artefacto. Los 3586 registros se leen sin error. Se preservan indicadores (etiqueta 20), subtotales (21), acumulados (24 en familia 10, 23 en familia 12), parciales explícitos (26 en familia 12), indicador 22 de familia 10 y el resto opaco. Ausencia no equivale a cero. No se asigna significado de fase a los índices.

| Obra | Subtotales explícitos | Acumulados indexados | Parciales explícitos |
|---|---:|---:|---:|
| Navarra 2022 | 167 | 305 | 0 |
| San Jorge 2020 | 2 | 521 | 0 |
| Descalzos derribo 2025 | 277 | 1499 | 1185 |
| Descalzos 2025 | 237 | 1167 | 1105 |
| Total | 683 | 3492 | 2290 |

Sumar los subtotales de índice 0 por pareja en familia 12 (sin usar el último registro físico) concilia con los registros M del BC3 a dos decimales: 167/167 en Navarra 2022, 236/236 en Descalzos sin adjuntos y 41/41 parejas comunes en derribo. En esta última obra 236 parejas nativas no tienen correspondencia BC3 y no se consideran validadas. La regla de suma es de contraste para las muestras, no una regla universal. La posición física no representa necesariamente el orden de cálculo.

En familia 10 no existe subtotal explícito para la mayoría de parejas. Una comprobación exploratoria del producto de dimensiones (parciales a dos decimales, excluyendo indicador principal 3) concilia 310/311 parejas comunes; la restante (7 frente a 14 en el BC3) presenta segundo índice de acumulación y necesita interpretación. Otra pareja carece de referencia completa. En Descalzos sin adjuntos la suma de parciales nativos concilia 236/236; el producto directo de dimensiones no reproduce todas las cantidades (18 parejas discrepantes). No se sustituyen las cantidades declaradas ni se inventan fórmulas.

Cuatro pruebas unitarias nuevas ejecutadas localmente sin fallo. Quedan pendientes fórmulas, orden lógico, semántica de índices y certificaciones. No se autoriza importación editable ni se publica main.

## Orden de líneas y discrepancia de San Jorge

La etiqueta 3 contiene un ordinal entero de 32 bits. Se conserva en MedicionModerna.ordinal. El módulo orden_mediciones_modernas devuelve una proyección independiente del orden físico; no renumera registros, no elimina huecos y no resuelve ordinales duplicados o mixtos por conjetura. Contrastado localmente sobre los cuatro originales:

| Obra | Grupos | Ordinal consecutivo | Ordinal con huecos | Sin ordinal | Ambiguos | Reordenados |
|---|---:|---:|---:|---:|---:|---:|
| Navarra 2022 | 167 | 3 | 2 | 162 | 0 | 5 |
| San Jorge 2020 | 312 | 12 | 24 | 272 | 4 | 16 |
| Descalzos derribo | 277 | 0 | 0 | 277 | 0 | 0 |
| Descalzos sin adjuntos | 236 | 60 | 8 | 168 | 0 | 18 |
| Total | 992 | 75 | 34 | 879 | 4 | 39 |

El orden explícito reproduce, por ejemplo, las líneas BC3 de San Jorge 1/USJDEM04 (ordinales físicos 1,3,2) y Navarra 02/02.21 (1,2,4,3). Los grupos sin ordinal conservan orden físico sin certificar que sea el lógico universal; los cuatro ambiguos quedan marcados. Once pruebas locales de mediciones, acumulados y orden superadas (cuatro nuevas).

La discrepancia de San Jorge 11.01/10UMOB004 se localiza en el original: la relación nativa contiene cantidad 14 en el índice 0 y 26,1 en el índice 1; los registros de medición contienen una línea presupuestaria de 7 con subtotal y acumulado 7 y otra línea con indicador principal 3, índice 1 y acumulado 26,1. El BC3 declara 14 tanto en D como en M, pero exporta una sola línea de 1 × 7. No se dobla la línea ni se mezcla el segundo índice. La cantidad declarada coincide, el desglose no, y queda una incidencia real de conciliación. No se atribuye todavía significado de certificación al índice 1. Los 754/755 del contraste anterior no cambian.

Pendiente: fórmulas, cuatro grupos ambiguos, referencia incompleta, interpretación de índices y conciliación de revisiones de obra. No se modifica main.

## Factores multiplicativos y precisión de los parciales

Se ejecutó localmente el nuevo módulo `core/formulas_mediciones_modernas.py` sobre los cuatro originales. Los sufijos de los 3586 registros se recorren hasta su final; los campos 27, 48, 49 y 69 se conservan sin atribuirles semántica. En Descalzos sin adjuntos se identifican 126 expresiones de factor en etiqueta 57, codificación 1, con indicador 67 igual a 1. Son literales decimales (1, 1.03, 1.06, 1.25, 2, 3, 4, 8 y 23). El BC3 las exporta ya evaluadas como cantidad; no contiene líneas de fórmula explícita. Ejemplo: 20 horas × 8 = 160. Las expresiones no literales quedan pendientes, nunca se ejecutan.

| Obra | Parciales explícitos | Producto con factor a 2 decimales | Requieren 3 decimales del parcial (sin redondeo previo) | Requieren redondeo previo de dimensiones a 2 decimales | Sin regla compatible |
|---|---:|---:|---:|---:|---:|
| Descalzos derribo 2025 | 1185 | 1185 | 0 | 0 | 0 |
| Descalzos sin adjuntos 2025 | 1105 | 1083 | 18 | 4 | 0 |
| Total | 2290 | 2268 | 18 | 4 | 0 |

Clasificación priorizada según las reglas probadas, no identificación inequívoca de la configuración: puede haber varias precisiones compatibles con la misma línea. Ejemplo de redondeo previo: 4 × 84,52566 se almacena como parcial 338,12, reproducible con 4 × 84,53. El módulo devuelve las reglas compatibles (dimensiones sin redondeo, 2 o 3 decimales; parcial 2 o 3 decimales) y conserva la precisión original. No corrige los valores almacenados. Las 1296 líneas restantes no tienen parcial explícito; no se incluyen en el porcentaje de coincidencia. Los 15 casos unitarios locales de mediciones, acumulados, orden y factores se superaron (4 nuevos). Pendiente: localizar las reglas de precisión declaradas en cabeceras, expresiones complejas, grupos ambiguos, variante de relaciones e índices de certificación. No se autoriza importación editable ni se modifica main.

## Recuperación de relaciones en modo revisión

Se amplió leer_relaciones_modernas(datos, revision=True) sin cambiar la interpretación ni los límites de índices del modo estricto predeterminado. La revisión conserva claves cuyo concepto no existe, índices 2–4 de etiqueta 5 y campos adicionales 3, 4, 8, 12/18 y 13/19 como bytes; no les asigna semántica. Los índices duplicados o superiores a 4 siguen rechazándose. La cola no interpretada queda delimitada por los offsets originales.

Ejecutado localmente sobre los cuatro originales:

| Obra | Relaciones recuperadas | Referencias incompletas | Valores de índices 2–4 |
|---|---:|---:|---:|
| Navarra 2022 | 280 | 0 | 0 |
| San Jorge 2020 | 3228 | 2 | 0 |
| Descalzos derribo 2025 | 3504 | 0 | 0 |
| Descalzos sin adjuntos 2025 | 3495 | 1 | 71 |
| Total | 10507 | 3 | 71 |

San Jorge: las relaciones ED028/E31240MT132 (cantidad 1,1) y ED058/E31240MT132 (cantidad 8) hacen referencia al mismo hijo ausente. Descalzos sin adjuntos: LVL/15.07 tiene padre ausente y no contiene valor 5/0. Los conceptos ausentes tampoco aparecen en los BC3 respectivos; no se crean conceptos ficticios. El modo revisión recupera la estructura, no valida su integridad semántica. Los 71 valores adicionales de Descalzos se distribuyen en índices 2 (4), 3 (64) y 4 (3). No se identifican con fases sin evidencia independiente. Las tres incidencias de relaciones son distintas de la incidencia de mediciones registrada anteriormente.

Se ejecutaron localmente tres pruebas nuevas de revisión (referencia ausente, índices/campos adicionales, rechazo de duplicados e índices no contrastados). Se verificó también la lectura estricta de los dos binarios completos del catálogo de Madrid: 144183 relaciones cada uno, sin referencias incompletas. La validación automática de la revisión publicada queda pendiente. La importación editable continúa bloqueada en obras con referencias no conciliadas; no se modifica main.
