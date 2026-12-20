# Mediciones OLE 41000: detalle y fórmulas (20/12/2026)

Se han descargado los originales del artefacto 17241456919 y examinado los
19 archivos .men: diez contenedores OLE con flujo 41000; nueve sin ese flujo
o con contenedor diferente, inventariados sin atribuirles esta estructura.
Las copias de una obra se cuentan por archivo, no como obras independientes.

## Estructura de la variante sin compresión

- Prefijo de tres bytes 01 02 03; máscara de columnas en byte 3
  (1, 3, 7, 11, 15 en las muestras); contador uint32 LE en byte 4.
- Bytes 8–23 a cero en los 298 bloques. No se asigna significado a la reserva.
- Metrado total double LE en byte 24; n marcas de un byte desde byte 32.
- A continuación las columnas presentes, cada una de n doubles LE:
  la máscara identifica las posiciones 0–3. Los campos ausentes y los
  doubles cero se conservan por separado.
- Al final, n comentarios delimitados por NUL, conservados en bytes y
  mostrados mediante CP1252. Se comprueba la longitud y el número de campos.
- Se observan 1.357 marcas cero, 24 G, 48 P y tres E. Las 72 filas G/P
  tienen dimensiones cero. No se les atribuye significado general.
  Las marcas E se contrastan como cambio de fórmula hasta P en un ejemplo
  que contiene tres grupos completos.

## Conciliación

| Resultado | Bloques |
|---|---:|
| Sin compresión, detalle completo y total conciliado | 298 |
| Coinciden redondeo por fila y al final | 283 |
| Solo coincide redondeo por fila | 15 |
| Comprimidos pendientes | 38 |
| Total | 336 |

Se han leído 1.432 filas sin compresión. La regla de conciliación a dos
decimales toma el primer factor tal como está almacenado y usa los ceros de
los factores posteriores como neutros (1). Sin esa regla quedaban cinco
grupos ordinarios sin conciliar. No se sobrescriben los ceros del archivo.
Los 298 totales del bloque coinciden con la relación 20000 a dos decimales
(292 coinciden numéricamente con tolerancia 1e-8, seis por redondeo).
No hay BC3 o PDF independiente en este artefacto: es contraste con la
cantidad de la relación nativa, no validación documental de la obra.

En el bloque de relación 200 de ejemplo.men se han reconstruido tres grupos
de fórmula, con parciales a céntimos de metrado:

| Grupo | Parciales | Suma |
|---|---|---:|
| 1 | 33,00; 106,00; 231,00 | 370,00 |
| 2 | 1.500,00; 900,00; 1.000,00 | 3.400,00 |
| 3 | 266,34; 126,27; 53,27 | 445,88 |
| Total | | 4.215,88 |

El total guardado es 4215.880000000001 (double), y el de relación es 4215.88.
La evaluación de este ejemplo identifica a–d con las cuatro dimensiones y
p con pi. Se admite solo aritmética limitada y se rechazan llamadas,
atributos, nombres ajenos, exponentes fuera del límite y grupos sin cierre.
No se ejecutan expresiones como código ni se declara compatible toda
la sintaxis del formato.

## Alcance y reproducción

`core/mediciones_ole_41000.py` amplía el lector de auditoría existente.
No incorpora código externo ni dependencias nuevas. El lector conserva los
totales anteriores, marca como no contrastado un detalle de variante
desconocida y no activa la importación. Los 38 bloques comprimidos comienzan
por 15cd5b07, distinto del prefijo sin comprimir. Todavía no se ha identificado
un descodificador contrastado; no se interpretan ni se simulan sus datos.

```sh
PYTHONPATH=. python scripts/auditar_lineas_ole_41000.py /ruta/originales --artefacto 17241456919 --salida evidencia.json
PYTHONPATH=. python -m unittest discover -s tests -p test_mediciones_ole_41000.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_auditoria_mediciones_menfis.py -v
```

Ocho pruebas dirigidas locales superadas (cinco nuevas y tres existentes).
Se conserva la evidencia JSON por muestra, huella SHA-256, relación, offset,
tamaño y conciliación. No se ejecutó regresión general, no hay aprobación de
uso editable y no se modifica main. Pendientes: descodificación de los
38 bloques comprimidos, semántica y persistencia de marcas, otras fórmulas,
contraste con documentos independientes y certificaciones.
