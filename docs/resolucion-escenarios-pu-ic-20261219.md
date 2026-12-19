# Escenarios económicos, precisión de precio y naturaleza otros en IC

Base: 847cc218b1379998be7d6d1085131d6ee13ac876.

## Evidencia de la naturaleza no clasificada

Se releyeron las 56 instantáneas binarias, sus relaciones económicas
y documentos externos. Las 4 ocurrencias detectadas en garaje corresponden
a un único código, 00275, relacionado desde GOC010, con tipo de concepto
0, tipo de relación 2, unidad U, cantidad 1 y precio 140 EUR. El PDF
formativo SUPPORT_COURS.pdf, página 19/27, indica que la naturaleza de esa
línea es «autre» y confirma código, cantidad y coste. SHA-256 del PDF:
`477751310b17d18e10e7643d3991fa490ac339f7905f88b96693ffc1e2f1ca6c`.

La correspondencia tipo 0 en relación económica 2 se proyecta como
naturaleza nativa OTRO, sin asignar tipo de recurso de la aplicación.
Es una correspondencia contrastada para las cuatro ocurrencias de
ese concepto; no se generaliza a las líneas tipo 0 en otras relaciones.
No es equivalente a una subcontrata ni a un material.
Las líneas se calculan con el motor existente solo como comprobación
aritmética de parciales y bases encadenadas, sin contabilizar su
naturaleza en los informes ni autorizar escritura. El motor actual
utiliza la precisión de MAT para un tipo no previsto: esa regla se
usa únicamente como cálculo provisional, no como clasificación.
Las cuatro ocurrencias quedan pendientes de persistencia hasta
incorporar una categoría propia en el programa y sus informes.

## Porcentajes en presupuestos sin medición

Las 29 ocurrencias con dos PU posibles tienen medición cero y se
encuentran en presupuestos con raíz cero. Las dos fórmulas producen
el mismo importe; por tanto, el total no permite deducir si los
costes de obra están aplicados. En otros tres PU con tres decimales
y medición cero, el candidato con costes no está contrastado en el
lector nativo y se mantiene nulo.

Se han vuelto a contrastar los cuatro BC3 homónimos de las muestras
del artefacto 17241122454. En los dos pares ambiguos (escuela y aseos),
los tres y cinco precios unitarios respectivamente coinciden con
los precios directos nativos, y la declaración de coste indirecto
BC3 es 0, frente a la configuración nativa de 3 %. Los capítulos,
su orden, factores y rendimientos coinciden. Las huellas de
los dos BC3 son:

- Escuela: `466de4b319c8d36b80efda5a214149958f6ae521709eb99bca7feffff05ad792`.
- Aseos: `0cf8ba1c7ca51a688fab63c5c7c1fd6a3ac1055869e016b1e0d51dcb0f2772f5`.

La exportación verifica una presentación sin recargo, no una
desactivación del coste en el archivo nativo. No se asigna el
BC3 a las revisiones DBZ: la última revisión de escuela difiere
en DG_LDESC_RAIZ, IC raíz e IC01; la de aseos difiere en DG_MEDDXF.
Las coincidencias económicas no son identidad de instantánea.

La previsualización acepta una elección explícita de escenario:
`directo`, `con_coste_candidato`, o `directo_exportado_bc3` si
se ha contrastado la estructura completa y existe el cero declarado
de la exportación. Se rechazan elecciones contradictorias con los
capítulos conciliados y un candidato sin PU conocido. Se conservan
los dos precios, el porcentaje configurado, el estado nativo y la
procedencia de la elección. La ausencia de elección continúa
bloqueando los PU ambiguos. No se atribuye una decisión al usuario
por el mero hecho de previsualizar ambos escenarios.

## Precisión unitaria independiente

Tres precios de partida simple no tienen precisión de céntimos:
403,583; 184,369; 218,447. Se mantiene la cifra original mediante
`decimales_pu=3`, sin aumentar los decimales de importes (2).
No se calcula un PU con recargo no contrastado para esas partidas.
Esta opción es de previsualización, no altera la preferencia global
ni implementa todavía la presentación de tres decimales en la
interfaz; será necesaria una configuración de precisión por proyecto.

## Resultado de las pruebas dirigidas

56 instantáneas procesadas, 41 presupuestos conciliados en origen.
Se mantiene la comparación independiente de total declarado y total
recalculado.

| Escenario de contraste | Instantáneas |
|---|---:|
| Sin elección explícita, con tres decimales de medición y PU: sin bloqueos | 27 |
| Sin elección explícita: con bloqueos | 14 |
| Elección explícita de directo solo en los estados indeterminados: sin bloqueos | 37 |
| Elección explícita anterior: pendientes por categoría OTRO | 4 |
| Elección explícita de exportación directa, comprobable solo en los dos pares | 2 |
| Totales comprobados con el cálculo real (incluidos cuatro con OTRO no persistible) | 41 |
| Diferencias monetarias en ese contraste | 0 |

No se ha aplicado automáticamente la elección de directo. El último
contraste se ejecutó en un proceso aislado con la precisión de medición
a tres decimales y con cuatro decimales de cantidad de ACU. Para
cargar el motor se sustituyeron únicamente dos símbolos de autenticación
ausentes en el entorno por funciones que fallan si se llaman;
no se probó la autenticación ni la interfaz.

184 pruebas unitarias dirigidas superadas (5 nuevas). Reproducción:

```sh
PYTHONPATH=. python -m scripts.comprobar_proyeccion_presupuesto_ic \
  --indice nuevas/conceptos/indice.json --artefactos nuevas --motor --decisiones
```

Permanece pendiente incorporar las decisiones a la persistencia
operativa, la configuración por proyecto de los decimales,
la categoría otros en las clasificaciones y los informes,
y la conversión de planillas y certificaciones. No se escribieron
proyectos ni se ejecutó la validación general.
