# Fase 7 — muestra Navarra 2022, 20/12/2026

Artefacto 17357321582. Original de 288730 bytes, SHA-256 `df761d32e9d672b0f8a5f8d6d1bdfce88263ae2bfc52de567dc89b57e06b38d7`. Intercambio BC3 de 133269 bytes, SHA-256 `e9c5d2f08bb61e86c14f4b507c48d04f561b87f5bca5e790c993e28c243e18aa`. Cabecera binaria `0c0000009a050000303c0c0025002200`. BC3 FIEBDC-3/2016, raíz 382106,37 EUR; registro K con campo de porcentajes `0`, sin corroboración independiente de los porcentajes nativos.

## Registros económicos

Identificadores internos con sufijos siguientes, dos apariciones por identificador: definición textual y registro de valor. En este último, tras identificador ASCII, aparece `00 02 01 05 05 08 00` y un double IEEE 754 little-endian de ocho bytes. Desplazamientos absolutos desde cero:

| Sufijo | Definición | Valor (offset) | Valor leído |
|---|---:|---:|---:|
| 0020140 (GG) | 272620 | 285244 | 6 |
| 0020141 (BI) | 272725 | 285302 | 9 |
| 0020142 (IVA ejecución) | 272832 | 285360 | 0 |
| 0020143 (IVA general) | 272963 | 285418 | 0 |

La definición de IVA ejecución contiene ó como byte F3, compatible con CP1252. Se han decodificado los cuatro valores directamente con `struct.unpack_from('<d', datos, offset)`. No invertir GG y BI para ajustarlos a porcentajes habituales. No asumir que IVA cero equivale a exención ni que estos valores se aplican a certificaciones. Falta documento económico emitido y contraste entre revisiones; no se modifica todavía el importador.

## Otras muestras del artefacto

Dos originales PZH sin precios de 89728 y 27990 bytes, cabecera `00000000334100000a000000`; PDF de aclaración firmado el 11/09/2025, sin importes. Otro PZH de vivienda de 1056693 bytes, cabecera `00000000144100000b000000`, sin BC3/PDF en el artefacto. Se han comprobado tamaños, huellas y cabeceras; no se han descomprimido sus estructuras internas. No hay certificado emitido en este artefacto. Sin regresión general ni cambios en main.
