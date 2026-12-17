# Contraste de relaciones de formatos modernos — 2026-12-17

Lector `core/relaciones_modernas.py` ejecutado localmente con ambos binarios completos del catálogo Madrid 2026. No se publica ninguna muestra. El BC3 se usa solo para comprobar el resultado, no para leer las relaciones.

| Comprobación | Familia 10 | Familia 12 |
|---|---:|---:|
| Registros y parejas distintas | 144183 | 144183 |
| Punteros únicos en cada uno de los tres índices | 144183 | 144183 |
| Referencias a conceptos ausentes | 0 | 0 |
| Parejas comunes con BC3 | 144180 | 144180 |
| Parejas adicionales | 3 | 3 |
| Registros con valores de etiqueta 5 interpretados numéricamente | 106022 | 106022 |

Los conjuntos de parejas y valores de etiqueta 5 son idénticos entre los dos binarios. Los tres índices de familia 10 también coinciden con las claves almacenadas. La tabla de relaciones es la tercera entrada de directorio, tipo 5 en familia 10 y tipo 4 en familia 12. Las cabeceras de registro son de 16 y 20 bytes respectivamente. No hay huecos entre registros en la muestra.

Un contraste exploratorio del valor 5/0 con factor por rendimiento del BC3, tomando ausencia como cero únicamente a efectos comparativos y tolerancia de 0,000500000001, encuentra 19471 discrepancias: 19341 en códigos de hijo que empiezan por `%` y 130 restantes. Por ello no se interpreta 5/0 como rendimiento universal, ni se confunde ausencia con cero en el lector. Siguiente paso: conciliar porcentajes, relaciones de capítulos y campos no interpretados, preservando los originales. No se autoriza importación editable ni se declara compatibilidad universal.
