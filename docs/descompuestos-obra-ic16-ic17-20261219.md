# Descompuestos de obra IC v16/v17 — 19/12/2026

## Alcance y resultados de lectura

Se amplía el lector de registros IC de presupuestos, independiente
del lector de catálogos. Se analizan las mismas 56 instantáneas de
los artefactos 17240902989, 17244025091 y 17241122454. Se conservan
los registros originales y las tres estructuras económicas por
separado; las revisiones son instantáneas, no obras independientes.

| Magnitud | Número de ocurrencias |
|---|---:|
| Estados de presupuesto | 41 |
| Estados de catálogo (fuera de este lector) | 15 |
| Conceptos IC de presupuesto | 1700 |
| Conceptos descompuestos | 220 |
| Descompuestos v17 / v16 | 188 / 32 |
| Líneas económicas | 1883 |
| Líneas de rendimiento ordinario | 1703 |
| Líneas porcentuales | 180 |
| Referencias complementarias sin coste | 346 |
| Descompuestos con diferencia del primer precio | 0 |
| Bases porcentuales principales con diferencia | 0 |
| Descompuestos con diferencia si se redondea solo al final | 97 |
| Descompuestos con diferencia del segundo precio | 35 |
| Descompuestos con diferencia del tercer precio | 0 |

## Disposición de los registros

La cabecera común incluye versión, identificadores, unidad,
indicadores, resumen, descripción y tres precios de doble precisión.
En tipo 2 se identifica una cabecera adicional de 34 bytes (precios
a partir del desplazamiento 5), seguido de alias, indicador y, en
v17, una extensión opcional con las etiquetas FSC, FLN o FCO. El
contador tras esta extensión es el contador real de líneas; el entero
anterior al alias difiere de él en 16 registros contrastados.

Cada línea conserva marcador (0 en v16, 1 en v17), código de hijo
y bloque de 42 o 43 bytes, respectivamente. Los rendimientos son
tres doubles en desplazamientos 4, 12 y 20 del bloque. En relaciones
tipo 64 hay una extensión de 24 bytes con las tres bases porcentuales.
Se conservan los indicadores y bytes originales. No se asigna
significado a etiquetas o indicadores cuya función no se conoce.

Tras las líneas se identifica un prefijo de pie específico de cada
versión; v17 presenta además, en dos registros, una lista opcional
de valores que se conserva sin atribuirles significado. El indicador
siguiente contiene las referencias complementarias con prefijos
op y au. Se verifican contra conceptos tipo 112 o 128, con los tres
precios cero. No se les asigna rendimiento económico inexistente.
Se conserva íntegramente el resto del pie documental sin pretender
interpretarlo.

## Conciliación económica

Para cada estructura, los importes de las líneas ordinarias son el
rendimiento multiplicado por el precio original correspondiente.
Para una línea porcentual se utiliza la base explícita y el
coeficiente original (por ejemplo, 0,02 equivale al 2 %). El importe
de cada línea se redondea a céntimos antes de acumularlo. Las 180
bases de la primera estructura coinciden con la suma de las líneas
precedentes ya redondeadas. Los 220 precios principales se
reproducen exactamente; 97 no coinciden al redondear únicamente
la suma de los productos no redondeados.

En la segunda estructura, 32 descompuestos históricos y tres
modernos tienen precio almacenado no nulo sin los rendimientos
necesarios para reproducirlo. Se conservan las cantidades y precios
de origen y se informa de las diferencias; no se reutilizan
rendimientos de otra estructura ni se presupone que son erróneos.
La tercera estructura coincide en la muestra, incluidos los ceros,
sin que ello pruebe que la estructura alternativa se usa.

## Contraste externo

En cuatro pares DBD/BC3 homónimos del artefacto 17241122454 se
contrastaron 159 conceptos compartidos, 244 líneas económicas
(218 ordinarias y 26 porcentuales) y 54 referencias complementarias.
No hubo diferencias en tipos, primeros precios, orden de relaciones
o rendimientos (factor por rendimiento de BC3). En las referencias
complementarias BC3 se observa cantidad 1; el nativo solo aporta
la referencia. Cuatro conceptos complementarios sin coste de la
escuela no aparecen en su BC3 y se conservan en el resultado nativo.
No se compara el BC3 final con revisiones anteriores.

| Tipo IC | Tipo BC3 observado |
|---:|---:|
| 0, 2, 3, 7 | 0 |
| 16 | 1 |
| 32 | 2 |
| 48 | 3 |
| 64 | 4 |
| 112 | 7 |
| 128 | 8 |

## Integración y límites

La auditoría devuelve el apartado descompuestos_obra cuando ya
existe una jerarquía presupuestaria. Una variante desconocida deja
este apartado pendiente sin borrar los resultados de economía,
mediciones o certificaciones. Se detectan hijos ausentes, ciclos,
tipos no contrastados y diferencias; se conservan también los
conceptos ajenos al árbol presupuestario. No hay persistencia ni
autorización de importación automática. Quedan por interpretar las
estructuras alternativas, el pie documental, y proyectar al modelo
persistente los precios, bases, referencias y auxiliares sin pérdida.

132 pruebas dirigidas superadas (nueve nuevas), incluidas las
pruebas previas de auditoría nativa. Se repitió la lectura de las
56 instantáneas y de los cuatro pares DBD/BC3, sin ejecutar
validación general ni fusionar con main.
