# Fuentes alternativas: 20 de diciembre de 2026

Objetivo: ampliar muestras públicas nativas y contrastes BC3/PDF, sin publicar archivos binarios originales en Git. No constituye validación general de importadores ni prueba de certificaciones registradas.

## Descarga verificada en GitHub Actions

- Workflow: [.github/workflows/muestras-fuentes-alternativas.yml](../.github/workflows/muestras-fuentes-alternativas.yml).
- [Ejecución 50602518918](https://github.com/jgraciar/ingepresupuestos/actions/runs/50602518918), job 156140466148, éxito; 9 descargas válidas, 2 intentos agotados por timeout.
- [Artefacto fuentes-alternativas-presto](https://github.com/jgraciar/ingepresupuestos/actions/runs/50602518918/artifacts/17355459505), 53.161.290 bytes, caduca el 27/12/2026; contiene originales comprimidos y `inventario-presto.json`, `conversores-metadatos.json`.

| Muestra | Miembro nativo | Tamaño nativo (bytes) | BC3 ~V (exportador) | ~C / ~D / ~M |
|---|---|---:|---|---|
| Travesía de Urroz, anuncio de 2025 | TravesiaUrroz.pzh | 144727 | Presto 8.7, FIEBDC-3/2002 | 175 / 78 / 70 |
| Fagor Multimedia Perspectives, catálogo 2026 | fagor-mp.Presto | 437437 | Presto 22.02, 26/02/2026 | 515 / 96 / 0 |
| Belgicast, catálogo | belgicast.Presto | 15811909 | Presto 24.04, 26/10/2026 | 937 / 93 / 0 |
| TROX, catálogo | trox.Presto | 22269778 | Presto 24.04, 03/02/2026 | 16691 / 224 / 0 |

Fuentes: [Navarra, anexo documental](https://hacienda.navarra.es/sicpportal/mtoGeneraDocumentoAclaracion.aspx?ADA=250604125207ABAD349B&ADL=0&ADLDOC=1) (documentos 1, 2, 3), [Fagor](https://www.acae.es/catalogos/fagor-mp/fagor-mp.zip), [BC3 Fagor](https://www.acae.es/catalogos/fagor-mp/fiebdc-fagor-mp.zip). Las URL exactas de Belgicast, TROX y candidatos fallidos están en el inventario y en el workflow. Las fechas BC3 son de exportación, no fechas de publicación de versión por fabricante.

El encabezado de los nativos Fagor y HSAA comienza por `0c000900`, y Belgicast y TROX por `0c000b00`: muestras de dos grupos de encabezado binario. No inferir revisión exacta del formato por el nombre comercial del exportador sin decodificar.

## Expediente CSAPG OB 2024/08, reforma integral BQ HSAA

[Anuncio licitación](https://contractaciopublica.cat/es/detall-publicacio/ea54d0f0-9d88-4cdc-a1e8-d1ed01276f09/300090622), presupuesto de contrato sin IVA 1.155.031,55 EUR (dos lotes), y [ejecución](https://contractaciopublica.cat/es/detall-publicacio/ea54d0f0-9d88-4cdc-a1e8-d1ed01276f09/300567821), publicación 23/09/2025: modificación objetiva por desviaciones de mediciones por 39.150,78 EUR sin IVA. La fase de ejecución ofrece PDF de formalización de modificación, no un archivo nativo con certificaciones registrado verificado. 

Descargas directas realizadas a través de los botones del portal, inspeccionados los ZIP y firmas:
- `04c CSAPG 2024_08 PPT_Annex 3.zip`: 1648596 bytes, SHA-256 `b88eaaac7d5386515624acccf7866fae54f3fe276574b21ddf6197ae1765c34d`; miembro `04c CSAPG 2024_08 PPT_Annex 3.Presto`, 3340455 bytes, SHA-256 `59393eaff03d32fc79d6157afd727970a28bbd4aa8dd750b4a0f0e8295669d29`; encabezado `0c0009002e090000ba3e0d001400390000000b000000`.
- `04b CSAPG 2024_08 PPT_Annex 2.zip`: 116144 bytes, SHA-256 `097b5760ddd57f628c052fe31b22e27a8f20b0e70eb4597bb865dbeaed71fc47`; miembro `04b CSAPG 2024_08 PPT_Annex 2.bc3`, 486953 bytes, SHA-256 `b58261007f392a6465c7829ab04c1c3d41418949b48f143e5dfa02be8ba839a4`. Cabecera `~V|RIB Spain|FIEBDC-3/2020\\11012024|Presto 22.03||ANSI||2||||`; 1467 registros C, 490 D, 429 M, 1334 T, 123 L, 17 X, 2 G, 2 F, uno V y uno K. 
- `04a CSAPG 2024_08 PPT_Annex 1.pdf`: 51173473 bytes, 1489 páginas, SHA-256 `46f8cf41d36159952e3e1c0edf6d80b352fbe4214ca2cee76c4afd7f500de010`.
- `06 CSAPG 2024_08 M1_Lot 1_Addenda modificació contractual_signat.pdf`: 802948 bytes, 2 páginas, SHA-256 `cf36d2fc189844b5bfed340dc43395a2ca48ceb602c1c24f750f2ddee38e8628`; PDF no ofreció texto en extracción simple.
- Workflow de recuperación temporal: [.github/workflows/muestra-hsaa-presto.yml](../.github/workflows/muestra-hsaa-presto.yml). Descargas de esta sesión comprobadas localmente; comprobar por separado el éxito de la ejecución del workflow.

## Otras fuentes localizadas y límites

- Proyecto de subestación ferroviaria de Kabiezes (2026) y corrección de presupuesto del miniestadio Anoeta (2024): documentos mencionan ZIP Presto + BC3; URL candidata agotó el timeout, no recuperados.
- [Planhopper](https://www.planhopper.com/conversor-pzh) y [BIMELSA](https://bimelsa.com/conversor-de-presupuestos/): conversión de PZH anunciada; inspección preliminar no acredita licencia compatible del conversor ni lectura de .Presto moderno. No copiar código, no remitir originales a servicios de terceros.

## Prioridad para el análisis

1. Leer binarios Belgicast/TROX (exportador 24.04) y HSAA/Fagor (22.03/22.02), contrastar jerarquía, conceptos, descompuestos, unidades, mediciones y precios con BC3.
2. El expediente HSAA aporta mediciones reales de presupuesto y PDF de contraste, además de modificación contractual; no etiquetar la muestra como certificación registrada sin decodificar realmente registros de certificación con valores.
3. Los catálogos no son presupuestos ejecutados; registros M inexistentes en sus BC3. Mantener la búsqueda de .Presto de obra ejecutada con certificaciones efectivas, y muestras CYPE/Arquímedes y Menfis.
4. Preservar el diagnóstico en esta rama; no modificar main ni incorporar binarios de terceros a Git.
