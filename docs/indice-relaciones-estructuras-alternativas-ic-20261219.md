# Índice de relaciones IC y estructuras alternativas — 19/12/2026

## Muestras

Se repitió la lectura de las 56 instantáneas nativas de los artefactos
17240902989, 17244025091 y 17241122454. Se trata de 39 estados de
presupuesto moderno, dos estados de presupuesto mixto histórico y
15 estados de catálogo. Los DBD y las revisiones DBZ de una misma
obra se contabilizan como ocurrencias, no como obras independientes.

## Registros secundarios IC

El par primario/secundario del índice de registros aporta una
segunda descripción de la estructura. El prefijo del registro
secundario contiene dos listas consecutivas. Cada una tiene:

- marcador de cinco bytes FF FF FF FF 00;
- número de referencias, uint32 little endian;
- tantas referencias como indica el contador, con longitud de un
  byte seguida del código completo, incluido el prefijo IC.

La primera lista contiene los padres, la segunda los hijos. Se
contrasta la pertenencia exacta en ambos sentidos, no el orden:
el orden de capítulos, partidas y líneas económicas procede del
registro primario. No hay magnitudes económicas en esas dos listas.
Los registros de estos índices pueden contener bytes residuales tras
las listas, incluidos marcadores y códigos que parecen referencias.
No se añaden al grafo activo ni se descartan sus bytes.

| Resultado | Presupuestos | Catálogos | Total |
|---|---:|---:|---:|
| Conceptos primarios | 1700 | 41711 | 43411 |
| Índices leídos | 1582 | 41711 | 43293 |
| Conceptos aislados sin índice | 118 | 0 | 118 |
| Índices con cola preservada | 387 | 33 | 420 |
| Relaciones dirigidas distintas de primario | 2728 | 41968 | 44696 |
| Diferencias de pertenencia | 0 | 0 | 0 |

No falta ningún índice en un concepto con relaciones. Los 118
conceptos sin secundario están aislados respecto a este grafo;
ello no demuestra que sus otros datos carezcan de utilidad.
Se comprueban también referencias complementarias sin coste,
auxiliares compartidos y pertenencia de recursos al catálogo.
Los registros malformados y las diferencias se informan de manera
independiente sin sustituir el grafo primario ni borrar resultados
de otros subsistemas.

## Estructuras económicas de descompuestos

| Estado por estructura | Primera | Segunda | Tercera |
|---|---:|---:|---:|
| Conciliada con rendimientos no nulos | 220 | 143 | 27 |
| Sin magnitud ni rendimiento | 0 | 42 | 193 |
| Precio almacenado sin rendimientos | 0 | 35 | 0 |

Las 35 ocurrencias pendientes corresponden a 19 pares distintos
de registro primario/secundario: 16 partidas de la obra histórica
(duplicadas en DBD y DBZ) y tres del garaje corregido. En los 35
casos todos los rendimientos de la segunda estructura son cero.
Los índices redundantes concilian los vínculos completos pero no
aportan los rendimientos ausentes. No pueden reconstruirse los
descompuestos alternativos a partir de esos índices.

Se ensayaron, sin incorporarlos como fórmula de importación,
rendimientos principales multiplicados por precios secundarios
(incluso cero) y sustitución del precio secundario cero por el
principal, recalculando porcentajes sobre las líneas anteriores.
Solo una de las 19 partidas distintas coincide en ambos ensayos:
la coincidencia no prueba una regla universal. Por ejemplo, en
una partida histórica el precio alternativo es 18,92 y los dos
candidatos arrojan 0,81 y 24,93. En una moderna, el precio
alternativo 31,78 se enfrenta a 33,49 y 34,11. Se conserva el
precio almacenado sin inventar rendimientos ni marcarlo como
precio recalculable.

## Estructuras alternativas de capítulos modernos

En las 39 instantáneas modernas se contrastan las cantidades de
relación de forma independiente:

- segunda estructura: factor por el valor de desplazamiento 22
  del bloque de relación de 53 bytes (cantidad alternativa);
- tercera estructura: factor por el double de desplazamiento 30
  (candidato de cantidad tercera, sin asegurar semántica universal).

Cada precio procede de su posición en el concepto; cada porcentaje
de coste, de su posición en la configuración económica v24. Se
calculan candidatos de importe directo y con porcentaje aplicado
al precio unitario antes del producto, a céntimos. Para una
estructura se exige un mismo candidato en todo el árbol. Los
capítulos actúan como acumuladores de subtotales: no se vuelven a
multiplicar los subtotales por las cantidades de relación de capítulo.

Se distinguen dos sumas: recursiva desde las partidas y local con
los importes almacenados de subcapítulos. Una coincidencia local
no afirma que las partidas reconstruyan el importe.

| Resultado de la segunda estructura | Capítulos |
|---|---:|
| Conciliación recursiva con precio no nulo | 105 |
| Conciliación recursiva con precio cero | 75 |
| Coincidencia únicamente local | 12 |
| Importe almacenado en capítulo vacío | 6 |
| Total capítulos modernos | 198 |

En las seis primeras revisiones de la escuela, un capítulo sin hijos
tiene 23258,62 en la segunda estructura. El capítulo padre y la raíz
conservan 30185,85, suma de 6927,23 y el valor del capítulo vacío.
La reconstrucción recursiva da 6927,23. Así se identifica el origen
de 18 diferencias (seis del capítulo vacío y doce de sus ascendientes);
no es un error de redondeo ni se subsana creando partidas de ajuste.

En los 33 estados modernos restantes, la segunda estructura concilia
en todos los capítulos (28 coinciden con ambos escenarios y cinco
con el candidato de coste). La tercera estructura concilia en los
39 estados modernos: seis capítulos con precio no nulo y 192 con
precio cero. Para la segunda estructura histórica se mantiene
el lector mixto específico ya contrastado. Estos resultados no
prueban el significado contractual de los precios alternativos
ni convierten las magnitudes nulas en prueba de aplicación de costes.

## Integración y límites

La auditoría devuelve indice_relaciones_ic y
estructuras_alternativas_ic17, además de clasificar cada estructura
de descompuesto. Conserva los bytes originales, cantidades cero,
precios almacenados, diferencias por capítulo y colas no interpretadas.
No se autoriza persistencia, no se inventan conceptos de ajuste y no
se fusiona con main. Siguen pendientes los datos documentales,
la recuperación de rendimientos alternativos no registrados y la
proyección al modelo persistente sin pérdida.

144 pruebas dirigidas superadas, doce nuevas. Se comprobó de nuevo
la lectura integrada sobre las 56 instantáneas. No se lanzó una
validación general.
