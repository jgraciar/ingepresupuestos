# Fase 7: contraste de importes presupuestarios y porcentajes en IC v17

## Evidencia directa

Se analizaron los 56 estados binarios de los artefactos 17240902989,
17244025091 y 17241122454. Son instantáneas y revisiones, no 56 obras
independientes. El contraste recupera la jerarquía completa de capítulos,
incluyendo capítulos vacíos y partidas sin referencia de medición, por
identidad del código hijo. Se preservan las tres magnitudes económicas
originales de cada concepto; no se atribuye significado contractual a
la segunda ni a la tercera.

El PDF formativo `SUPPORT_COURS.pdf` del artefacto 17240902989,
páginas 25 y 26, muestra un cambio controlado en el ejercicio del garaje.
El SHA-256 del PDF es
`477751310b17d18e10e7643d3991fa490ac339f7905f88b96693ffc1e2f1ca6c`.
Identifica el coste directo, el coste de producción y las columnas
calculadas de coste y venta. Los dos registros DG_DATOSBDARQ v24 de
729 bytes son idénticos fuera de los seis dobles de los offsets 43–90.
No hace falta modificar ningún otro byte de esa cabecera para obtener
el cambio observado. No se afirma que otras cabeceras no contengan
indicadores de aplicación.

| Estado | Primer porcentaje de costes | GG | BI | Coste directo | Coste de producción |
|---|---:|---:|---:|---:|---:|
| Garaje inicial | 0 % | 0 % | 0 % | 8978,20 | 8978,20 |
| Garaje corregido | 10 % | 35 % | 7 % | 8978,20 | 9876,05 |

Los ocho precios directos y cantidades permanecen iguales. La fórmula
que reproduce ambos importes al céntimo es, para cada partida:

- Precio con coste de obra = redondear a 2 decimales (precio directo ×
  (1 + primer porcentaje / 100)).
- Importe = redondear a 2 decimales (factor × rendimiento × precio con
  coste de obra).
- Importe del capítulo = suma de importes de sus hijos.

El redondeo debe hacerse por partida: multiplicar 8978,20 por 1,10
directamente produce 9876,02, tres céntimos menos. El PDF muestra el
coste de producción de 9876,05 y las columnas calculadas de coste
(13332,67) y venta sin impuesto (14023,99). Resultan de aplicar,
respectivamente, el 35 % y la suma aditiva de 35 % y 7 % sobre
9876,05. Por tanto, en este ejercicio los gastos de obra están
incorporados en la base de producción; GG y BI no están incorporados
en el primer precio de la raíz. El 20 % de impuesto está configurado.
El escenario de cálculo (no una declaración de importe facturado) da
3456,62 de GG, 691,32 de BI, 2804,80 de impuesto y 16828,79 de total
con impuesto. En la misma página hay una captura posterior de ajuste
con base diferente que no se usa como prueba de la instantánea.

SHA-256 de los primarios para reproducir el contraste:

| Registro | Inicial | Corregido (DBD y DBZ revisión 0) |
|---|---|---|
| DG_DATOSBDARQ | 7db59f85f451bee5f540305ebb3b38ca79f54edc846c3c99884b2cb051589c43 | bdc3efe39409d859fe3d56d4be97cccd0ed3ec2971f5e6164ef5bca4c553fbaf |
| IC raíz | 9f05331d51dedd93de23cbc1f687b65d7303b8f6692590232c98da0078715d87 | dda5803db3501f2fb962141b0bc07f835d5f550e5a1c23383ee59a9658f7fb0f |

## Resultados de la lectura

Se recuperan y concilian todos los capítulos de 39 estados (198
ocurrencias de capítulo y 280 ocurrencias de partida, contando las
revisiones). En 14 estados la fórmula del primer porcentaje coincide
y la de coste directo sin porcentaje no coincide; en 25 los dos
escenarios coinciden, por porcentaje cero o importe cero. Ninguno de
los 39 queda con diferencia de importes. Entre otros ejemplos:

| Obra | Coste directo | Primer porcentaje | Total nativo reproducido |
|---|---:|---:|---:|
| Garaje corregido | 8978,20 | 10 % | 9876,05 |
| Taller | 13512,59 | 5 % | 14188,43 |
| Viviendas (inicial y corregida) | 25383,24 | 3 % | 26145,08 |
| Impermeabilización, DBD | 52668,90 | 5 % | 55299,12 |
| Impermeabilización, DBZ revisión 0 | 53319,82 | 5 % | 55984,50 |

Se contrastan, además, los cuatro archivos BC3 homónimos del
artefacto 17241122454. Los 23 capítulos y 38 partidas coinciden en
códigos, relaciones ordenadas, factor, rendimiento y primer precio.
Las 38 partidas incluyen una sin referencia de medición. En escuela
y aseos la raíz nativa y la del BC3 valen cero; las condiciones
nativas almacenan 3/13/6/20 mientras las declaraciones BC3 son
0/0/0/20. Esto no es una diferencia de precios ni de cantidades
presupuestarias. La hipótesis de que la exportación omite porcentajes
sin efecto económico es compatible con los datos, pero no se ha
demostrado el procedimiento exacto de exportación. No se convierte
el valor configurado en un porcentaje aplicado ni se toma un cero
BC3 como prueba de un indicador de desactivación.

En las 14 instantáneas de la escuela se conserva la cronología de
importes y no se reutiliza el BC3 final en revisiones anteriores.
Dos obras de cuantificación tienen precios directos con tres
decimales y cantidad cero; se preserva el precio original, no se
calcula el precio con costes y se constata que el total es cero.
Un precio de 50,410000000000004 se reconoce como residuo binario de
50,41 y se conserva junto al valor monetario normalizado. Los
verdaderos subcéntimos con cantidad no nula siguen fuera de alcance.

## Implementación y pendientes

El contraste se integra en la auditoría de solo lectura y no altera
el lector estricto de certificaciones. La opción de presupuesto añade
los tipos de relación 0x21, 0x22 y 0x2b y la extensión de cuatro bytes
nulos en relaciones 0x21, 0x22 y 0x23 sin referencia. Las variantes
históricas con extensiones no contrastadas siguen rechazándose.

De los 17 estados pendientes, 15 corresponden a catálogos y dos a
la obra histórica con registros IC y MEDCER de disposiciones mixtas.
Se mantienen separados de los 39 estados conciliados. Sigue pendiente
la interpretación universal de los otros dos porcentajes de costes,
las condiciones de aplicación de GG/BI/retención y la persistencia
de la importación. No se ejecutó una validación general ni se
fusionó con main.

107 pruebas dirigidas superadas, diez nuevas.
