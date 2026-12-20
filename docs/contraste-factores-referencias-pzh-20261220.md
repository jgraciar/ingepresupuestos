# Fase 7 — relaciones, factores y referencias PZH, 20/12/2026

Continuidad del commit 43ae026bb4485adee379a9588dfb68be2f5e1878. Los originales son los ya descargados en los artefactos 17356543687 (Les Preses) y 17356774178 (Curtidores). Se trabaja exclusivamente en la rama candidato-integracion-nativa, sin cambiar main ni lanzar regresión general.

## Les Preses: campo 13 y porcentajes del descompuesto

SHA-256 PZH 3c854292b5bc (prefijo; completo en evidencia de la sesión anterior) y BC3 023af60d9582a43b74f6699416ced3ee420482c7103c30bde246ae8487172766. El campo 13 (ocho bytes IEEE 754 little-endian) se lee en modo auditoría. En los 74 registros presentes coincide exactamente con el factor BC3 1,015. Se conserva su presencia/ausencia separadamente de la hipótesis de factor neutro 1. No se habilita el importador estricto hasta portar la semántica y persistencia de factores, porcentajes y redondeos.

Las 742 relaciones de los 162 grupos D BC3 se identifican unívocamente por pares completos:
- 709: factor y cantidad coinciden.
- 31: auxiliar porcentual %NAAA. BC3 codifica cantidad 0,015 (tasa 1,5 %); PZH, la base precedente dividida por 100. La base, calculada siguiendo el orden del BC3 y sumando los parciales monetarios redondeados a céntimos, concilia con el campo 14 a cuatro decimales en las 31 apariciones. Ejemplo EF912A86: 0,05 × 20,28 + 0,5 × 23,61, parciales 1,01 y 11,81, base 12,82, campo nativo 0,1282. En EG415A99 la base incluye también dos materiales porque preceden al porcentaje: no se presupone que sea siempre la mano de obra. No se reemplaza el orden nativo por el externo durante la importación.
- 2: PF42-65HE/A01-FEPH y PF42-65HE/A0F-000R: cantidad nativa 0,0875 frente a 0,088 BC3; hipótesis de redondeo de intercambio a tres decimales declarada explícitamente en el ensayo. Se conservan ambas cifras.
- 0 relaciones pendientes de explicación bajo las reglas de contraste anteriores. No implica identidad económica universal de los formatos.

Mediciones: 549 líneas, 182 grupos; 179 concilian con redondeo de cada parcial a dos decimales, otros tres con redondeo al final (17,976→17,98; 209,9565→209,96; 96,6702→96,67). Se registran como estado separado, no se elige silenciosamente el método que convenga para importar. Los 40 capítulos cierran a céntimos, incluido el PEM 380.181,82 €.

## Les Preses: discrepancia Excel

La hoja Full1 del XLSX acompañante (SHA-256 0a0ecf5d44b3645cfecb7191f4ad354e4d4e846b50fa44a8d2ce526d1ebde3b9) contiene las 25 relaciones inmediatas de la raíz, todas identificadas de forma unívoca. Las sumas reproducen por separado el total declarado en cada formato:

| Código | PZH | XLSX | Diferencia PZH − XLSX |
|---|---:|---:|---:|
| 02.00.00.0000 | 1897,25 | 1897,21 | 0,04 |
| 03.00.00.0000 | 32441,90 | 32440,83 | 1,07 |
| 04.00.00.0000 | 48611,39 | 48610,56 | 0,83 |
| 05.00.00.0000 | 38655,87 | 38654,13 | 1,74 |
| 06.00.00.0000 | 32937,81 | 32937,78 | 0,03 |
| 07.00.00.0000 | 14382,66 | 14382,54 | 0,12 |
| 08.00.00.0000 | 2205,77 | 2205,72 | 0,05 |
| 10.00.00.0000 | 55677,66 | 55676,22 | 1,44 |
| 18.00.00.0000 | 2785,19 | 2785,20 | -0,01 |
| Total de los 25 hijos | 380181,82 | 380176,51 | 5,31 |

Las otras 16 relaciones coinciden. El Excel mantiene precisión interna no visible. Ejemplo 03.01.01.0002: K86 = SUM(J84:J85) da 68,646, con formato de muestra 2 decimales; M86 = ROUND(L86*K86,2), precio 250,00 €, total 17.161,50 €. El PZH guarda 68,65, produciendo 17.162,50 €, diferencia 1,00 €. Se explica la diferencia agregada por los nueve capítulos y se confirma el mecanismo de precisión en ejemplos concretos. No se sustituye el PEM nativo por la exportación ni se afirma comprobación línea a línea de todas las fórmulas Excel.

## Curtidores: lectura y referencias a mediciones

El lector de auditoría admite las marcas 8 (18 registros, bytes 01 00) y 21 (6 registros, byte 04 terminal); se conservan opacas sin asignarles consecuencias económicas. Los tres índices corroboran los 366 registros. El índice de hijo es de 13 bytes y el campo hijo del registro y del índice compuesto de 15. Se verifica el prefijo en el índice corto, pero nunca se recorta la identidad completa para resolverla.

Se recuperan las 70 mediciones. Seis tienen campo 5, referencia con sintaxis `=<padre de 13 bytes><hijo de hasta 15 bytes>`. Se conserva la expresión en bytes y se resuelve en auditoría solo cuando la pareja de origen es única y su grupo de mediciones concilia por sí mismo; no se toman cantidades de relaciones no corroboradas ni se aceptan ciclos. Los factores dimensionales, deducciones y referencias encadenadas concilian a dos decimales:

| Grupo destino | Cantidad nativa y calculada |
|---|---:|
| 1.6/AYT.OC.04 | 168,00 |
| 1.7/MU90GR010 | 116,25 |
| 1.7/MU90GR020 | 7,20 |
| 1.7/MU90GR030 | 26,60 |
| 1.7/MU90GR100 | 1743,75 |

58/59 grupos concilian con la identidad única y las cantidades originales. 12/14 capítulos cierran; dos incompletos:
- 1.5.1: hijo completo `MKR-M2-01     0` sin concepto de igual código en el índice de conceptos. Candidato de prefijo `MKR-M2-01`, 3 × 37,25 = 111,75, exactamente la diferencia 19.298,99 − 19.187,24. Evidencia interna favorable, pero no se normaliza automáticamente sin conocer el significado del sufijo.
- 1.7: MU90GR080 sin cantidad de presupuesto; se conserva ausencia, no cero, aunque el subtotal conocido coincide (2.313,71 €).
- Se conservan los dos registros de certificación previamente localizados; falta certificación emitida, no se crean periodos activos.

## Reproducción y pruebas

```sh
PYTHONPATH=. python scripts/auditar_muestras_presto.py les_preses.pzh curtidores.pzh
PYTHONPATH=. python scripts/contrastar_factor_pzh.py les_preses.pzh les_preses.bc3 --decimales-cantidad-bc3 3
PYTHONPATH=. python scripts/contrastar_resumen_xlsx_pzh.py les_preses.pzh les_preses.xlsx --raiz 3165_EXE_MOD --hoja Full1
```

49 pruebas dirigidas locales superadas (38 previas seleccionadas más 11 nuevas). Se reanalizaron los once originales PZH/Presto; no se ejecutó regresión general. Pruebas independientes de corrupción de referencias, discrepancias de factor, ciclos, ausencias, truncamiento de claves y reconciliación separada XLSX/PZH. Los lectores estrictos y el importador editable siguen rechazando estas variantes hasta incorporar sus reglas y persistencia con pruebas específicas.

Siguiente: trasladar factor y referencias al modelo editable conservando procedencia; verificar cómo discrimina el redondeo por línea o al final según cada grupo; módulo de cálculo de porcentajes y orden de descompuestos; semántica del sufijo de Curtidores y campo 98 del pie PZH; conciliación documental de certificación.
