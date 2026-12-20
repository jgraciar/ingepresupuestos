# Fase 7 — contraste de mediciones y certificaciones PZH (20/12/2026)

Continuidad de `20c9e5be5e01143551ffec238de8a2994801d4d8`. Se reanalizan los
seis PZH originales, no se reescriben archivos ni se habilita el importador
definitivo. El inventario de GitHub no contiene artefactos nuevos respecto
a la auditoría anterior. La segunda descarga Curtidores (RAR renombrado
ZIP) contiene el mismo PZH según SHA-256 del inventario de extracción.

## Tabla de fases corroborada por las líneas originales

Se cruzan los directorios 386 (medición), 474 (certificación), 1618
(tabla por fases) y 122 (relaciones), con claves completas padre, hijo y fase.
El campo 1 de la tabla 1618 se comporta como máscara de presencia de líneas:
bit 1 si existen líneas presupuestarias; bit 2 si existen líneas de certificación,
aunque solo contengan comentarios. No sustituir ausencia por cero.

| Campo tabla 1618 | Hipótesis corroborada | Contraste |
|---|---|---:|
| 1 | Máscara de presencia de líneas de los dos tipos | 14012/14012 |
| 2 | Suma de mediciones presupuestarias con precisión interna | 452/453 |
| 3 | Cantidad certificada de la fase (ausente si no hay números) | 14012/14012; 4 numéricos |
| 7 | Cantidad de presupuesto redondeada a dos decimales, repetida; compatible con acumulado del campo 2 | 14012/14012 |
| 8 | Cantidad certificada a origen, contrastada mediante la suma independiente de las líneas de certificación de fases anteriores y actual | 14012/14012; 278 presentes |

El campo 7 concilia redondeando a dos decimales el acumulado del campo 2;
todas las muestras tienen campo 2 únicamente en fase 1, por lo que todavía
no se ha contrastado la semántica con presupuesto modificado en fases
posteriores. El campo 8 concilia con la suma de los parciales numéricos
de certificaciones hasta la fase correspondiente; las cantidades ausentes
se mantienen ausentes, tampoco se expanden a origen como movimientos.

Las 453 parejas de la tabla de fases se corresponden con relaciones únicas.
El campo 15 de relación coincide con el acumulado final de certificación;
el bit 16 numérico del campo 1 de relación coincide con la presencia de
certificaciones numéricas en las 453 parejas (4 con cert. numérica,
449 sin ella). La existencia de una línea vacía no activa ese bit. No se
atribuye significado a otras marcas ni a otros tipos de relación.

## Certificaciones realmente registradas en los binarios

De las 13 líneas del directorio 474, cuatro contienen cantidades y las
otras nueve son vacías o comentarios; cinco grupos pareja-fase, cuatro
numéricos y uno con línea vacía.

| PZH | Partida | Fase | Cantidad presupuesto | Cantidad certificada fase |
|---|---|---:|---:|---:|
| Curtidores | MU90GR100 | 1 | 1743,75 | 71,4 |
| Vivienda | E19XEC0433 | 3 | 2 | 5 |
| Vivienda | E19XEC050 | 3 | 1 | 3 |
| Cubierta | E01DFM020 | 1 | 3,12 | 2,34 |

En Vivienda se leen comentarios literales `CERTIFICACION N° 3` asociados a
las dos partidas (BAÑO y COCINA). El campo 8 no está presente en las fases
1 y 2, aparece en la 3 y se conserva hasta la 92. En Curtidores aparece para
MU90GR100 en las fases 1–97, y en Cubierta en la única fase. No confundir
278 apariciones del campo acumulado con 278 certificaciones emitidas.
No se han hallado documentos firmados de certificación ni precios históricos
de esas fases; los porcentajes, importes oficiales y validez administrativa
no quedan acreditados. Cubierta carece de precios; nunca imputar precio cero.

## Precisión de mediciones: evidencia nueva

Los ensayos por separado de redondeo por línea a dos y tres decimales
(o resolución de referencia corroborada) reproducen 452/453 valores
del campo 2, con tolerancia limitada a ocho ULP y máximo 0,000001.
No se autoriza inferir una precisión global.

En Les Preses, 157 grupos son compatibles con ambas precisiones, 17 solo
con tres decimales y ocho solo con dos. Dos grupos tienen exactamente
las mismas dimensiones, comentarios, marcas y orden de líneas:
`02.03.00.0001` y `03.01.01.0002`. Ambos contienen 17×1×1×3=51 y
1×3,46×1,7×3=17,646; campo 2 del primero 68,646 y del segundo 68,65;
campo 7 y cantidad relación 68,65 en ambos. Incluso la unidad es m³
en los dos. Por tanto, ni unidad ni precisión única para toda la obra
determinan el valor interno observado. No se ha identificado el origen
de esta diferencia (configuración particular, edición, valor recalculado
o conservado). La identificación exige conservar la cantidad nativa y
su precisión por grupo, no escoger automáticamente el redondeo que cierre.

Única discrepancia sin explicación por redondeo: Cubierta, capítulo 02,
partida E02SZ070 (cinco líneas). 8,64+5,76+4,32+68+76=162,72. Campo 2,
campo 7 y cantidad de relación = 181,44 (diferencia 18,72, exactamente
la suma de las tres primeras líneas). Puede ser un valor almacenado no
recalculado; no hay evidencia de una segunda medición válida y no se duplica
la suma para cerrar. Mantener la discrepancia.

## Reproducción

`PYTHONPATH=. python scripts/contrastar_fases_pzh.py ORIGINAL1.pzh ORIGINAL2.pzh ...`

La evidencia JSON conserva el SHA-256 de cada original, todos los recuentos,
eventos de certificación y las discrepancias. Siete pruebas nuevas, incluidas
ausencia vs. cero, fase negativa, acumulado incorrecto, referencia no
corroborada, duplicado y precisión mixta. Pruebas dirigidas locales: 61
casos PZH (53 superados y ocho omitidos por fixtures externos) y cuatro
casos adicionales del auditor de patrones (cuatro superados). No se inicia
regresión general ni se modifica main.

Siguientes pasos: contrastar certificaciones de distintos periodos en una
misma relación con una liquidación real, localizar precios de fase;
buscar campos que distinguen presupuesto original/modificado y precisión
de cálculo almacenada. Mantener cantidades y acumulados separados en la
futura proyección de informes y persistencia.

Código y pruebas dirigidas en candidato-integracion-nativa, commit 0432b6a18813ec717c83a5588e3d8e9d4eda921f:
https://github.com/jgraciar/ingepresupuestos/commit/0432b6a18813ec717c83a5588e3d8e9d4eda921f
