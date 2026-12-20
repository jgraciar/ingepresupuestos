# Fase 7 — contraste de muestras Presto y PZH, 20/12/2026

Continuidad de `estado-consolidado-fase-7.md`, `pie-nativo-moderno.md` y `auditoria-pzh-ampliada-20261218.md`. El estado de partida del candidato es 9998237d417f16e1894cf130ef1125ade875cc3d. La rama de certificaciones estaba en 765e9b479d56aa19d3a85ec1cad1a29682742c9f, con las ejecuciones integradas pendientes de resolución. Se actúa en el candidato, donde están los lectores españoles; no se fusiona ni altera main, ni se lanza la regresión general por instrucción de posponerla.

## Descarga y lectura local

Se descargaron seis artefactos completos de GitHub, se comprobó su integridad ZIP y se extrajeron los archivos nativos y sus referencias. Los originales no se añaden al repositorio.

| Artefacto | ID | Resultado |
|---|---:|---|
| Fuentes alternativas Presto | 17355459505 | Urroz, Fagor, Belgicast, TROX, BC3 y PDF Urroz |
| Hospital Sant Antoni Abat, CSAPG 2024/08 | 17356766674 | Presto, BC3, proyecto y modificación 2025 |
| Curtidores | 17356774178 | PZH; el otro contenedor es RAR presentado como ZIP (su inventario identifica el mismo SHA interno, no se reextrajo localmente) |
| Navarra | 17357321582 | Dos PZH cubierta, PZH vivienda y Presto modificado 2022 con BC3 |
| Les Preses | 17356543687 | PZH, BC3, XLSX y PDF |
| AOPJA/Menfis | 17357126047 | BC3 Menfis 8.2.119 y DLL PE32; no ejecutada ni identificada como base editable |

El archivo `evidencia-muestras-presto-20261220.json` registra SHA-256 completo, componentes reconocidos, incidencias, cantidades de registros y valores nativos de los 11 originales Presto/PZH. No se confunde una muestra repetida (los tres PZH navarros auditados el 18/12) con una incorporación inédita.

## Presto moderno (familia 12)

El hospital 12/9 contiene definiciones de variables con el campo 3 en UTF-16LE (subtipo 0): dos descripciones de IVA. Los nombres de variable y sus identificadores conservan la codificación de 8 bits existente. Se amplía la lectura del campo 3 con terminador UTF-16 de dos bytes alineado y decodificación estricta; no se relajan el tipo de variable, las uniones por identificador ni el formato numérico.

| Muestra | Revisión | Conceptos indexados | GG | BI | IVA ejecución | IVA general | Relaciones de fase clase 1 / clase 2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| CSAPG | 9 | 1474 | 13 | 6 | 21 | 21 | 214 / 0 |
| Fagor | 9 | 517 | 0 | 0 | 0 | 0 | 0 / 0 |
| Belgicast | 11 | 939 | 0 | 0 | 10 | 21 | 0 / 0 |
| TROX | 11 | 16682 | 0 | 0 | 0 | 0 | 0 / 0 |
| Caparroso, modificado 2022 | 0 | 282 | 6 | 9 | 0 | 0 | 192 / 0 |

El alcance de fases es estrictamente estructural; no se crean certificaciones. La ausencia de relaciones de clase 2 no demuestra que otro formato no pueda codificarlas de manera distinta. Belgicast conserva tipos de IVA diferentes; la función de cálculo ordinario existente los sigue rechazando.

### Contraste independiente del hospital

La raíz nativa `00`, el registro BC3 `00##` y el resumen del proyecto concuerdan en PEM 852.967,69 €. Registro BC3 K: 0/13/6/0/21. Los valores declarados en PDF y el cálculo de `calcular_pie_nativo` concuerdan exactamente:

| Rubro | Euros |
|---|---:|
| PEM | 852.967,69 |
| GG (13 %) | 110.885,80 |
| BI (6 %) | 51.178,06 |
| PBL sin IVA | 1.015.031,55 |
| IVA (21 %) | 213.156,63 |
| PBL con IVA | 1.228.188,18 |

SHA-256 BC3: b58261007f392a6465c7829ab04c1c3d41418949b48f143e5dfa02be8ba839a4.
SHA-256 proyecto PDF: 46f8cf41d36159952e3e1c0edf6d80b352fbe4214ca2cee76c4afd7f500de010.
La modificación de 2025 no se identifica como certificación emitida ni se usa para inferir ejecución histórica.

## PZH histórico 8.0

Se localiza el bloque de configuración con longitud u32 en offset 2498, cuyo final coincide con el inicio declarado de la tabla de conceptos. El código de raíz se contrasta con su identidad indexada única. Tras la etiqueta 0x51 (empresa constructora en castellano o catalán), se observan campos 95–98 con IEEE 754 de 64 bits little-endian. Se valida el rango, orden, unicidad y la etiqueta siguiente. No se extrapola a otras disposiciones ni se aplica una búsqueda de valores monetarios en el archivo completo.

En Urroz, la prueba externa permite asignar significado económico a 95 (GG, offset 2645), 96 (BI, 2654) y 97 (IVA ejecución, 2663). El 98 (2672, valor 16) queda expresamente sin semántica confirmada. Una etiqueta ausente no se rellena con cero. El lector nuevo `core/pie_pzh_auditoria.py` es de auditoría, no autoriza la importación.

| PZH | GG | BI | IVA ejecución | Campo 98 | Certificación: registros / numéricos |
|---|---:|---:|---:|---:|---:|
| Urroz | 9 | 6 | 21 | 16 | 0 / 0 |
| Curtidores | 10 | 6 | 21 | 21 | 2 / 1 (fase 1) |
| Les Preses | 13 | 6 | 16 | 16 | 0 / 0 |
| Cubierta | 10 | 5 | 21 | 21 | 1 / 1 (fase 1, sin precio) |
| Seguridad y salud cubierta | 10 | 5 | 21 | 21 | 0 / 0 |
| Vivienda | ausente | ausente | 21 | ausente | 10 / 2 (fase 3) |

Urroz: 175 conceptos con precio, 467 relaciones, 100 mediciones; 68/68 grupos de medición y 10/10 capítulos concilian. El PEM nativo y el BC3 son 327.447,00 €. El BC3 K no contiene porcentajes GG/BI/IVA, mientras que el PDF de 06/06/2025 declara 9 %, 6 % y 21 %. Con redondeo individual de GG y BI a céntimos: GG 29.470,23 + BI 19.646,82, subtotal 376.564,05, IVA 79.078,45 y total 455.642,50 €. Coincidencia exacta con el documento. No se usa el valor 16 del campo 98 para el IVA de ejecución. SHA-256 BC3: 3763b8373dbd75645e94c41c1fc06a8b986a068d120c96a3544377134ac6b278; PDF: 92046d11704f0132c3fe9e209ca835b6cc2f898477c5e56d5c2a004b9840743d.

Les Preses: 481 conceptos, 549 mediciones y ningún registro de certificación. La raíz nativa 380181,81999999995 redondea a los 380.181,82 € del BC3. El XLSX incluido en el mismo ZIP muestra 380.176,51 €: diferencia de 5,31 €; no afirmar equivalencia completa. La tabla de relaciones contiene 742 registros declarados, 74 con campo 13 de ocho bytes antes del campo 14; la semántica no está confirmada.

Curtidores: 214 conceptos, directorio con 366 relaciones y 70 mediciones. Hay relaciones con etiquetas 8 (dos bytes antes de campo conocido) y 21 (un byte terminal), y seis mediciones con campo 5 que parece contener referencia a pareja padre/hijo; su semántica no se interpreta ni se calculan mediciones con ella. El lector de certificación, independiente, recupera dos registros de fase 1 (uno sin dimensiones y otro MU90GR100 con 2 × 35,7 × 1 = 71,4). Con precio de concepto actual 0,17 el importe provisional es 12,14 €. Sin certificado emitido que confirme fase, importe, precio histórico o pago; no se importa como certificación activa.

## Pruebas y siguiente trabajo

Doce pruebas dirigidas superadas localmente: 4 anteriores del pie moderno y 8 nuevas (UTF-16, PZH, auditoría independiente). Ejecución real del script nuevo sobre los once originales:

```sh
PYTHONPATH=. python scripts/auditar_muestras_presto.py archivo1.pzh archivo2.Presto
```

La lectura independiente de componentes no oculta líneas certificadas cuando las relaciones o las mediciones de presupuesto son incompatibles. No genera periodos inexistentes ni autoriza importación. Queda pendiente contrastar el cuarto porcentaje PZH, incorporar al importador editable solo GG/BI/IVA contrastados (incluida ausencia/0 y tipos distintos), interpretar campos 13/8/21 de relaciones y referencia 5 de medición, conciliar XLSX Les Preses, obtener certificado original de Curtidores y ampliar lectura moderna de mediciones y fases. El candidato conserva el resto de trabajo anterior y main no se modifica.
