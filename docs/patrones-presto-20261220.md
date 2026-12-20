# Patrones de Presto y PZH — 20/12/2026

Auditoría de seis PZH (Presto 8) y cinco Presto modernos, con sus siete BC3
asociados donde existen. Se conservan los originales; la evidencia JSON
incluye SHA-256 de los ficheros, recuentos y contraste por identidad textual.
No se habilita importación, certificación ni exportación a partir de estos
campos. La tabla por fases no debe sumarse.

## Fechas y naturaleza de conceptos

En PZH el campo 8 (entero sin signo de dos bytes LE) es compatible con días
desde 1979-12-31: 175 conceptos de Urroz y 481 de Les Preses coinciden con la
fecha BC3, código, unidad y resumen. De 1.237 conceptos de seis PZH, 26 de
Vivienda contienen 65535; se conserva como marca sin fecha. También existen
fechas futuras (2079 en Vivienda), no se atribuyen a fecha de ejecución.

En familia 12 moderna, campo 9, ocho bytes ASCII AAAAMMDD. Fecha BC3
DDMMAA, sin inferir el siglo a partir del BC3.

| Obra | Coinciden fecha y código | Ambas ausentes | Difieren | Sin BC3 |
|---|---:|---:|---:|---:|
| Hospital CSAPG | 1383 | 84 | 0 | 7 |
| Belgicast | 937 | 0 | 0 | 2 |
| Fagor | 515 | 0 | 0 | 2 |
| Caparroso modificado | 277 | 0 | 0 | 5 |
| TROX | 0 | 0 | 16678 | 4 |

TROX: 16.673 también coinciden en unidad y resumen. No se debe presuponer
que BC3 y nativo sean la misma revisión ni corregir sus fechas de oficio.
Los textos de nueve conceptos de Hospital difieren; 1.374 coincidencias de
fecha tienen identidad textual estricta. No se ha contrastado la semántica
de la fecha como modificación, precio o alta.

En 20.530 pares de código primario único, la naturaleza BC3 corresponde a
la clase nativa en todos ellos (0 desviaciones): 6→1 mano de obra, 7→2
maquinaria, 8→3 materiales; 4,5,9 y clase ausente→0. No se asigna
automáticamente naturaleza 3 a las hojas clase 5. Les Preses presenta
137 hojas bajo clase 5, 116 hojas bajo capítulo, 99 descompuestos bajo
capítulo, 22 bajo clase 5 y uno bajo ambos. La posición jerárquica separa
auxiliares de descompuestos y unidades sin descomposición; no demuestra
su naturaleza contable.

## Tabla PZH de relaciones por fase, directorio 1618

Cada registro posee longitud, dos identificadores, padre (13 bytes), hijo
(15 bytes), fase (un byte), y campos ordenados: 1 (entero LE de dos bytes),
2,3,7,8 (double LE). Se verifican ambos índices recíprocos de 33 y 32 bytes,
las selecciones referenciadas por ID secundario y el comienzo de la tabla
siguiente. No se atribuye semántica al campo 1 ni a los indicadores de selección.

| Obra | Registros | Parejas capítulo/partida | Fases | Campo 7 igual a relación 14 |
|---|---:|---:|---:|---:|
| Urroz | 68 | 68 | 1 | 68 |
| Les Preses | 807 | 182 | 6 | 807 |
| Curtidores | 5713 | 59 | 97 | 5713 |
| Vivienda | 7360 | 80 | 92 | 7360 |
| Cubierta | 44 | 44 | 1 | 44 |
| Seguridad y salud | 20 | 20 | 1 | 20 |
| Total | 14012 | 453 | — | 14012 |

Todos los registros enlazan a una relación única. Campo 7 repite la
cantidad de presupuesto de la relación 14 en todas las fases (sin una
sola pareja con variación). Campo 8 coincide con relación 15 en los 278
casos presentes. Campo 2 coincide con relación 14 en 421 de 453 casos:
32 diferencias, concentradas en Urroz (4), Les Preses (26), Vivienda (2).
No equiparar campo 2 a cantidad inicial hasta contrastarlo con revisiones.
Campo 3 coincide con relación 15 en los cuatro casos presentes.

En Curtidores persiste la clave extendida de hijo `MKR-M2-01     0` en la
medición y los índices de relación; el concepto disponible es
`MKR-M2-01`. El valor 3 × 37,25 = 111,75 cerraría la diferencia, pero
la coincidencia económica no autoriza resolver la identidad por truncado.

## Reproducción

`PYTHONPATH=. python scripts/auditar_patrones_presto.py --muestra ORIGINAL BC3`
(usar `-` si no existe BC3). El JSON se genera con los once originales.
Pruebas dirigidas: cuatro de la auditoría nueva superadas, 54 casos PZH
existentes (46 superados, ocho saltados por fixtures externos). No se
ejecuta regresión global ni se cambia la rama principal.

Próximos contrastes: campo 2 frente a cantidades originales/modificadas;
directorio de fases frente a certificaciones reales no nulas; significado
del campo 1 y las marcas de selección; sufijos de los conceptos y relación
con identidad extendida. No inferir certificaciones de la mera presencia
de una fase o del campo 7.

Código y pruebas dirigidas en candidato-integracion-nativa, commit 20c9e5be5e01143551ffec238de8a2994801d4d8:
https://github.com/jgraciar/ingepresupuestos/commit/20c9e5be5e01143551ffec238de8a2994801d4d8
