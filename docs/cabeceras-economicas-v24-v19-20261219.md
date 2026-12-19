# Fase 7: ampliación de cabeceras económicas y contraste BC3

## Muestras examinadas

Se volvieron a leer los 56 estados de bases nativas (tripletes y
revisiones DBZ; no son 56 obras independientes) de los artefactos
17240902989, 17244025091 y 17241122454. Se identificaron 29 cabeceras
DG_DATOSBDARQ v24 diferentes por SHA-256. Las 29 se leen ahora; nueve
contenidos distintos no correspondían a las longitudes admitidas antes.

Las estructuras compactas v24 de 34 bytes de prefijo admitidas son
de 232, 239, 387 y 567 bytes de registro. Las extendidas de prefijo de
43 bytes, de 242, 245, 248, 396, 537, 566, 576, 690, 729 y 738 bytes.
Se comprueban prefijo, valores finitos, etiqueta de longitud variable
y su marcador posterior. La retención solo se recupera directamente
en el tipo de 248 bytes con etiqueta TVA previamente contrastado.

Se han leído también los cinco catálogos CYP del artefacto 17213498320:
SINAPI AC y AM de enero de 2024 y enero de 2025 y EMOP 2023.
Contienen 96 396 registros de índice en total (no son conceptos
independientes ni certificaciones). Sus cabeceras v24 tienen 255 bytes,
dos variantes de prefijo de 43 bytes, tres porcentajes de costes de 3,
GG 13, BI 6 y un impuesto genérico de 17, con etiqueta original
`Impostos Diversos`. No se equipara este último al IVA español.
El catálogo histórico CYP del artefacto 17193266763, de 42 registros,
usa una cabecera v19 de 120 bytes, prefijo de 34 bytes, cuatro valores
3, 13, 6 y 16 y la misma etiqueta. Se preserva esta tupla original
sin asignarle una semántica uniforme ni aplicar los porcentajes.

## Contraste con BC3

Se han leído directamente cuatro pares homónimos DBD/IDX/DAT y
BC3 del artefacto 17241122454, sin modificar los originales.

| Muestra | CI candidato / GG / BI / impuesto configurados | ~K CI / GG / BI / IVA declarados |
|---|---|---|
| Escuela | 3 / 13 / 6 / 20 | 0 / 0 / 0 / 20 |
| Aseos públicos | 3 / 13 / 6 / 20 | 0 / 0 / 0 / 20 |
| Viviendas 11 y 12, inicial | 3 / 16 / 6 / 20 | 3 / 16 / 6 / 20 |
| Viviendas 11 y 12, corregida | 3 / 16 / 6 / 20 | 3 / 16 / 6 / 20 |

Los porcentajes se muestran redondeados para lectura. El contraste
conserva los valores binarios convertidos a decimal y la declaración
original BC3, calcula la diferencia a seis decimales y distingue
cero explícito de ausencia o valor no interpretado. El primer
porcentaje de costes es solo candidato de CI; no se le atribuye esa
semántica en todas las variantes. No se asigna a un presupuesto
el pie de una configuración ni se resuelve automáticamente una
discrepancia. El emparejamiento por nombre no demuestra que los
archivos sean exactamente la misma revisión. En la escuela hay
además revisiones históricas con porcentajes configurados a cero.
El significado de los indicadores y la cronología de exportación
siguen sin corroboración.

## Medición residual

La excepción de la tabla TBLME_00000015, valor nativo 73,404,
permanece pendiente. La hipótesis de multiplicar por dos el subtotal
de los tres parciales (9,578 + 11,980 + 18,305) menos 2,988 produce
73,750. La diferencia es 0,346. No se ha añadido una corrección
ad hoc ni alterado el registro para simular una conciliación.

## Pruebas y alcance

73 pruebas dirigidas de lectura nativa, certificaciones, compresión,
índices, tablas de medición, DBZ y economía superadas (5 nuevas).
En un intento adicional de descubrimiento amplio de pruebas, dos
errores de entorno impidieron comprobar la proyección y la suite del
importador BC3: falta la dependencia werkzeug necesaria para cargar
core.database. No equivale a una validación general de la aplicación.
Sin cambios de esquema, persistencia automática ni fusión con main.
