# Fase 7 — presupuestos adicionales, 20/12/2026

Continuidad de `0432b6a18813ec717c83a5588e3d8e9d4eda921f`. Inventario
de 2.072 artefactos de GitHub (21 páginas, mayoría de validaciones
reiteradas); descarga adicional de 19 artefactos previamente disponibles,
incluidos archivos de ejemplo, catálogos y obras. No se publican los
originales ni se ejecutan instaladores. Las copias idénticas se deduplican
por SHA-256 cuando son archivos individuales; las bases DBD necesitan sus
componentes asociados aunque uno coincida con otra revisión.

## Menfis, artefacto 17241456919

19 ficheros .men anunciados; 18 binarios distintos (las dos copias
menfis7 coinciden por SHA-256). 17 OLE (lector xlrd, dependencia ya
declarada por el proyecto) y uno Jet/Access. No se intenta leer Jet
mediante OLE ni se declara compatible.

Se identifican los flujos 30000 (conceptos, ancho 148), i30000 (índice de
código, ancho 20), c30000 (cabecera), 20000 (relaciones, ancho 100) y
c20000 (cabecera). Los IDs son posiciones físicas de base 1; el primer
entero de los registros vivos es distinto de cero. Los registros libres
se enlazan mediante el entero de offset 4 desde la cabecera; se valida
la cobertura exacta de todos ellos sin reutilizarlos como conceptos.

| Concepto | Recuento |
|---|---:|
| Conceptos vigentes | 3236 |
| Relaciones vigentes | 5252 |
| Conceptos libres | 322 |
| Relaciones libres | 990 |
| Relaciones con referencia negativa a base paramétrica ($) | 23 |
| Capítulos con suma a céntimos coincidente | 338 |
| Capítulos con suma a céntimos diferente | 4 |
| Capítulos con variantes paramétricas no instanciadas | 3 |

Todos los conceptos activos concilian con el índice; todas las relaciones
enlazan IDs existentes. Las positivas deben coincidir con el código hijo;
las negativas apuntan al ID absoluto de un concepto con código terminado
en $ y conservan el código de la variante expandida como identidad separada.
No se ejecutan scripts ni se materializan variantes. Los offsets 124
(concepto) y 44 (relación) son compatibles con precio y cantidad en el
contraste de capítulos. Se preserva la clase sin convertirla en naturaleza BC3.
Las 17 raíces coinciden con la suma de sus hijos inmediatos bajo esa hipótesis;
por ejemplo ejemplo.men = 687.342,87 y oferta.men = 107.054,56 (moneda no
corroborada). Las diferencias de ana/obra se mantienen; no se ajustan
precios por coeficientes sin contrastar.

## Arquímedes/CYPE, artefactos 17213498320, 17193266763, 17244025091,
17240902989, 17240203396, 17241122454

31 bases (6 CYP comprimidas y 25 DBD directas): 25 índices pasan el lector
estricto, cinco fallan inicialmente por un bloque libre que empieza
exactamente en EOF y se recuperan **solo en auditoría**; una base está
incompleta (CDLM 5 carece de IDX). Total de registros activos en las
30 bases estructuralmente leídas: 134.336, incluye catálogos, revisiones y
obras; no son todos partidas de presupuesto.

| Base recuperada | Registros activos | Capacidad anotada después de EOF |
|---|---:|---:|
| EMOP2023 | 30354 | 2116594 |
| DR1_exemple | 355 | 97 |
| BDD- OUVRAGES -SDP | 923 | 766 |
| Projet de toilettes | 45 | 64292 |
| BDD-MO (dossier élève) | 17 | 119 |

Después de excluir únicamente la anotación de capacidad final de una
copia de trabajo *en memoria*, el validador original confirma que todos
los registros activos y bloques libres reales cubren el DAT íntegro,
sin huecos ni solapamientos. Se conserva el dato de la reserva. No se
habilita el lector estricto para aceptar archivos truncados ni se modifica
ningún índice original. En 15 DBZ se inventariaron 32 copias; 27 se leen
directamente, cuatro concilian con reserva final, una necesita descriptor
con identidad corroborada (nombre discrepante Projet de toiletts).

### Certificación v6

Artefacto 17240203396, Logements 11 et 12, DBZ corregido. La cabecera
DG_DATCERTIF versión 6 no está aceptada en los lectores normalizados
v4/v5 existentes. Cabecera 36 bytes, número de acumulados en offset 32,
registros de 46 bytes tipo 3. IVA en offset 1, acumulado en offset 9,
fecha en offset 25 (decimal empaquetado con año desde 1900).
La cola de referencia incluye cuatro bytes de fecha al final. Se
verifican todos los límites y fechas y se conservan los campos opacos.

| Copia | Certificación | Fecha | IVA % | Periodo EUR | Acumulado EUR |
|---|---:|---|---:|---:|---:|
| 00 | — | — | — | — | — |
| 01 | 1 | 2020-10-30 | 20 | 2654,39 | 2654,39 |
| 02 | 2 | 2020-11-30 | 20 | 15855,58 | 18509,97 |
| 03 | 3 | 2020-12-31 | 20 | 7635,11 | 26145,08 |

Coinciden las tres filas (fechas, IVA, periodos y acumulados) del CSV
de contraste del mismo artefacto, también los prefijos de cada copia.
Es un ejercicio formativo de situación de trabajos, no una certificación
administrativa firmada. Aún no se han reconstruido las partidas/importes
por línea de cada certificación v6 ni el historial editable.

## Presto Montalbán (artefacto 17193525454)

Familia 12, revisión 11, 1668 conceptos y 3711 relaciones con referencias
completas. La raíz tiene 16 capítulos cuyo cálculo cierra en 9.100.053,41
EUR, importe idéntico al primer precio de la raíz en BC3. 1649 conceptos
coinciden con el BC3 por código, unidad y resumen: 1639 también en fecha y
10 con fecha ausente en ambos; 19 solo nativos. La clase coincide con
naturaleza BC3 en los 1649 emparejados. Siete resúmenes BC3 contienen LF
interno en un archivo con separadores CRLF; el lector de contraste
distingue ambos para no confundirlos con un corte de registro.
783 registros de fecha y 686 relaciones por fase, todas clase 1 (648 fase
1, 28 fase 3 y 10 fase 4). No se consideran certificaciones por su mera
presencia. No se atribuyen GG/BI/IVA ausentes.

## Otras descargas e inventario

- Sakana (16695521124): BC3 de SISPRE, raíz PREEJEMAT##, PEM declarado
  1.675.118,06; 536 conceptos, 265 descomposiciones y 226 registros M.
  No hay formato nativo en su ZIP de presupuesto. No se presume conciliación
  monetaria completa.
- Los ejemplos portugueses de los artefactos 17214501499, 17214485054,
  17213552842, 17213043899 y 17214450603 incluyen manuales, planos y un XLS;
  los ZIP incompletos no se consideran muestras nativas. La descarga de
  catálogos brasileños sí contiene cinco CYP. Fator K.cyp es un CYP v1
  con 42 registros.
- Adjuntos RIB (17355934450) y manifest Les Preses (17356563343) contienen
  solo inventarios. La evidencia Alicante (17317900490) contiene informes
  generados, no un presupuesto nativo nuevo.
- La fuente Menfis 2018 contiene además BC3 de intercambio y un catálogo
  AOPJA con DLL paramétrica; nunca se ejecuta la DLL.

## Reproducción

`PYTHONPATH=. python scripts/auditar_muestras_adicionales.py CARPETA ... --artefacto-csv ARTEFACTO.zip`

El JSON contiene SHA-256 y resultados por base, incluidos los componentes
de las DBD, los registros de certificación y las discrepancias. Pruebas
dirigidas: nueve nuevas de reservas, resumen v6, Menfis y BC3 multilinea;
más cuatro existentes del auditor de patrones, todas superadas. Además,
61 casos PZH dirigidos (53 superados, ocho omitidos por fixtures externos). No se
ejecuta regresión global ni se cambia main. Siguiente: reconstruir
mediciones de certificación v6 por partida a partir de las diferencias
de copias y continuar con Menfis Jet y variantes paramétricas.

Código y pruebas dirigidas en candidato-integracion-nativa, commit fbd4f1894e6033534b6d25184d2658de8b8fab22:
https://github.com/jgraciar/ingepresupuestos/commit/fbd4f1894e6033534b6d25184d2658de8b8fab22
