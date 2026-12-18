# Contraste de Montalbán: cabecera 12/11 (18-12-2026)

Auditoría de la obra de aparcamiento con el original y su BC3 correspondiente.
No equivale a habilitar el importador, certificar la obra ni validar toda la
aplicación. No se incluyen los archivos originales.

- SHA-256 nativo: `05918b45eef21778693dcd539ead2bd0e4377843dfdc40acfe9340d62182bb91`.
- SHA-256 BC3: `7075160af206c1c665b2b3032185a7ae4274c8a7a8968fcda42b273e7a685862`.

## Mediciones

Se introduce un lector de auditoría exclusivo de la cabecera 12/11.
Los 7172 registros indexados se recorren hasta el terminador. La etiqueta
27 ocupa un byte; 28 y 29 también un byte (dos registros cada una);
44 ocupa ocho bytes; 49 es una cadena con codificador 1. Se conservan
los valores sin asignar a 44 ni 49 un significado económico. Las etiquetas
44 y 49 aparecen en todos los registros; 27 en 7150, 69 en 2525,
48 en 14, 57 y 67 en seis. Las seis fórmulas son el factor literal 0,22.
La variante anterior queda intacta.

El indicador principal es 1 en 6972 registros, 3 en 166, 4 en 19 y
ausente en 15. De estos últimos, diez contienen parcial y cinco no.
Se admite su estructura exclusivamente en auditoría, conservando la
ausencia. No se sustituye por cero. Hay 6429 parciales explícitos; 6427
son compatibles con alguna combinación de precisión de dimensiones
(sin redondeo, dos o tres decimales) y parcial (dos o tres). Los dos
restantes presentan dimensiones 1 × 150 y parcial 230; el BC3 los
representa como dos unidades de 230, sin las dimensiones originales.
No se infiere una regla general de modificación.

| Contraste | Resultado |
|---|---:|
| Parejas con registros nativos | 598 |
| Parejas BC3 | 622 |
| Parejas comunes | 598 |
| Parejas solo BC3, sin líneas | 24 |
| Total BC3 frente a cantidad 5/0 de la relación, a 2 decimales | 622/622 |
| Suma de todos los parciales frente a total BC3 | 595/598 |
| Suma seleccionando indicador presente y etiqueta 27 = 1 | 597/598 |
| Igual número de líneas ordinarias con selección | 596/598 |
| Igual número de subtotales con selección | 597/598 |
| Dimensiones coincidentes por multiconjunto, a 2 decimales | 7139/7147 |
| Dimensiones y comentario coincidentes por multiconjunto | 7116/7147 |

La selección es una hipótesis de contraste de exportación, no una
regla de importación. Conserva 7149 registros de 7172; el BC3 tiene
7147 líneas ordinarias y 349 subtotales. Las comparaciones mantienen
la diferencia entre dimensión ausente y cero, no presuponen el orden
físico y no sobreescriben los metadatos. En dos grupos hay un registro
seleccionado de más, aunque sus cantidades coinciden. En la pareja
`m22E19IA031INCOM0015/m22P22IA110INCOM0017` las cinco líneas ordinarias
suman 11,00 también en el BC3, mientras que el propio BC3 declara
3,00 tanto en ~M como en ~D, concordante con la relación nativa.
No se corrige automáticamente ninguna de las dos cifras.

## Jerarquía y ACU

1668 conceptos nativos, 1649 BC3. Todos los códigos del BC3 tienen
correspondencia; 1647 precios coinciden a dos decimales y dos carecen
de precio nativo de índice 0. De 3711 relaciones nativas, 3702 tienen
correspondencia como multiconjunto en el BC3. La raíz tiene 16 capítulos.

Recálculo de los 79 grupos de raíz/capítulo activos con las reglas de
cantidad previamente contrastadas, rendimiento a tres decimales,
precio y parcial a dos: 79/79 coinciden al céntimo. La raíz recalculada,
la raíz declarada nativa y la del BC3 son **9.100.053,41 EUR**.
Esto reproduce los importes de capítulo usando precios declarados;
no implica que todos los precios descompuestos sean recalculables.

La auditoría de descompuestos activos devuelve 641 grupos conciliados
y uno discrepante (sin grupos excluidos): `m22C01H150ES04`,
75.000,00 EUR declarados frente a 74.513,07 EUR recalculados. El BC3
confirma 75.000,00 EUR pero omite el ~D de esa partida; en el original
hay seis relaciones. No se destruye el precio declarado ni se fuerza
el recálculo: falta verificar si es una modificación consciente,
un estado histórico o una regla de cálculo distinta.

## Reproducción y límites

```sh
PYTHONPATH=. python scripts/auditar_revision_12_11.py ORIGINAL BC3
```

La auditoría no escribe en disco ni modifica las fuentes. Devuelve
resultados JSON y las incidencias. Se probaron 35 casos unitarios
dirigidos (ocho nuevos y 27 existentes) y la ejecución sobre los
originales identificados por los hashes anteriores. No se ejecutó
la regresión general ni se autorizó la proyección importable.

Pendientes: conciliar las ocho diferencias de dimensiones, las 31
líneas sin coincidencia conjunta de dimensiones y comentario, los
subtotales y el ACU discrepante; contrastar otras muestras 12/11 antes
de convertir la selección en regla de importación. Continúa pendiente
una muestra positiva de certificaciones y el pie nativo: el BC3 declara
ceros, pero la lectura de los campos nativos no los demuestra.
