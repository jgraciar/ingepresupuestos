# Descodificación y contraste de mediciones OLE 41000 (20/12/2026)

Esta ampliación sustituye el estado pendiente de los 38 bloques del
[contraste anterior](contraste-lineas-ole-41000-20261220.md), sin alterar sus
resultados históricos. Se han vuelto a leer los originales del artefacto
17241456919: 19 archivos, diez con mediciones OLE 41000. Las copias se
cuentan como archivos, no como obras independientes.

## Compresión

La envoltura observada comienza por 15cd5b07, seguida por 00 04:
modo binario DCL con diccionario de 1 KiB. La secuencia de literales,
referencias y cierre reproduce íntegramente los tamaños declarados.
El lector propio `core/compresion_dcl.py` usa tablas canónicas del formato,
no un descompresor externo. Comprueba límites, referencias, terminación,
tamaño de salida y relleno; el modo de literales codificados no se admite.
El ejecutable histórico del artefacto 17241547770 se inspeccionó
estáticamente, sin ejecutarlo; se identificaron tamaños de diccionario
coherentes con la especificación. No se distribuye el ejecutable.

Referencias del formato: descripción de Ben Rudiak-Gould (2001), declarada
de dominio público, https://gist.github.com/eminence/290d3abf17a46b7b7fc395faaa8f3660;
documentación y vector de prueba en
https://sources.debian.org/src/binutils/2.47.50.20261021-1/zlib/contrib/blast/blast.c
(licencia zlib, https://gnu.googlesource.com/gcc/+/trunk/zlib/contrib/blast/blast.h).
Se utilizan las constantes documentadas del protocolo y un vector público
de ocho bytes; la implementación en Python es propia, sin incorporar código
externo ni dependencias comerciales.

| Resultado | Cantidad |
|---|---:|
| Bloques sin compresión | 298 |
| Bloques comprimidos descodificados | 38 de 38 |
| Bloques con detalle completo | 336 de 336 |
| Filas antes | 1.432 |
| Filas recuperadas adicionales | 2.298 |
| Filas totales | 3.730 |
| Totales de bloque frente a relación, tolerancia 1e-8 | 328 |
| Diferencias adicionales hasta 0,005 | 6 |
| Diferencias adicionales de 0,031 | 2 |
| Relaciones conciliadas al aplicar la precisión candidata de cada cabecera | 336 de 336 |

## Precisión por archivo

Se han recuperado los 17 flujos OLE 50000/GENCAB de la muestra.
La envoltura contiene un campo inicial sin interpretar, tamaño original
1104, marcador y flujo DCL. Los enteros en offsets 968 y 988 valen ambos 2
en ocho archivos con mediciones, y ambos 3 en inge.men e inge1.men.
La semántica individual de esos dos campos sigue pendiente.

Un mismo detalle (SHA-256 con prefijo 6367c503adb5fd2febe0) figura en varias
copias: suma sin redondear 91,265750; suma por fila a dos decimales 91,30;
suma a tres decimales 91,269. El total guardado en el bloque es
91,29999999999998; las relaciones de las dos copias con ajuste 3 contienen
91,26900000000005. La regla de redondeo por fila con el ajuste candidato
reconcilia también las discrepancias restantes. No se altera el detalle ni
se sobrescribe el total original.

## Campos económicos candidatos

Los 17 flujos presentan estos valores en seis doubles consecutivos
(1008 a 1048). Los siguientes tres offsets son hipótesis con respaldo
documental funcional, todavía no contractual:

| Offset en datos descodificados | Fracción almacenada | Interpretación candidata |
|---:|---:|---|
| 1016 | 0,13 | Gastos generales |
| 1024 | 0,06 | Beneficio industrial |
| 1048 | 0,16 | IVA histórico |

El manual histórico asociado al artefacto 17241547770 (SHA-256
1b0eae8b1c4cc5d70cdc3d365ec68875eadbb6eee8e27a860edb963bf8891cac)
muestra en la página impresa 49 (página PDF 53) el orden CI, GG, BI,
baja, retención, IVA y en la página impresa 46 (PDF 50) ajustes de
precisión. Otro ejemplo del mismo manual presenta GG 13 %, BI 6 %, IVA
16 %. No corresponde necesariamente a ninguna de las obras de la muestra,
y no constituye validación económica independiente por obra. No se
atribuye significado definitivo a los offsets restantes; se conservan
los valores originales. No se autoriza aplicar automáticamente las tasas
ni inferir el IVA actual de un contrato a partir de estos ejemplos.

## Pruebas y alcance

`core/cabecera_ole_50000.py` y la ampliación de la auditoría conservan
huellas de los flujos y de sus datos descodificados, valores originales
y contraste por precisión. El registro reproducible está en
[evidencia JSON](evidencia-compresion-ole-41000-20261220.json).

```sh
PYTHONPATH=. python scripts/auditar_lineas_ole_41000.py /ruta/originales --artefacto 17241456919 --salida evidencia.json
PYTHONPATH=. python -m unittest discover -s tests -p test_compresion_dcl.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_mediciones_ole_41000.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_auditoria_mediciones_menfis.py -v
```

Doce pruebas dirigidas locales superadas. Se conserva el carácter de
auditoría: no se activa la importación editable ni se ejecuta regresión
general. Pendientes: persistencia editable, contraste con certificaciones
registradas y documentos independientes por obra, semántica individual de
los campos de precisión y económicos, otras revisiones y modos.
