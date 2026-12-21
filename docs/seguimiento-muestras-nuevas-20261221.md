# Contraste de las nuevas muestras (2026-12-21)

Código probado: candidato-integracion-nativa, base c57ba6535d61141249689e0c8dff32bcef73b6ca. Ampliación de los lectores PZH: 8a4b5681b34d23b45adfc832b8076dbb887a03d3.
Inventario reproducible por SHA-256: evidencia-muestras-nuevas-20261221.json. Se descargaron nueve artefactos recientes del repositorio; tres contenían originales (17394525552, 17393638722 y 17393268166). Los demás contenían inventarios o diagnóstico. Se añadieron cinco archivos comprimidos recientes y un archivo PDF comprimido de la colección de cuadros de precios del usuario.

## Cobertura

33 archivos de presupuesto/catálogo: 15 BC3, 9 contenedores familia 12/revisión 9, 4 contenedores familia 10, 4 PZH y 1 copia de seguridad PZH. La copia de seguridad no constituye una obra independiente. Los originales no se modificaron; los BC3 se persistieron en SQLite aislada. El entorno no tenía el paquete de autenticación; se sustituyeron únicamente las funciones de autenticación por funciones que fallan si se invocan. No se llamó a dichas funciones. No se ejecutó regresión general ni se validó la GUI.

- Tres bases BC3 de precios: 27.336, 28.901 y 30.822 conceptos; 11.931, 12.664 y 13.444 análisis de precios unitarios persistidos, respectivamente. La carga no supone contraste monetario de cada análisis.
- Nueve catálogos BC3: importación persistida con diferencia de PEM 0,00 en los nueve. Sus nueve originales familia 12 contienen 437 conceptos; 329 códigos, textos y fechas coinciden con la exportación, 108 conceptos adicionales no tienen código equivalente en BC3. Tres ficheros permiten leer pie y fases; seis presentan otra variante de directorio. No se ha habilitado importación nativa completa.
- Cuatro ficheros familia 10: 60.457 conceptos indexados y 60.456 prefijos de conceptos leídos; un registro con índice de precio no contrastado. En la base de 2016, los 30.822 códigos BC3 tienen correspondencia; 26.995 precios 0 coinciden y 3.827 están ausentes. No convertir ausencia en cero. En los dos lotes de obra se corroboran GG 13%, BI 6% e IVA 16% mediante la lectura de la variante histórica ampliada y los PDF. Sin importación editable.
- Archivo comprimido 2026: contiene solo un PDF, comprobada integridad CRC del ZIP; no es un original de presupuesto. Los dos PDF de obra confirman los PEM declarados. La hoja XLS auxiliar de la base 2016 no se trató como formato nativo.

## Discrepancias BC3 de presupuestos reales

| Muestra | PEM declarado | PEM en SQLite | Diferencia |
|---|---:|---:|---:|
| OB-1 | 2.139.239,46 | 2.138.231,86 | -1.007,60 |
| OB-2 | 4.744.415,45 | 4.738.080,81 | -6.334,64 |
| OB-3 | 842.818,85 | 842.390,84 | -428,01 |

En OB-1 el error queda aislado en una partida con 40 unidades y precio declarado 25,19; las dos líneas ordinarias tienen rendimiento cero y el porcentaje restante tiene base cero. OB-2 contiene la misma estructura, además de partidas con precios declarados distintos de sus descompuestos; el PEM original se reproduce al redondear a dos decimales el PU declarado antes de multiplicar cada cantidad (sumando 4.744.415,45 frente a 4.742.716,61 cuando se usa el PU bruto). En OB-3 una partida de tres unidades declara 277,00 y su descompuesto calcula 133,01; constituye la principal diferencia de importe. No se ha cambiado automáticamente el criterio general de importación BC3 ni se ha escondido ninguna discrepancia.

## Ampliación PZH

Se identifica un índice disperso de conceptos detrás del principal. El principal mantiene la comprobación de cada código, puntero y registro sin duplicados. El auxiliar consta de entradas de 17 bytes, 13 de código y 4 de identificador. Se comprueba exactamente el paso floor(n/256), la longitud, el código y su identificador. Cuatro archivos antes rechazados pasan a recuperar 86.240 conceptos (incluida una copia de seguridad); el quinto ya era legible.

El directorio de relaciones incluye dos índices dispersos más, con número de entradas en el descriptor, y claves que apuntan a posiciones de los índices completos. Se comprueba que cada posición exista, sea creciente, coincida con la clave y marque su primera aparición. Solo se habilita esta variante en auditoría; la proyección estricta se bloquea. Tres archivos antes rechazados recuperan en conjunto 281.894 relaciones (incluida copia de seguridad); otro archivo aún contiene un campo de relación no interpretado. La prueba de corrupción alteró una clave auxiliar de cada uno de los cuatro originales y verificó que ambas lecturas la rechazan.

| Muestra | Conceptos recuperados | Relaciones leídas en auditoría | Contraste estricto de precios |
|---|---:|---:|---|
| M-A | 27.336 | 81.576 | 23.751 iguales; 3.585 ausentes frente a cero |
| M-2011 | 28.901 | 100.159 | 25.246 iguales; 3.655 ausentes frente a cero |
| M-2011 (copia) | 28.901 | 100.159 | 25.244 iguales; 3.655 ausentes frente a cero; 2 identidades no conciliadas |
| OB-3 | 1.102 | Bloqueada por campo no interpretado | 1.077 iguales; 4 ausentes frente a cero; 21 discrepancias |
| OB-2 | 424 | 562 | 327 iguales; 97 ausentes frente a cero |

La lectura de OB-3 recupera el pie (13% GG, 6% BI, 21% IVA). OB-2 conserva una configuración histórica de pie todavía no contrastada. Los archivos no proporcionaron fases de certificación corroboradas; la ausencia de registros leídos no demuestra ausencia en una variante aún no interpretada.

39 pruebas focalizadas superadas (10 nuevas, 29 anteriores). No se mezcló con la rama principal. Próximo paso: contrastar índices y registros de relaciones/mediciones pendientes, resolver el campo no interpretado y separar las políticas BC3 de precio declarado y precio recalculado antes de autorizar importación editable.
