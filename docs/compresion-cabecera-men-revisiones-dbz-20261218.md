# Fase 7: compresión MEN y revisiones DBZ

## Lectura MEN

Se desarrolló un lector propio de la modalidad binaria DCL; no ejecuta
el software productor ni depende de él. Referencia pública del formato:
[zlib/contrib/blast](https://github.com/madler/zlib/tree/develop/contrib/blast).
Se reconoce la firma 15cd5b07, literales binarios y diccionario 4..6,
con tablas fijas de longitud y distancia, referencias hacia atrás y
terminación 519. Se exige exactitud del tamaño anunciado, final del flujo,
ausencia de referencias fuera de rango y límite de 32 MiB. No se admite
la modalidad de literales Huffman sin contraste. Los binarios externos
no se han ejecutado ni se incluye su código.

En las 17 obras CFB previamente contrastadas:

| Elemento | Resultado |
|---|---:|
| Bloques de medición descomprimidos | 38 |
| Textos descomprimidos | 2 |
| Cabeceras GENCAB descomprimidas | 17 |
| Bloques de medición legibles, total | 336 |
| Líneas de medición recuperadas, total | 3730 |
| Mediciones cuyo total de líneas coincide con su cabecera a dos decimales | 336 |
| Mediciones que coinciden también con la relación | 334 |
| Textos CP1252 legibles, total | 1516 |

Las dos discrepancias están en inge e inge1, relación 154; el total
de líneas y la cabecera de medición dan 91,30, y la relación conserva
91,26900000000005 (91,27 a dos decimales). La diferencia es 0,03 en
ambas copias. No se corrige ni se altera ningún original.

GENCAB: cabecera exterior con dos u32; segundo == 1104, seguido del
flujo DCL. Interior con firma MEN250897, ocho u32 a partir de 960 y
seis doubles a partir de 1008. Las seis posiciones coinciden en
estructura en los 17 archivos. Posibles porcentajes CI, GG, BI e
impuesto en posiciones 1008, 1016, 1024 y 1048 respectivamente
(valores en tanto por uno; CI 0/0,01/0,03, GG 0,13, BI 0,06,
impuesto 0,16). El manual de parámetros generales concuerda con
estos conceptos, pero faltan exportaciones de las mismas obras con
porcentajes variados para establecer una correspondencia inequívoca.
No se asignan todavía dichos campos al modelo económico. Los dos
coeficientes restantes y cada posición de precisión se conservan
sin semántica supuesta. La precisión de inge/inge1 (2,2,3,3,2,2,2,3)
difiere de la habitual (2,2,2,3,2,2,2,2). No basta para confirmar la
causa de la diferencia de medición.

## Artefacto 17241122454

Descarga original de 245 MiB; SHA-256
`38a1c16396b228039ad0eb633d69d541b9a1f2357445e3830ab783967fc6c58f`.

Diez tripletes directos leídos: 6081 registros; dos reservas externas
conservadas como metadato. Una de esas bases es el estado final
de la obra de certificaciones 2020 ya contrastada con BC3.
Se encontraron tamaños adicionales de DG_DATOSBDARQ (242, 576,
690, 738), aún pendientes de interpretación y contraste económico.

Los diez DBZ, en cambio, son ZIP con pares iNN/dNN y un RVQ v5.
No son contenedores gzip ni ficheros incrementales. Cada pareja
contiene una instantánea del índice v4 y sus datos originales, con
la numérica NN consecutiva a partir de cero. RVQ: u16 versión 5,
u32 número, seguida de registros con u32 marca temporal, double,
u16 indicador, dos longitudes u32 de caracteres y respectivas
cadenas UTF-16LE. Se conserva la marca, el valor y el indicador
sin inferir su significado económico. Se comprueba tamaño, unicidad
de componentes, nombres sin rutas, ausencia de cifrado, límites
de bloques, CRC de ZIP, referencias indexadas y reservas exteriores.
No se exige una cobertura física completa de cada DAT para la
auditoría estructural; no se autoriza persistencia de terceros.

Lectura de los diez DBZ: 26 revisiones, 21717 registros indexados,
una reserva externa. Los recuentos incluyen revisiones repetidas,
no son 26 obras diferentes. En el DBZ corregido de viviendas 11 y
12 se corroboró la secuencia completa: revisión inicial explícita
sin certificar y una revisión por certificación. Cada estado conserva
sus propios precios y MEDIC, y se verifica el prefijo histórico de
fecha, impuesto y acumulado. Se calcula por diferencia de importes
acumulados, no por redondeo separado del incremento de cantidad.

| Fecha | Partidas con certificación | Acumulado declarado/calculado | Incremento declarado/calculado |
|---|---:|---:|---:|
| 30/10/2020 | 4 | 2654,39 | 2654,39 |
| 30/11/2020 | 13 | 18509,97 | 15855,58 |
| 31/12/2020 | 15 | 26145,08 | 7635,11 |

Diferencia en todos los acumulados e incrementos: 0,00. Se confirma
el historial previamente contrastado con el BC3 final, ahora con
tres estados binarios independientes. Condiciones nativas 16 % GG,
6 % BI, impuesto 20 % y configuración de retención 5 %. No se
presupone aplicación de retención ni se convierte el impuesto en
IVA español. El presupuesto inicial y los otros DBZ no añaden
certificaciones a esta obra.

## Pruebas y alcance

59 pruebas específicas de los lectores nativos, incluidas 12 nuevas
(5 de compresión, cabecera y texto/medición, y 7 de DBZ y su historial)
superadas. No se ejecutó la validación general de la aplicación.
Estos lectores son auditables y de solo lectura; quedan pendientes
la conciliación de variantes económicas, MEDCER/TBLME, la asociación
de las revisiones en otros escenarios y la integración/persistencia
de la importación.
