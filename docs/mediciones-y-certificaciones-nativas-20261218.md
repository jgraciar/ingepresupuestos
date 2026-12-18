# Fase 7: mediciones MEN, certificaciones mixtas e intercambio BC3

Continuación de la auditoría anterior. Solo lectura; no integración en la
importación de la aplicación ni validación global. Los lectores de registros
primarios reciben los datos de un lector de contenedor previamente auditado.

## Tablas de medición MEN, stream 41000

Se comprobaron los 336 bloques de los 17 archivos CFB del artefacto 17241456919.
38 bloques están comprimidos y no se interpretan. Los 298 restantes tienen
cabecera de 32 bytes, firma 01 02 03, máscara de columnas en 3, número de
líneas u32 en 4, cero en 8..23 y total double en 24. A continuación:

1. Un indicador por línea.
2. Una matriz de doubles por columna habilitada (máscara 1, 3, 7, 11 o 15
   en las muestras), en orden de columna, no de fila.
3. Un comentario CP1252 terminado en NUL por línea; se conserva en bytes.

1432 líneas recuperadas: 1357 ordinarias (0), 24 de grupo (71), 48 de
subtotal (80) y tres de fórmula (69). Una columna ausente se diferencia de
un cero almacenado. En la operación ordinaria, las dimensiones cero se
omiten como factores, y una fila sin magnitudes vale cero. En fórmulas
explícitas el cero conserva su valor. Marcador 69 aplica la expresión a la
línea y a las siguientes hasta un subtotal/grupo. El subtotal no se suma
dos veces. Las fórmulas usan a, b, c, d, p (pi), operaciones aritméticas y
potencias; se interpretan con un evaluador de AST restringido, sin ejecutar
código, llamadas o atributos. La suma de parciales redondeados a céntimos
produce los totales declarados de los 298 bloques, incluso el ejemplo con
fórmulas: 4215,88. El total declarado y la cantidad en 20000 coinciden a dos
decimales en los 298. No se convierte la unidad de medida ni la divisa.
La compresión y el pie económico MEN quedan pendientes.

## Certificación final de la muestra de 2020: IC v17 y BC3

Artefacto 17240203396 (mismo original ya auditado). Asociaciones de
capítulo IC v17 con MEDIC v6, sin búsqueda heurística por importe:

- Cabecera del concepto: versión, lista de identificadores, unidad,
  indicadores de 7 bytes, resumen y descripción de longitud u16.
- Capítulos de tipos 3 y 7: cabecera económica de 52 bytes tras los textos,
  dos precios en +5 y +13, número de relaciones en +48.
- Relación: prefijo de código, cuerpo de 53 bytes, factor en +6, cantidad
  certificada en +14 y otra cantidad en +22. Referencia MEDIC opcional
  identificada explícitamente. Se conserva la segunda cantidad sin
  atribuirle un puesto contractual no corroborado.
- Raíz, orden y códigos de capítulos y partidas contrastados con el
  lector BC3 de la rama; cantidades a precisión DS declarada (3 decimales).

Resultado del triplete corregido frente al BC3 corregido:

| Comprobación | Resultado |
|---|---:|
| Relaciones de partidas MEDIC asociadas inequívocamente | 15/15 |
| Cantidades en IC, MEDIC y ~D | 15/15 |
| Cantidades en ~M presentes | 10/10 |
| Partidas sin ~M (no se inventa el registro) | 5 |
| Precios certificados vs precio ~C + CI 3 % | 15/15 |
| Importes de partidas | 15/15 |
| Importes de capítulos, incluida la raíz | 7/7 |
| Acumulado reconstruido | 26145,08 |
| Diferencia | 0,00 |

GG 16 %, BI 6 %, impuesto 20 % del BC3 coinciden con cabecera económica.
CI 3 % coincide a seis decimales (valor binario 3,0000000000000004).
Los precios unitarios BC3 son directos; las mediciones nativas incluyen
CI. No se generaliza esta operación a exportadores distintos. Las
exportaciones inicial y corregida tienen hashes diferentes, pero ambas
declaran raíz 26145,08 y las mismas cantidades ~D de partidas. No deben
utilizarse como estados inicial/final independientes de certificación.

## Nueva muestra histórica: cinco certificaciones

Artefacto 17240902989, SHA-256
`f7fb742556802542c47f2b2912db9a8f55c98557328d12cd3faf07d2acc0586c`.
Ejercicio DR1_exemple, curso distribuido en 2025, con datos fechados en
2006. La documentación docente confirma que el archivo es un ejemplo;
no acredita pago efectivo ni aporta un PDF independiente de sus importes.

La base directa y la copia DBZ 00 contienen 355 registros indexados,
sin huecos internos, y una reserva libre de 97 bytes exactamente en el
final de DAT (1959766). El índice directo de otra base del mismo artefacto
contiene una reserva análoga de 766 bytes. El analizador separa
exclusivamente la reserva externa inequívoca en una vista de índice en
memoria. El archivo original no se modifica, no se permite apuntar datos
de registros fuera de DAT, ni huecos parciales o solapados.

Las 16 mediciones MEDCER combinan v3/v4/v6. Base directa: 12/2/2;
DBZ: 13/2/1. En v6 se conservan los puestos vacíos con marcador 02 00.
La cola lista índices de periodos de 5 bytes (u16 ordinal desde cero,
indicador 01, dos bytes cero), precio certificado y extensión opaca. Las
cantidades de certificación corresponden a los puestos posteriores a los
tres iniciales (v3/v4) o cinco (v6). Los índices se verificaron como
secuencias consecutivas desde la primera certificación de cada partida
hasta el último periodo de la obra. No se acepta un historial discontinuo
ni se infieren cantidades para periodos ausentes. Para periodos anteriores
a la primera certificación de una partida no existe importe de ejecución.
Las fechas se recuperan del resumen v5 con codificación año desde 1900,
mes y día, coherente con la variante de 2020. Los dos binarios, distintos,
reconstruyen los siguientes acumulados al céntimo:

| Fecha codificada | Acumulado declarado | Recalculado | Diferencia |
|---|---:|---:|---:|
| 01/08/2006 | 18924,44 | 18924,44 | 0,00 |
| 01/09/2006 | 30369,23 | 30369,23 | 0,00 |
| 01/10/2006 | 44990,94 | 44990,94 | 0,00 |
| 01/11/2006 | 72374,25 | 72374,25 | 0,00 |
| 29/12/2006 | 88959,42 | 88959,42 | 0,00 |

Condiciones: etiqueta IVA, GG 13 %, BI 6 %, impuesto histórico 16 %
(coincide además con cada periodo). Los tres porcentajes de costes son
3/3/3; ninguno se aplica por segunda vez. No se presupone que una tarifa
certificada final sea suficiente para reconstruir revisiones históricas
en otras obras. No se ha contrastado la moneda en una exportación de DR1.

## Ampliación de cabeceras económicas v24

Se leyeron los siete tripletes del artefacto 17240902989 (25322 registros,
dos reservas externas) y los siete completos del artefacto 17244025091
(6495 registros, cero huecos; otro triplete incompleto sin IDX se rechazó).
SHA-256 del segundo:
`facb0fc76f21909c67cdf83ca7d099c99afc454bf72d056f82a7c142b9920118`.
No hay periodos certificados adicionales en esos tripletes aparte de DR1.

DG_DATOSBDARQ v24: tamaños observados 232, 245, 248, 396, 537, 566 y 729.
El prefijo de seis doubles comienza en 43 en estructuras extendidas, y
en 34 en la compacta de 232 bytes. Los tres primeros son porcentajes de
costes conservados sin semántica uniforme; los tres siguientes GG, BI e
impuesto. La etiqueta de impuesto de longitud u16 sigue a los doubles.
Las variantes de etiqueta ausente son explícitas, no se fabrican textos.

La documentación docente del ejercicio de garaje (sección porcentajes
empresariales, vídeo 15) confirma GG 35 %, BI 7 % y costes de obra 10 %,
todos presentes en la base nativa corregida. Los estados de garaje inicial
y corregidos permiten contrastar esos cambios reales de campos. La
retención se interpreta únicamente para la estructura de 248 bytes y
etiqueta TVA ya corroborada en la muestra de certificación de 2020; en
otras estructuras se devuelve ausencia de lectura, no cero. Su presencia
en configuración no implica que se descuente en una certificación.

El artefacto histórico MEN 17241547770 (SHA-256
`9c49485a1b983c6b51281d893ae986a4c12880a68431e6b7125ce1b8ff57a07f`)
fue descargado e inventariado: las dos entradas MEN del lector son
macros Jet ya identificadas, no nuevas obras CFB. Contiene manuales,
ejecutables, bibliotecas y BC3; no se ejecutaron binarios ni se incorporó
código de terceros.

## Verificación y límites

28 pruebas nuevas sintéticas y 19 anteriores de lectores específicos
superadas (47 en total), además del contraste con los originales. Se
guardan los lectores de bloques y la auditoría; todavía no se incorporan
bases de terceros, ni se promete funcionamiento de importación persistente.
Pendiente: compresión MEN y cabecera económica, tablas MEDCER/TBLME,
variantes con modificaciones de tarifas, formatos nativos nuevos,
integración del lector de contenedor y pruebas de persistencia posteriores.
