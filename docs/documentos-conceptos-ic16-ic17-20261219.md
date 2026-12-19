# Documentación de conceptos IC v16/v17 — 19/12/2026

## Alcance

Se analizaron nuevamente los registros IC primarios de las 56
instantáneas de los artefactos 17240902989, 17244025091 y 17241122454:
41 estados de presupuesto y 15 de catálogo. Los resultados son
ocurrencias en estados de origen, no un número de obras distintas.

| Campo recuperado | Presupuestos | Catálogos | Total |
|---|---:|---:|---:|
| Conceptos | 1700 | 41711 | 43411 |
| Fechas no nulas | 1616 | 257 | 1873 |
| Descripciones no vacías | 614 | 242 | 856 |
| Referencias de cabecera | 156 | 58 | 214 |
| Primera referencia de pie | 1000 | 0 | 1000 |
| Segunda referencia de pie | 148 | 0 | 148 |
| Notas de recurso | 0 | 4 | 4 |
| Extensiones históricas con texto | 4 | 0 | 4 |
| Grupos de parámetros | 466 | 0 | 466 |
| Valores enteros de parámetros | 5194 | 0 | 5194 |

Todas las cabeceras y los pies de recurso/descompuesto de obra
contrastados se leen sin error. En 228 capítulos de presupuesto y
80 capítulos o descompuestos de catálogo se interpreta la cabecera
textual y se deja el pie al lector estructural correspondiente.

## Cabecera textual y fecha

La unidad, el resumen y la descripción están delimitados por
longitud uint16. Se decodifican como CP1252, sin sustituir bytes
inválidos, eliminar tildes o modificar los saltos de línea. Los
identificadores de cuatro bytes se conservan como enteros y el
registro original íntegro sigue disponible.

En los cuatro primeros bytes inmediatamente anteriores al byte
nulo que precede a los precios se identifica la fecha:
`n = (Y - 1900) * 10000 + M * 100 + D`. Por ejemplo 1240712 es 12/07/2024.
El cero se conserva como ausencia de fecha, no como 01/01/1900.
Las 1873 fechas no nulas constituyen fechas de calendario válidas;
su rango es 17/07/2006–12/07/2024. No se presupone que sean fechas
de creación de obra, revisión contractual o ejecución.

En cuatro pares de DBD/BC3 homónimos se verificaron los 159
conceptos compartidos. Unidad, resumen y descripción coinciden
normalizando únicamente espacios y saltos para el contraste; 157
fechas coinciden con la fecha de BC3 y en dos conceptos ambas
están vacías. Hay cuatro conceptos complementarios nativos no
exportados a BC3, ya identificados en el contraste económico.
No se modifica el texto nativo para acomodarlo a BC3.

## Pie documental de recursos

Tras la cabecera de precios y cinco bytes nulos se identifica
una cadena de referencia de cabecera. En 54 recursos de la muestra
es diferente del código activo: no se utiliza para renombrarlo.

En v17 siguen nueve bytes nulos, texto de nota con prefijo de
longitud, tres bytes nulos, un indicador y, si vale uno, otra
referencia con prefijo de longitud, seguida de un byte nulo final.
Las 820 referencias de este pie de recurso coinciden con el
código activo. Las cuatro ocurrencias de notas de catálogo
conservan los saltos de línea originales; su contenido no se
convierte en una fórmula de precio o un descuento aplicado.

En cuatro recursos v16 aparece una extensión con texto breve
tras doce bytes nulos. Se conserva el texto y todo el bloque sin
identificarlo como nota, valor lógico o indicador operativo.

## Pie documental de descompuestos de obra

Hay 40 ocurrencias v17 de pie documental vacío (dos bytes nulos).
En las otras 148 v17 y las 32 v16 hay una primera referencia de
texto; en v17 además otra referencia. La primera no coincide en
diez casos con el código activo; las dos referencias v17 difieren
entre sí en 17 casos. Se conserva cada campo por separado.

Les sigue un prefijo de seis bytes (01, más cinco nulos), un
contador de grupos uint32 y el número de grupos indicado. Cada
grupo contiene un marcador nulo, nombre de longitud uint16,
otro marcador nulo, contador uint32 y esa cantidad de valores
uint32. En v17 se constatan cinco bytes nulos finales; v16 termina
al acabar el último grupo. Se recuperan así 466 grupos y 5194
valores en su orden original. Estos enteros no se interpretan
como precios, rendimientos, mediciones, índices oficiales ni
selecciones de un generador sin un contraste externo de su
significado.

El nuevo apartado documentos_conceptos_ic de la auditoría
conserva los textos, referencias, fechas, notas, parámetros y
bytes originales. Un pie documental no contrastado se informa
sin invalidar la lectura económica; no se autoriza persistencia
automática al proyecto. 153 pruebas dirigidas superadas, nueve
nuevas. No se ejecutó una validación general ni se fusionó main.
