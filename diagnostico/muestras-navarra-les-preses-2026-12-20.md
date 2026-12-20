# Muestras públicas Navarra y Les Preses — 20/12/2026

Continuación de [muestras-seguimiento-fuentes-2026-12-20.md](muestras-seguimiento-fuentes-2026-12-20.md). Se descargan originales solo a artefactos temporales; no se incorporan binarios al historial Git ni se valida el importador en general.

## Navarra: descarga confirmada
- [Ejecución 50604142174](https://github.com/jgraciar/ingepresupuestos/actions/runs/50604142174), job 156145538320, éxito. [Artefacto 17357321582](https://github.com/jgraciar/ingepresupuestos/actions/runs/50604142174/artifacts/17357321582), 461970 bytes, hasta 27/12/2026.
- Workflow: [.github/workflows/muestras-navarra-catalunya-20261220.yml](../.github/workflows/muestras-navarra-catalunya-20261220.yml).
- [Cubierta, aclaraciones 11/09/2025](https://hacienda.navarra.es/sicpportal/mtoAclaraciones.aspx?id=2509100916066899F0C5), ZIP 31188 bytes; dos PZH sin precios, más PDF aclaratorio separado.
- [Rehabilitación dos viviendas, 09/01/2026](https://hacienda.navarra.es/sicpportal/mtoAclaraciones.aspx?id=2512292313171142F9BB), ZIP 179520 bytes, vivienda 1 equivalente a vivienda 2 según anuncio. No tomar publicación reciente como prueba de revisión de formato.
- [Modificado, aclaraciones del 21/03/2022](https://hacienda.navarra.es/sicpportal/mtoAclaraciones.aspx?id=220318111839486DFF70), ZIP nativo 121601 bytes y ZIP BC3 37088 bytes. BC3: `~V|RIB Spain|FIEBDC-3/2016|Presto 18.01||ANSI||2||||`; C 277, D 28, M 221, T 238, un V/L/K y 2 X. No se acredita certificación registrada por existir mediciones o por titularse modificado.

| Miembro | Bytes | Cabecera hex | SHA-256 |
| --- | ---: | --- | --- |
| cubierAbajita (sin precios).pzh | 89728 | 00000000334100000a00000001000000 | eb824c18a863e5e795e061d91aac74874c357cc4797c6c7e597b3cf65c3698cf |
| S y ScubiertAbajita (sin precios).pzh | 27990 | 00000000334100000a00000002000000 | ce951340c494458e13bd5b0812a493ac6834c11deac217a402004f731020c9fa |
| 706 VIVIENDA 1.pzh | 1056693 | 00000000144100000b00000034000000 | 1229e54647a49a882f34f8cf95aabdb8459d4b6ab68d55d69ee1774f64b06bac |
| 2106_PRESUP-PROYECTO-modificado.Presto | 288730 | 0c0000009a050000303c0c0025002200 | df761d32e9d672b0f8a5f8d6d1bdfce88263ae2bfc52de567dc89b57e06b38d7 |
| 2106_PRESUP-PROYECTO-modificado.bc3 | 133269 | 7e567c52494220537061696e7c464945 | e9c5d2f08bb61e86c14f4b507c48d04f561b87f5bca5e790c993e28c243e18aa |

## Curtidores: archivo único en dos contenedores
[Anuncio de 31/12/2025](https://hacienda.navarra.es/sicpportal/mtoAclaraciones.aspx?id=251219121234D44343EC). [Ejecución 50604386847](https://github.com/jgraciar/ingepresupuestos/actions/runs/50604386847), éxito; [artefacto 17356774178](https://github.com/jgraciar/ingepresupuestos/actions/runs/50604386847/artifacts/17356774178), 178674 bytes, hasta 27/12/2026.
- ADL=0: contenedor RAR5 (86000 bytes), aunque nombre publicado .zip, SHA-256 61d490dbb477eb45483bc88e1e2bd47851226c11b710b4b5de23fbd4471a03db.
- ADL=1: ZIP (111070 bytes), SHA-256 663093180563c705f844a79ae639430a16ea94530adccd810e486b90af6ac4c2.
- Ambos contienen exactamente `3358_F1_Curtidores.pzh`, 793366 bytes, SHA-256 72f0c50c3f68e7de33453a106cd56784c9eb2a7ba9eb7df6dfe058db789ce095; cabecera 000000008d4100000000000018000000. Deduplicar por hash del miembro en lugar del archivo comprimido. No se ha identificado versión comercial ni certificaciones efectivas.
- Workflow: [.github/workflows/muestra-curtidores-20261220.yml](../.github/workflows/muestra-curtidores-20261220.yml).

## Les Preses (Girona), descarga recuperada
Expediente X2024000965, ampliación de vestuarios de Bosc de Tosca, 452416,37 EUR sin IVA. [Publicación oficial de licitación](https://contractaciopublica.cat/ca/detall-publicacio/7c143053-a04c-439b-aa34-8c2fc264f5a7/300365982). La primera navegación, publicación 300390168, era de formalización y no tenía los anexos del proyecto (job 156145538132, fallo por timeout). Acceso corregido pulsando la pestaña Anunci de licitació; [ejecución 50604452976](https://github.com/jgraciar/ingepresupuestos/actions/runs/50604452976) éxito y [artefacto 17356543687](https://github.com/jgraciar/ingepresupuestos/actions/runs/50604452976/artifacts/17356543687), 6873624 bytes, hasta 27/12/2026.
- ZIP original 359662 bytes, SHA-256 7f6d0c74cd54aada9e2194931e59c233544d1d6f95e85f638b3a7913e4517877.
- PZH `3165_amid_modificats_03.pzh`, 457513 bytes, SHA-256 3c854292b5bc43ea6624d40523b32cd1e6ed124ccc290439d71b516d189d68fc, cabecera 000000003c4000000900000004000000.
- BC3 `3165_amid_modificats_03.bc3`, 173591 bytes, SHA-256 023af60d9582a43b74f6699416ced3ee420482c7103c30bde246ae8487172766, cabecera `~V|SOFT S.A.|FIEBDC-3/2002|Presto 8.8||ANSI|`, C 481, D 162, M 220, T 440, un V/K.
- Excel `3165_amid_modificats_03.xlsx`, 227849 bytes, SHA-256 0a0ecf5d44b3645cfecb7191f4ad354e4d4e846b50fa44a8d2ce526d1ebde3b9.
- Proyecto escrito PDF, 6950376 bytes, SHA-256 052e1bc7ab86e455d0bffb5db264a27986bac43586e4ef3c15997639037cd7b6.
- Workflow: [.github/workflows/muestra-les-preses-licitacion-20261220.yml](../.github/workflows/muestra-les-preses-licitacion-20261220.yml).
- Muestra de comparación cuádruple PZH/BC3/XLSX/PDF. Aunque publicada en 2025, el exportador BC3 es Presto 8.8; no inferir nativo moderno. No acredita certificaciones efectivas.

Total: seis nativos únicos, cinco PZH y un .Presto, dos BC3 emparejados, un Excel y dos PDF (proyecto y aclaración).

## Fuentes adicionales
- [Aena VLC-89/2025](https://contratacion.aena.es/contratacion/principal?idexp=9631155281&portal=infoexp&tipoexp=400), cambio torres de iluminación N3 y N4, anuncia enlace al presupuesto Presto; no recuperado el documento binario en esta sesión.
- EPREMASA, OBRA.2025.01, obra de Hinojosa del Duque, Lucena y Pozoblanco: pliego exige archivo Presto por lote, pero listados secundarios muestran PDF y no nativos. No computar como descarga.
- CYPE [Arquímedes edición IVE](https://info.cype.com/es/producto/arquimedes-edicion-ive/): la versión básica precisa licencia y ser usuario BDC IVE; especifica que no incluye certificaciones ni comparativos. No es vía directa para crear una muestra certificada. La edición visualizador puede ayudar a contrastar una muestra genuina, sin eludir restricciones.
- Continúa pendiente una obra nativa moderna que contenga registros reales de fases y cantidades certificadas, y nuevas muestras de Menfis y CYPE/Arquímedes.

## Prioridad de contraste
1. El proyecto modificado 18.01 y su BC3 aportan un ejemplo emparejado de cabecera `0c000000`, distinto de las recientes `0c000900`, `0c000b00`. Confirmar interpretación a partir de registros, no por el año de publicación.
2. Inspeccionar PZH de los tres grupos de cabecera y contrastar mediciones, capítulos, descompuestos y unidades; cubierta sin precios es especialmente útil para comprobar ausencia de precios frente a cero.
3. No declarar certificaciones, GG/BI ni éxito de importación sin lectura efectiva; integrar solo el inventario en rama de diagnóstico y reutilizar artefactos en rama de desarrollo correspondiente.
