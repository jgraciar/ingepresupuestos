# Fase 7: subtotal BIM de 73,404 y certificaciones por partida

## Resolución numérica del subtotal

Se han reabierto el triplete garageQtesCORREC del artefacto 17240902989,
el IFC GARAGE.ifc y el documento SUPPORT_COURS.pdf incluido en el mismo
paquete. En la página 19 del documento figura la partida ENC010 con
47,019 m² como cantidad de presupuesto y la configuración de redondeo
a tres decimales en las dimensiones y subtotales. El registro MEDIC de
la misma partida contiene 47,019 en el puesto 0, 73,404 en el puesto 3
y 0 en el puesto 4, sin tabla en el último. No se debe sustituir la
cantidad de presupuesto por la del puesto 3.

Se encontró un contraste adicional dentro de la propia base: la
tabla TBLME_00000013 asociada a la partida GMB010 y MEDIC_00000004,
puesto 3, tiene la misma geometría (identificadores de elementos,
deducción, textos, dimensiones y cabecera de grupo) que la
TBLME_00000015 de ENC010, pero sin fórmula y sin multiplicador.
La primera da exactamente 36,356 m². La segunda tiene la fórmula
de cabecera y de las tres líneas positivas B+(0.52/3), un separador
de deducción, la línea negativa con A=-1 y B=2,988 y un valor D=2
en el cierre de subtotal. En el IFC se reconocen los tres elementos
240767, 241113 y 241327; la referencia de deducción contiene el
identificador del tercero junto al del hueco. No se usan otras
cantidades del IFC como sustitución de las editadas en la tabla.

La interpretación que reproduce el valor almacenado, sin introducir
constantes correctoras, es aplicar la expresión de cabecera también
al área del hueco, conservar el signo de su deducción, redondear cada
parcial y multiplicar el subtotal neto por dos:

| Identificador BIM | Área original | Parcial con fórmula y signo |
|---|---:|---:|
| 240767 | 9,405 | 9,578 |
| 241113 | 11,807 | 11,980 |
| 241327 | 18,132 | 18,305 |
| 241327;242136 | -2,988 | -3,161 |
| Subtotal | 36,356 | 36,702 |

36,702 x 2 = 73,404 m². La expresión sin redondeo intermedio
daría 73,405333..., por lo que la precisión de los parciales importa.
El cálculo alternativo que deja la deducción sin fórmula da 73,750.

El nuevo módulo comprueba una pareja estructural única, cabecera
de fórmula idéntica en las líneas positivas, valores B y referencias
BIM idénticos a los de una tabla ordinaria ya conciliada, dirección
de deducción, signos unitarios y multiplicador de cierre. No recibe
el importe esperado para seleccionar la regla. La comparación
posterior conserva ambas cantidades. Esta coincidencia y la
contraparte geométrica sustentan la interpretación, pero no
demuestran independientemente la semántica general de todos
los descuentos o cierres en otros archivos. Se identifica como
`conciliada_formula_inferida`, no como cálculo estricto confirmado;
si no hay pareja única, o la estructura difiere, no se aplica.
No se modifica el cálculo estricto ni se habilita persistencia.
La documentación de subtablas y extracción de mediciones distingue
fórmulas de cabecera y grupos de deducciones, pero no especifica
esta representación binaria concreta.

## Proyección de certificaciones a partidas

Se añadió proyección de solo lectura por identidad de medición,
padre e hijo, para resumen histórico v5 (MEDCER v3/v4/v6)
y series DBZ v6 contrastadas. Se conservan fecha, impuesto del
periodo, cantidad acumulada y anterior, precio propio de cada
estado y diferencia de importes acumulados. Antes de que exista
una certificación explícita de una partida no se fabrica una
cantidad cero. El uso aritmético de cero para representar ausencia
de importe anterior no altera el campo de origen ausente.
En DBZ se rechaza el cambio de identidad padre/hijo y la
desaparición de una partida ya certificada en revisiones sucesivas.
Los registros de configuración de medición quedan separados.
La proyección no aplica GG, BI, IVA ni retención.

Los ocho periodos distintos de las dos obras originales se vinculan
a 101 apariciones de partidas por periodo (69 históricas y 32
modernas). Los acumulados e incrementos coinciden al céntimo
con sus resúmenes; en la obra de 2020 también con el CSV de
certificaciones recuperado anteriormente.

| Fecha | Partidas con puesto explícito | Acumulado | Incremento |
|---|---:|---:|---:|
| 01/08/2006 | 10 | 18 924,44 | 18 924,44 |
| 01/09/2006 | 13 | 30 369,23 | 11 444,79 |
| 01/10/2006 | 14 | 44 990,94 | 14 621,71 |
| 01/11/2006 | 16 | 72 374,25 | 27 383,31 |
| 29/12/2006 | 16 | 88 959,42 | 16 585,17 |
| 30/10/2020 | 4 | 2 654,39 | 2 654,39 |
| 30/11/2020 | 13 | 18 509,97 | 15 855,58 |
| 31/12/2020 | 15 | 26 145,08 | 7 635,11 |

En siete líneas-periodo (tres históricas y cuatro modernas)
la diferencia de importes acumulados no coincide con redondear
a dos decimales el producto del incremento de cantidad por el
precio. Por ejemplo, en 2020, GMB010c, precio 40,81, pasa de
33,525 a 67,050: acumulados 1368,16 y 2736,31, incremento
1368,15, mientras que el producto del incremento redondeado
da 1368,16. La proyección conserva ambos resultados y la
diferencia, sin ocultarla ni ajustar el precio. También admite
el contraste de un cambio de precio por periodo, probado
con registros sintéticos, sin fingir que se observó en estas
dos obras.

## Verificación

Se ejecutó de nuevo la auditoría integrada de los 56 estados
originales: 56 cabeceras económicas leídas, 261 vinculaciones
explícitas, 480 conciliaciones de mediciones estrictas y una
conciliación numérica con fórmula inferida, sin otras pendientes
en este corpus. La serie histórica aparece duplicada en dos
estados; se han contado cinco periodos distintos, no diez.
97 pruebas dirigidas superadas (11 nuevas).
Se revisó el listado de artefactos recientes: no se detectó una
nueva muestra nativa en los 15 publicados más recientes.
No se ejecutó la validación general ni se creó proyecto editable
o se fusionó con main. Queda el contraste de indicadores de
aplicación efectiva del pie económico y la integración del
modelo de certificaciones con el importador y su persistencia.
