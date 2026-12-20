# Muestras y contraste 21/12/2026 (hora peninsular)

Continuación de [muestras-navarra-les-preses-2026-12-20.md](muestras-navarra-les-preses-2026-12-20.md). Originales públicos solo en artefactos temporales de Actions, no en Git ni en main. No es validación global del importador.

## Basque Culinary Center, lotes 1 y 2

Fuentes oficiales [lote 1](https://www.bculinary.com/es/licitaciones/lote-1) (ejecución hasta cota 0, PDF septiembre 2009), [lote 2](https://www.bculinary.com/es/licitaciones/lote-2) (hormigón y albañilería, PDF 25/01/2010). [Ejecución 50694811804](https://github.com/jgraciar/ingepresupuestos/actions/runs/50694811804), éxito, [artefacto 17393268166](https://github.com/jgraciar/ingepresupuestos/actions/runs/50694811804/artifacts/17393268166), 1010536 bytes; caduca 27/12/2026. Fuente exacta y hashes de contenedores en inventario.

| Miembro | Bytes | Cabecera hex | SHA-256 |
| --- | ---: | --- | --- |
| BCClote1CD.bc3 | 105523 | `7e567c534f465420532e412e7c464945` | `3f5fb0a6312e5b66e50e4082100d746329e07489ff4d1318e39e2e84a81367ab` |
| BCCLOTE 2.bc3 | 140888 | `7e567c534f465420532e412e7c464945` | `7d9e698baa7c601db4e0c3a121df435e8f71bbf2a0b59e941dee84e9e28095fc` |
| BCClote1CD.PRESTOOBRA | 314099 | `0a000000a8070000632a0c0003000100` | `c3732b7d9328c811300979b4b6151bea5ad93fa1baf77b59a6e0771d12a3888c` |
| lote1.pdf | 482504 | `255044462d312e360d25e2e3cfd30d0a` | `e908e65c8236e43c84ee626e430015ae29a328eb70795a78b54662cd3b0320e5` |
| BCCLOTE 2.PrestoObra | 369276 | `0a000000a8070000ea2a080039000b00` | `fe449fd0154e59e0654a086269558f32ec12852a915d01116e503d176a2c2c3e` |
| BCCLOTE 2.pzh | 1025392 | `00000000ea2a00000900000004000000` | `dd5f413fe0952db717f2d8f0e233e1704f1a62164216e3aae8a15a938762d8af` |
| lote2.pdf | 262182 | `255044462d312e340d25e2e3cfd30d0a` | `82d5c96f87b95b9c07294481d21ba91eb4077713f38780dc013f88a2755d202c` |

BC3 lote 1: `~V|SOFT S.A.|FIEBDC-3/2002|Presto 8.91||ANSI|`, C 369, D 124, M 197, T 219, E 3. Lote 2: `~V|SOFT S.A.|FIEBDC-3/2002|Presto 10.03||ANSI|`, C 424, D 109, M 282, T 279, E 3, A 31, G 1. Los dos nativos PrestoObra comparten primer entero LE 10 y segundo 1960; lote 2 PZH tiene otra cabecera. Los exportadores BC3 no prueban versión exacta del nativo.

### Contraste económico efectuado

[PDF lote 1](https://www.bculinary.com/public_licitaciones/arquitectura/lote010/4_presupuesto/4_presupuesto.pdf), p.4; [PDF lote 2](https://www.bculinary.com/public_licitaciones/arquitectura/lote020/4_presupuesto/4_presupuesto_lote2.pdf), p.2:

| Campo | Lote 1 | Lote 2 |
| --- | ---: | ---: |
| PEM | 2139239.46 | 4744415.45 |
| GG 13% | 278101.13 | 616774.01 |
| BI 6% | 128354.37 | 284664.93 |
| PEC | 2545694.96 | 5645854.39 |
| IVA 16% histórico | 407311.19 | 903336.70 |
| Total | 2953006.15 | 6549191.09 |

[Ejecución 50695067469](https://github.com/jgraciar/ingepresupuestos/actions/runs/50695067469) éxito, [artefacto de contraste 17394545026](https://github.com/jgraciar/ingepresupuestos/actions/runs/50695067469/artifacts/17394545026). Recupera desde artefacto original con permisos actions:read, compara sin ejecutar originales.
- Raíz BC3 de ambos: `9645006.1##`, precio exactamente PEM PDF. Registros K únicamente decimales/divisa, no parámetros GG/BI/IVA explícitos.
- Valor exacto PEM como double IEEE754 LE, una sola coincidencia en cada binario: L1 PrestoObra offset 153764; L2 PrestoObra offset 175797; L2 PZH offset 35349. Offsets base cero. No generalizar a otros ficheros ni confundir coincidencia de valor con semántica completa del registro.
- No se detectaron los demás importes exactos en las representaciones f64, f32, céntimos int32/int64 ensayadas. No se hallaron tripletas de porcentajes f64, f32, ratios f64/f32 ni confirmación cruzada int32; en L1 aparecen dos candidatos int32 cercanos (190164,190180,190206 y 190202,190180,190206), sin correspondencia en L2. No afirmar que sean campos reales. Próxima acción: analizar límites de registro, valores vecinos, formatos comprimidos/serializados y otras obras con porcentajes diferentes.
- Workflow [contraste-bcc-gg-bi-iva.yml](../.github/workflows/contraste-bcc-gg-bi-iva.yml).

## Tuyper, catálogos de tuberías, nueve parejas

[Fuente del fabricante](https://www.tuyper.es/productos/), [Ejecución 50695222449](https://github.com/jgraciar/ingepresupuestos/actions/runs/50695222449) correcta; [artefacto 17393638722](https://github.com/jgraciar/ingepresupuestos/actions/runs/50695222449/artifacts/17393638722), 1053188 bytes, hasta 27/12/2026. 18 archivos descargados; nueve nativos con cabecera `0c0009003c660000` y nueve BC3 (Presto 22.00, FIEBDC-3/2020, fechas de exportación inequívocas de 2022, Last-Modified HTTP de 09/04/2025). No atribuir fecha de creación nativa a Last-Modified. Todos tienen registros BC3 M; su existencia no prueba certificación, medición ejecutada ni obra real. Son catálogos.

| Archivo Presto | Bytes nativo | Bytes BC3 | C/D/M | SHA-256 nativo | SHA-256 BC3 |
| --- | ---: | ---: | --- | --- | --- |
| PVC SANEAMIENTO COMPACTO COLOR TEJA.Presto | 250699 | 17156 | 48/6/42 | `e5a9913582f6408f9175268c72a3efc9e65f1e01281f09993c4de82482146cbf` | `69c6674849e128b53c68827ef3f34fe1fce1299c2416ae867e951b0168d4ca52` |
| PVC SANEAMIENTO ECOSAN SIN PRESION.Presto | 236565 | 10309 | 24/4/20 | `1e52b38860108899603339d0d76bc0d24c7bc5a98f89701890e85d54f1966253` | `cffd80d8cca04927b21abee9293f2b4532f37299067b671a3cf9a5e25c87d77b` |
| PVC PRESION CON JUNTA ELASTICA.Presto | 246381 | 13453 | 40/2/38 | `738a934158fbd1fd38ddbbb66b985c60a7b5937db48c541ffb1ea7bbc483f07b` | `03a79bf286c0da478bedae0779251251ec8283b1b6a265900808f99e1b237f1f` |
| PVC PRESION ENCOLAR.Presto | 249681 | 14311 | 47/2/45 | `3fcdaba72c049f96c05b00feda290ba928ed31df6ac984625ce8cb3e364d607f` | `0c1c4e1f22804fe3844282e139b5f92cb06be432637326fca64c83b34b18f8e3` |
| PVC BI-ORIENTADO PRESION.Presto | 244950 | 13928 | 36/2/34 | `ba21a144249f8f116de04e8b48785eef0a277b3f3082478127b49cfb03eac294` | `0752c2a15ec0d5bb7032e74237ae074775c0f622c078895b2d09378440cf7401` |
| PE SANEAMIENTO CORRUGADO CONDUSAN.Presto | 239212 | 9791 | 30/4/26 | `4c39a58b912cc105815d3074128a467ac095cc2d3dc38b91eb5479d895ae4022` | `45937ef3813b6019af4f60ebe3c94a9e873b02ab10ba6d1862acd32425a319fc` |
| PE 40 ABASTECIMIENTO Y RIEGO.Presto | 235662 | 7579 | 24/2/22 | `2f60adc2fe178bbaf17aa88bbbd96ce6ae96a4001f63129882fb442a3f754515` | `0cf6e0ed0197c2bc045944d2325592f95471b43b0f92626c785b7a6ae1a51c61` |
| PE 100 ABASTECIMIENTO Y RIEGO.Presto | 265921 | 25007 | 70/2/68 | `ff8d7f5f245b7de9ef83e712eb2f248648c6756be9cdb510b2ee7d29ddb1efbf` | `ced2f3874402527a46698bca28b8d681931458b7a846173a7d96a09098421fb8` |
| PE 100 TUBERIA POLIETILENO GAS.Presto | 226775 | 3089 | 10/2/8 | `c9a353277edad036756df57994bee9cdc2b74125789d36579148443c5626d999` | `3cc059d7a483127803c6f882d39d670b6b3262453a5323d92da11074079c5125` |

## Madrid: enlaces confirmados, descargas denegadas

[Fuente oficial](https://www.madrid.es/portales/munimadrid/es/Inicio/Vivienda-urbanismo-y-obras/Publicaciones/Cuadro-de-Precios-de-los-Proyectos-de-Urbanizacion-y-de-Edificacion/?vgnextchannel=cf6031d3b28fe410VgnVCM1000000b205a0aRCRD&vgnextoid=4527b1a987c0b110VgnVCM1000000b205a0aRCRD) ofrece 13 enlaces de interés, 2009, 2010, 2011, 2016, 2021, 2022, 2023, 2026 (Presto, PrestoObra, PZH, BC3, XLS/XLSX y PDF según año). [Ejecución 50694753279](https://github.com/jgraciar/ingepresupuestos/actions/runs/50694753279): los 13 enlaces devuelven 403; los artefactos contienen únicamente inventario de errores. [Ejecución 50694941681](https://github.com/jgraciar/ingepresupuestos/actions/runs/50694941681): la navegación ordinaria con Chromium también recibe HTTP 403. No se han descargado originales ni se han intentado eludir controles. Si se pueden obtener por navegador convencional del usuario, aportarlos como archivos autorizados; no clasificar como muestras recuperadas.

## Ordizia, rehabilitación energética del parque de bomberos (Gipuzkoa)

[Expediente oficial 2023/21-IE-LI](https://www.contratacion.euskadi.eus/contenidos/anuncio_contratacion/expjaso426350/es_doc/), primera publicación 04/08/2023; presupuesto sin IVA 1002954,43 EUR. La ficha publicaba el ZIP en un elemento a sin href, inicialmente invisible. Primer intento por texto fallido; acceso ordinario correcto al pulsar la pestaña Ficheros y después el anexo visible. No se usaron rutas supuestas ni se eludieron restricciones.
[Ejecución 50695258870](https://github.com/jgraciar/ingepresupuestos/actions/runs/50695258870) exitosa; [artefacto 17394525552](https://github.com/jgraciar/ingepresupuestos/actions/runs/50695258870/artifacts/17394525552), 404114 bytes, hasta 27/12/2026.
- ZIP 406419 bytes, SHA-256 `837445b9aaae081d49c61fc905e078d1b0d6934cc4c509c6cb1b85d85dd9770b`.
- `Aurrekontua pzh eta bc3 formatuan/rev02-BOMB_ORDIZIA_visado2023.07.05.pzh`: 1130894 bytes, SHA-256 `6c8140e4e941954c62229c7b1ca46d1c35fcd15d69c9562b3a2919822fd3125e`, cabecera `00000000363e00000a00000001000000`.
- `Aurrekontua pzh eta bc3 formatuan/rev02-BOMB_ORDIZIA_visado2023.07.bc3`: 394382 bytes, SHA-256 `0de42491c7f143fde598959ca185c50876b0f4c3d96060fcc7f14f486d944d6b`, cabecera `7e567c534f465420532e412e7c464945`, BC3 `~V|SOFT S.A.|FIEBDC-3/2002|Presto 8.8||ANSI|`, registros {"V":1,"K":1,"C":1102,"D":384,"G":7,"A":7,"T":874,"M":350}.
- Exportador 8.8 aunque la licitación es de 2023. No acredita certificaciones reales. Usar la misma navegación por la pestaña Ficheros en otros expedientes públicos de Euskadi, no confundir con enlaces directos inferidos.
- Workflow [muestra-ordizia-presupuesto.yml](../.github/workflows/muestra-ordizia-presupuesto.yml).

**Total de esta pasada: 13 nativos únicos** (2 PrestoObra, 2 PZH y 9 Presto), 12 BC3 emparejados, 2 PDF de contraste; 1 conjunto ternario PZH/PrestoObra/BC3. No se integraron cambios en el importador ni en main. El contraste preliminar aporta datos para su desarrollo progresivo.

## Arquímedes y Menfis; certificaciones

La documentación pública CYPE confirma .dbd/.dat/.idx y copias .dbz; búsqueda de recursos docentes/otros repositorios no produjo nuevos binarios completos. No se detectó código abierto nuevo que pueda importar nativamente los tres formatos. No se completó el objetivo de obra Presto moderna con certificaciones registradas. Mantener prioridad. No convertir estas descargas en prueba de certificaciones simplemente por sus registros M.

