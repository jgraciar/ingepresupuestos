# Fase 7: presupuesto histórico con registros IC v16/v17 y MEDCER

## Muestras y evidencia

El artefacto 17240902989 contiene el triplete `DR1_exemple.dbd`
y su copia DBZ, revisión 0. Cada estado contiene 109 conceptos IC:
15 capítulos v17 y 94 conceptos v16 (16 partidas de presupuesto y
78 conceptos de otros tipos). También contiene 16 mediciones MEDCER.
No son dos obras independientes.

El documento formativo `SUPPORT_COURS.pdf`, página 5, muestra
la raíz y los capítulos principales de esta obra, con el precio
directo y el coste de producción en columnas separadas. SHA-256
del PDF:
`477751310b17d18e10e7643d3991fa490ac339f7905f88b96693ffc1e2f1ca6c`.

| Concepto | Precio/importe directo | Coste de producción mostrado |
|---|---:|---:|
| Raíz | 221245,99 | 227870,65 |
| Capítulo 001 | 143252,75 | 147538,00 |
| Capítulo 002 | 77993,24 | 80332,65 |
| Capítulo 021 | 8007,75 | 8247,92 |
| Partida GFI010 (unitario) | 119,71 | 123,30 |

En ambos estados se recupera la jerarquía completa de 15 capítulos
y 16 partidas mediante los códigos hijo y las referencias explícitas
MEDCER. La fórmula por partida contrastada en los estados modernos
se reproduce también aquí: redondear el precio directo con el
primer coste porcentual (3 %) a céntimos antes de multiplicar por
la cantidad y volver a redondear a céntimos. La raíz y los 14
capítulos intermedios coinciden con todos los importes nativos.

| Estructura | Directo calculado | Con coste del 3 % | Declarado nativo |
|---|---:|---:|---:|
| Primera | 221245,99 | 227870,65 | 227870,65 |
| Segunda | 195210,47 | 201058,06 | 201058,06 |

Las tres magnitudes originales se conservan. La segunda estructura
también concilia todos los capítulos, aunque no hay evidencia
suficiente para asignarle finalidad contractual. Los tres primeros
porcentajes de coste de DG_DATOSBDARQ tienen valor 3: no se puede
discriminar cuál corresponde a esa segunda estructura a partir de
esta muestra. La tercera estructura vale cero en todos los capítulos
y partidas. GG 13 %, BI 6 % e impuesto 16 % están configurados,
sin afirmar que se hayan aplicado al resultado.

Los registros de relación MEDCER preservan su cantidad auxiliar
independiente. Por ejemplo, la partida GEB010 tiene una cantidad
presupuestada de 18,40 y una cantidad auxiliar de 18,52; el segundo
puesto de su registro MEDCER contiene 18,84. No se asigna la
cantidad auxiliar, ni ninguna cantidad certificada, al presupuesto.
Los 16 vínculos de cada estado coinciden con el lector independiente
de ventanas MEDCER.

SHA-256 de los primarios fuente:

- Raíz DBD: `f895e136f9139b4325d81cc30c04cde6090b9a79762699057bde9a404972b089`.
- Raíz DBZ revisión 0: `7897a0732576e62129baa6f94a0c7db144b482447eee06575597b783e27eb535`.
- DG_DATOSBDARQ de ambos: `623d11a4374af8160613a2591a1a8b24e307c3f7f60fcdd840f83c59e2ddb90f`.

## Implementación

Se incorpora un lector independiente del de certificaciones y del de
capítulos de presupuesto modernos. Las partidas v16 de tipo 2
presentan los siete indicadores `00 02 00 00 06 01 00`; tras
los dos textos se leen tres dobles a partir de un prefijo de cinco
bytes. Las relaciones IC v17 históricas tienen 53 bytes fijos,
una extensión MEDCER de longitud delimitada, y un indicador
adicional que puede ir seguido de 24 bytes de valores. Dos capítulos
tienen cabecera con etiqueta de tres caracteres y contador
desplazado en siete bytes. Se conservan las cabeceras, relaciones y
pies; se admiten exclusivamente los indicadores y disposiciones
contrastados. Se rechazan capítulos o referencias ausentes,
duplicadas, relaciones desconocidas, tipos no contrastados,
porcentajes de coste distintos y terceras estructuras distintas de
cero, sin intentar reconstruir campos por similitud de importes.

La auditoría coordinada selecciona este lector si existe una clave
MEDCER con la estructura contrastada. No modifica la ruta moderna,
ni la proyección de certificaciones, ni la base de datos. No hay
BC3 homónimo de la obra histórica para un contraste externo
adicional; si se facilita uno, su contraste queda explícitamente
pendiente en esta ruta.

## Cobertura

Los 56 estados de los tres artefactos se han vuelto a contrastar:
41 estados presupuestarios conciliados, 228 ocurrencias de capítulo
y 312 de partida incluyendo revisiones. Los 15 estados restantes
son catálogos, no presupuestos fallidos. Quedan por leer sus
estructuras de catálogo y los descompuestos/recursos de la obra
histórica. La lectura de precios y jerarquía presupuestaria no
autoriza importación efectiva ni acredita los indicadores de
aplicación de GG, BI o retención.

115 pruebas dirigidas superadas, ocho nuevas. No se inició
validación general ni se fusionó la rama con main.
