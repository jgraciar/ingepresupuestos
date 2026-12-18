# Fase 7: procedencia del pie económico en BC3 (18-12-2026)

Base de trabajo: 2d5ac55ef7a0ff1a0d704616470474ef397a78cc,
rama comparativos-certificaciones. Se preserva el trabajo nativo de la
rama candidato-integracion-nativa (9998237d417f16e1894cf130ef1125ade875cc3d),
que no se fusiona ni se duplica aquí.

## Contraste de originales

Se reutilizaron los ZIP locales de los artefactos 17186843601 y
17193525454 y los binarios y documentos ya extraídos. Se volvieron a
leer los originales, no solo el resumen previo. Huellas SHA-256:

| Archivo de contraste | SHA-256 |
|---|---|
| Lote 2, nativo 10/0 | fe449fd0154e59e0654a086269558f32ec12852a915d01116e503d176a2c2c3e |
| Lote 2, PZH | dd5f413fe0952db717f2d8f0e233e1704f1a62164216e3aae8a15a938762d8af |
| Lote 2, BC3 | 7d9e698baa7c601db4e0c3a121df435e8f71bbf2a0b59e941dee84e9e28095fc |
| Lote 2, PDF | 82d5c96f87b95b9c07294481d21ba91eb4077713f38780dc013f88a2755d202c |
| Lote 4, nativo 10/2 | 503d49c40a460cb217cf175883f67e1b7b63b4f31bf6ec0b9ba31cdbdc431681 |
| Lote 4, PDF | 1786a1a876617ad69e5471dd1631ff7b8f12ea0d9bec96bfbce7ae86ec9a66d0 |
| Aparcamiento, nativo 12/11 | 05918b45eef21778693dcd539ead2bd0e4377843dfdc40acfe9340d62182bb91 |
| Aparcamiento, BC3 | 7075160af206c1c665b2b3032185a7ae4274c8a7a8968fcda42b273e7a685862 |

Se usó el lector nominal nativo existente en una copia local de la rama
candidata y se extrajeron los resúmenes de los PDF. Los importes de los
lotes 2 y 4 reproducen los documentos al céntimo. IVA leído como IVA de
ejecución; IVA general independiente ausente en ambos originales.

| Importe EUR | Lote 2 | Lote 4 |
|---|---:|---:|
| PEM | 4744415,45 | 598197,48 |
| GG 13 % | 616774,01 | 77765,67 |
| BI 6 % | 284664,93 | 35891,85 |
| Subtotal | 5645854,39 | 711855,00 |
| IVA 16 % / 18 % | 903336,70 | 128133,90 |
| Total | 6549191,09 | 839988,90 |

### Distinción de ausencia y cero declarado

El BC3 del lote 2 (2002, cp1252, 424 conceptos, 282 grupos de medición)
contiene un campo 2 de ~K igual a `0`, exclusivamente CI. No contiene
los subcampos GG, BI, baja e IVA. La indicación anterior de que el BC3
«declara ceros» para todos ellos es imprecisa: eran valores supletorios
del lector. No se debe preferir ese cero operativo sobre la información
confirmada por original nativo y PDF.

El BC3 del aparcamiento (2020, cp1252, 1649 conceptos, 622 grupos de
medición, precio raíz 9100053,41) sí declara cinco ceros explícitos en
el campo 2 del ~K. El lector nominal del binario devuelve ausencia en
GG, BI e IVA. Se comprobó que, entre los 327 registros de la tabla 24,
existen las cuatro definiciones nominales reconocidas (identificadores
terminados en 0020140, 0020141, 0020142 y 0020143). Ninguno de los
1014 registros de la tabla 30 contiene esos identificadores como
clave de valor. Es ausencia de valores, no ausencia de definiciones ni
prueba de que la obra tenga necesariamente impuestos cero.
El BC3 de catálogo 2007 (2361 conceptos, sin mediciones) también declara
cinco ceros explícitos.

El PZH del lote 2 tiene un directorio de certificaciones en 474 vacío.
En los tres PZH recientes hay parámetros de cabecera etiquetados cerca
del final de la sección que antecede a conceptos: en cubierta y seguridad
se observan las etiquetas 0x5f, 0x60, 0x61 y 0x62, seguidas de valores
IEEE 754 de 8 bytes little-endian 10, 5, 21, 21; en vivienda solo se
observa 0x61 seguida de 21. En el lote 2 esas secuencias no aparecen en
el mismo bloque. Es una hipótesis de campos económicos, no semántica
confirmada mediante documento independiente; no se habilita su importación.
No se deducen certificaciones ni tipos fiscales a partir de estos valores.

## Cambio en lector BC3

`leer_bc3()` devuelve `k_origen` con los cinco campos, cada uno con texto
y valor (nulo si ausente o inválido). El cero explícito tiene valor 0.0.
`k` mantiene los valores operativos numéricos para compatibilidad con los
consumidores existentes; el pie permanece inactivo. Los textos no
numéricos o infinitos no se interpretan ni se aplican. La proyección
propaga `bc3_k_origen` y advierte si no se declaran GG/BI/IVA o si hay
porcentajes inválidos. No se altera el esquema de base de datos ni se
persisten automáticamente estos nuevos metadatos de procedencia.

Siete pruebas sintéticas nuevas y cuatro anteriores dirigidas superadas
localmente. En la prueba de proyección se aislaron la asignación de códigos
SQLite y la configuración de decimales; el entorno carece de la dependencia
de autenticación, sustituida únicamente durante el ensayo por un módulo
que falla si se invoca autenticación. Lectura real de los tres BC3 y
proyección en memoria de los dos presupuestos (sin asignar códigos ni
persistir): el lote 2 genera el aviso, el aparcamiento no. No se ejecutó
regresión general ni pruebas de persistencia o de otros sistemas operativos.
No se incluyen archivos originales ni código externo.

Pendiente: preservar la procedencia en la persistencia cuando se diseñe
la integración de los importadores conciliados; corroborar el calendario
de certificaciones y los importes por fase con un documento independiente;
seguir con el pie PZH sin asignar semántica a etiquetas por coincidencia.

## Contraste adicional del calendario de ejecución (familia 10/0 y 10/2)

Los dos lotes comparten, byte a byte, la tabla 3 de fechas completa,
incluidos sus tres índices. Longitud 7649 bytes, 114 registros, SHA-256
`1fa5cc3b7889d01ba23e47e3b821e577d32403f0dc2897cc1bc3103a8e1b0642`.
La igualdad se comprobó también sobre los 114 objetos decodificados en
orden. Sin embargo, las relaciones clase 2 y los acumulados de obra son
diferentes. Lote 2: 15 relaciones clase 2 y 32 partidas con cantidad de
ejecución; saldo acumulado 206614,92, conciliado con la raíz. Lote 4:
ninguna relación clase 2 y ningún acumulado declarado ni partida con
cantidad de ejecución. El calendario compartido, por tanto, no acredita
certificaciones específicas de un lote. No se asigna una causa a la copia.

| Fase | Campo 8/1 de fecha (ambos lotes) | Campo 7/1 relación raíz lote 2 | Campo 12/1 de fecha como float64 LE |
|---|---:|---:|---:|
| 1 | 812924,61 | 812924,61 | 802143,88 |
| 12 | 906,90 | 906,90 | 906,91 |
| 13 | 302,30 | 302,30 | 302,30 |
| Total | 814133,81 | 814133,81 | 803353,09 |

El campo 12/1 (8 bytes después de separar el índice) admite lectura
IEEE 754 little-endian y proporciona números finitos en siete registros
de fecha. En clase 1 (total), clase 2 (año) y clase 3 (mes), sus importes
coinciden con los agregados correspondientes al céntimo. Ello respalda su
naturaleza de importe agregado, pero no determina si es coste, venta,
importe certificado u otra magnitud.

La raíz de fase 1 declara 812924,61; la suma de cuatro capítulos
presentes es 333658,57 (diferencia 479266,04). En el capítulo 05, los tres
subcapítulos suman 360606,34 y su relación entrante contiene 222198,32
(diferencia 138408,02). Las fases 12 y 13 concilian entre raíz y capítulo
04, pero no contienen partidas individualizadas. El total de raíces de
fase 814133,81 no coincide con el acumulado de 206614,92 (diferencia
607518,89). No se obtiene una serie fiable de certificaciones: conservar
los dos conjuntos separados y prohibir la activación del calendario sin
un documento que identifique partidas, fechas, importes y alcance.

Se reprodujeron las lecturas con `leer_fechas_f10`,
`leer_relaciones_fase_f10` y `leer_acumulado_f10` del candidato local,
activando la auditoría histórica ampliada para las dos revisiones.
No se cambia ese lector ni se duplica su código en esta rama.
