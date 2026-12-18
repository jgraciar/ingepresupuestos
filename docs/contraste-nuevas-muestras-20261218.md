# Nuevas muestras: contraste local del 18 de diciembre de 2026

Base del ensayo: 3a17bfdad1ef007ef1f790643f8996f856e4c68e.
Se descargaron efectivamente los artefactos 17193525454, 17192599155 y
17193266763. El segundo duplica la pareja del aparcamiento. Sin originales,
ejecutables, macros, metadatos personales ni código de terceros en GitHub.

## Lectura histórica

| Muestra | SHA-256 | Conceptos indexados | Relaciones | Mediciones presupuestarias | Líneas de tabla de certificación | Textos recuperados |
|---|---|---:|---:|---:|---:|---:|
| Cubierta Navarra 2025 | eb824c18a863e5e795e061d91aac74874c357cc4797c6c7e597b3cf65c3698cf | 118 | 141 | 64 | 1 | 68 |
| Seguridad y salud Navarra 2025 | ce951340c494458e13bd5b0812a493ac6834c11deac217a402004f731020c9fa | 68 | 47 | Pendientes | 0 | 34 |
| Vivienda Navarra 2026 | 1229e54647a49a882f34f8cf95aabdb8459d4b6ab68d55d69ee1774f64b06bac | 181 | Pendientes | Pendientes | 10 | 89 |

El lector ampliado de auditoría de textos comprueba índice de 17 bytes,
longitud del registro y longitud del contenido, y corrobora la tabla
siguiente mediante el descriptor de offset 298. Se verifican tipos 1
(texto plano) y 2 (RTF). Cuando la longitud almacenada difiere de la
longitud declarada, los cuatro primeros bytes identifican esta última y
el decodificador LZHUF existente recupera exactamente el contenido.
Se recuperaron 191 textos (23 comprimidos). No se relajan las condiciones
de la ruta de importación histórica: la ampliación es explícita y de
solo lectura. No se asignan identidades por coincidencia de texto.

Las dos muestras de Navarra 2025 tienen jerarquía sin colisiones ni
ciclos. La de seguridad y salud contiene 22 conceptos sin relaciones.
Las mediciones de seguridad y salud (22 registros indexados, cinco con
primer byte 1) y vivienda (225, doce con primer byte 1) requieren
interpretar ese indicador antes de importarlas. La vivienda además
contiene una variante de etiqueta de relación no interpretada.
La línea certificada de cubierta pertenece a fase 1; las 10 de vivienda,
a fase 3, solo dos con dimensiones recuperadas. Esto no acredita una
certificación emitida, importes históricos, ni documentos independientes.
No se crean periodos activos.

## Obra moderna 12/11: aparcamiento Montalbán

Original: SHA-256 05918b45eef21778693dcd539ead2bd0e4377843dfdc40acfe9340d62182bb91.
BC3: 7075160af206c1c665b2b3032185a7ae4274c8a7a8968fcda42b273e7a685862.

- 1668 conceptos nativos y 1649 BC3; los 1649 códigos tienen correspondencia.
  De ellos 1647 tienen precio de índice 0 y coinciden a dos decimales; dos
  no tienen ese valor nativo. 19 conceptos solo nativos.
- Precio declarado del concepto raíz: 9.100.053,41 EUR en ambas fuentes.
  Todavía no es un recálculo del PEM por jerarquía.
- 3711 relaciones nativas, 3702 relaciones BC3: todas las parejas del BC3
  tienen correspondencia como multiconjunto, nueve ocurrencias de relaciones adicionales
  en origen. Quince registros con etiqueta 5/2 y 15 con 5/3; no se
  atribuye significado económico sin contraste.
- 7172 registros de medición nativos, 622 grupos en BC3; 672 anexos RTF
  nativos y 672 registros de texto BC3. Pendiente correspondencia línea a
  línea y distinción de registros auxiliares.
- 783 fechas y 686 relaciones de fase clase 1, ninguna clase 2: no hay
  evidencia positiva de certificaciones pobladas por este método.
- Pie nativo: GG, BI e IVA ausentes del lector nominal; BC3 declara ceros.
  No se sustituye ausencia por cero.

## CYP de primera generación

Muestra de curso, contenedor de 7370 bytes, SHA-256
98609986f394eaba2c12d7c4321a47702b5d3c91bd92c9051c7d93de91264899.
Descompresión gzip de 54944 bytes: versión 1, cadenas de un byte
con longitud u32, cinco componentes, tres de base. Se conservan
los componentes de base compatibles sin extraer nombres de archivo.
El IDX v4 tiene 42 registros (35 conceptos), 8758 bytes DAT cubiertos
sin huecos ni solapamientos, cero bloques libres. Tras sus bloques
libres existen 33 bytes de metadatos: marcador u32 1, longitud u16
de cadena, cadena y 22 bytes de significado aún no contrastado.
El nuevo lector auditar_cyp_v1 conserva esa cola opaca, exige su
estructura y cobertura del índice completo. El grafo existente
recupera 35 conceptos y 34 relaciones; la reconstrucción económica
aún falla por registro truncado y el lector de cabeceras previo
rechaza los 35. No se habilita el importador general.

## Otros formatos

El paquete 17193266763 contiene una base paramétrica BC3 y una biblioteca
con ejecutable de terceros: no se incorpora ni se ejecuta. También
contiene un archivo de macros .men y una copia de seguridad idéntica
(SHA-256 91e50fe9ea814a8a94de4eb693544739b7d3b2b8f759a8681b0ea7491a5b1b45),
579584 bytes con firma Standard Jet DB. Es una muestra de contenedor,
no una obra de presupuesto identificada; no acredita importabilidad.
Los .db encontrados son miniaturas OLE. Buscar una obra .men y un
BC3/PDF de contraste, y estudiar el esquema con un lector abierto
sin reutilizar macros ni binarios.

## Pruebas y reanudación

Superadas localmente 27 pruebas de lectura CYP, tres de la ampliación
de textos PZH y una de contraste PZH anterior (unittest), y ejecutadas
las lecturas sobre los cinco originales. No se efectuó una nueva
regresión general. Pendientes: interpretar indicadores de medición
y relación, proyección económica por partida/medición de la nueva
obra 12/11 y contraste de su pie; adaptar cabeceras económicas de CYP
v1, verificar los datos certificados con sus documentos y conseguir
una obra .men. Mantener main intacta.
