# Textos extensos de formatos modernos — 2026-12-17

Contraste sobre los dos binarios completos del catálogo Madrid 2026. Se compararon los anexos por código y contenido byte a byte; los 17475 bloques coinciden en ambas variantes. Se ejecutó la descompresión LZHUF sobre el conjunto completo de bloques de la familia 10 (cada uno idéntico al correspondiente de familia 12).

| Magnitud | Cada variante |
|---|---:|
| Registros de concepto con anexo | 17475 |
| Anexos con código presente en los registros T del BC3 | 17475 |
| Bytes comprimidos, incluidas cabeceras | 9140134 |
| Longitud descomprimida total | 15559986 |
| Longitud máxima descomprimida por registro | 6404 |
| Bloques descomprimidos con cabecera RTF | 17475 |
| Errores de longitud, truncamiento o relleno | 0 |

Cada anexo empieza por un entero sin signo de 32 bits little-endian con la longitud descomprimida, seguido de un flujo LZHUF. Se reutiliza `core/lzhuf_v8.py` en `core/textos_modernos.py`, sin introducir un descompresor nuevo. La comprobación de todos los bloques se realizó localmente con una copia del algoritmo existente. Se conservan los bytes RTF, con su codificación, controles y formato. No se ejecutan objetos RTF ni se sustituyen textos desconocidos. El lector rechaza bloques no contrastados y limita la salida acumulada a 128 MiB.

No se ha comprobado todavía la equivalencia del texto plano de los 17475 RTF con los registros T de referencia; se ha contrastado la correspondencia por código, no el contenido textual normalizado. Queda pendiente integrar una extracción de texto segura y comprobarla, además de las mediciones y certificaciones de obras independientes. No se añade el catálogo original al repositorio ni se modifica main.

## Contraste del contenido textual

Se ejecutó localmente el nuevo extractor `core/rtf_texto_moderno.py` sobre los 17475 RTF recuperados del binario completo de familia 10, comparándolos por código con los 17475 registros T del BC3 ANSI (CP1252). Los bloques comprimidos de familia 12 coinciden byte a byte con los ya comprobados. Resultado:

| Comparación | Registros |
|---|---:|
| Igualdad exacta tras quitar únicamente saltos de línea finales | 17444 |
| Igualdad tras normalizar espacios en blanco para el contraste | 31 |
| Diferencias de contenido tras dicha normalización | 0 |
| Errores de extracción | 0 |

Se admitió un único NUL al final del documento, observado en 70 anexos. El extractor conserva saltos de párrafo y tabulaciones y no aplica la normalización de espacios de la comparación al resultado editable. Admite el subconjunto de controles observado, CP1252, escapes hexadecimales y Unicode UTF-16; ignora destinos de formato conocidos y no ejecuta contenido. Rechaza objetos binarios y controles no interpretados en el cuerpo. Doce comprobaciones locales de extracción y rechazo superadas. Se conserva el RTF original como referencia; la integración en el presupuesto editable y las pruebas sobre otras obras siguen pendientes.
