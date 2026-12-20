# Seguimiento de fuentes alternativas — 20/12/2026

Continuación de [muestras-fuentes-alternativas-2026-12-20.md](muestras-fuentes-alternativas-2026-12-20.md). No validar importadores hasta completar lectura de muestras.

## HSAA: originales recuperados en Actions

[Ejecución 50602941064](https://github.com/jgraciar/ingepresupuestos/actions/runs/50602941064) completada correctamente. Los cuatro archivos coinciden byte a byte por SHA-256 con descargas locales de referencia. [Artefacto 17356766674](https://github.com/jgraciar/ingepresupuestos/actions/runs/50602941064/artifacts/17356766674), 51.396.824 bytes, hasta 27/12/2026. Contiene Presto 22.03, BC3, proyecto completo PDF y modificación contractual PDF.

## Inspección real de documentos RIB

- [Ejemplo de certificaciones y seguimiento](https://www.rib-software.com/pdf/es/ejemplo-certificaciones-seguimiento.pdf), 05/04/2021: ejemplo documentado con 16 fases planificadas, de las que 10 están certificadas; casos de certificaciones mediante líneas existentes, desdobladas, independientes y con estados del presupuesto. No es una certificación administrativa real ni se dispone de su nativo en esta comprobación.
- [Mejoras Presto 21](https://www.rib-software.com/pdf/es/mejoras-presto-21.pdf), p. 10: anuncian la descarga del proyecto «Ejemplo de comparación de ofertas y seguimiento» vinculado a las notas técnicas. La web actual ofrece documentos PDF sin enlace visible a la obra.
- [Certificación y seguimiento](https://www.rib-software.com/pdf/es/certificacion-y-seguimiento.pdf): referencia de cantidades, fases, estados y valor ganado.
- [Ejecución 50603402679](https://github.com/jgraciar/ingepresupuestos/actions/runs/50603402679) correcta: 12 PDF descargados e inspeccionados con PyMuPDF (adjuntos globales, anotaciones de archivo y enlaces). Cero adjuntos nativos, y tres enlaces genéricos sin archivos de obras. [Inventario, artefacto 17355934450](https://github.com/jgraciar/ingepresupuestos/actions/runs/50603402679/artifacts/17355934450).
- El [manual de Presto 26](https://www.rib-software.com/pdf/es/manual-presto-completo.pdf), apartado estructura de directorios, confirma ejemplos instalados en «Sample projects». Instalador restringido al área de clientes; no intentar eludir acceso. Solicitud legítima de archivos de ejemplo o demo al fabricante/distribuidor es vía alternativa.

## Menfis

- [Nota oficial ADIF](https://contrataciondelestado.es/wps/wcm/connect/PLACE_es/Site/area/docAccCmpnt?DocumentIdParam=82dec6e5-30d2-40fa-8de0-be51a04d41eb&cmpntname=GetDocumentsById&source=library&srv=cmpnt) anuncia originales en `https://oan.adif.es/index.php/s/aSWhD56UqfLRKUf`. Actions: hostname no resolvió; portal de contratación devolvió HTML «Request Rejected» en vez de PDF. No recuperado. Web de búsqueda sí permitió leer la nota.
- [Banco AOPJA](https://www.juntadeandalucia.es/organismos/aopja/areas/transferencia-difusion/documentacion-tecnica/paginas/banco-precios.html): anuncia MEN/MEZ y BC3, pero actualmente solo ofrece ZIP BC3 y lector; se descargó [BBDD_parametrica_AOPJA_BC3_1.zip](https://www.juntadeandalucia.es/sites/default/files/inline-files/2025/02/BBDD_parametrica_AOPJA_BC3_1.zip), 946985 bytes, SHA-256 96cd0c47965ccda9e52e81228d9cf9e5571e1c6d7a5c7c8e085edca089b0f9b8. Miembros: OCT2020PARAWEB.bc3 (208970 bytes, SHA-256 798fadde145aae654920765045bf71d5495f1f96e0e1ef159fec5a2f7659c507), DLL paramétrica y leeme.txt. Cabecera BC3: FIEBDC-3/2007, Menfis 8.2.119, ámbito general 2020 y provincias andaluzas. No ejecutar DLL ni clasificar como nativo MEN. [Ejecución 50603500174](https://github.com/jgraciar/ingepresupuestos/actions/runs/50603500174), [artefacto 17357126047](https://github.com/jgraciar/ingepresupuestos/actions/runs/50603500174/artifacts/17357126047).
- [Manual Menfis 6](https://ayuda9.ingra.es/ingra.docs/Menfis6.%20Manual.pdf), pp. 101–105, documenta obra.men, obra1.men y obra2.men y certificaciones a origen. En la distribución libre 5.6 descargada el 18/12 se recuperó obra.men pero no obra1.men/obra2.men; no inferir que el archivo antiguo contiene las fases documentadas en la edición 6.
- [Ejemplos públicos Ingrid](https://ingra.es/ini.apo.htm) incluyen ejemplos de Menfis convertidos a Ingrid; no acreditado que distribuyan los nativos MEN. Evitar confundir los formatos.

## Código de contraste

- [JonatanGhub/presto-mcp-server (antes NeoNexAI)](https://github.com/JonatanGhub/presto-mcp-server), licencia MIT publicada; automatización COM de Presto de escritorio en Windows y lector BC3. Referencia para campos de Conceptos, precios por estructura, consultas de tablas y autodiagnóstico, no lector binario autónomo. Las pruebas COM declaradas se hacen con un objeto simulado; verificar contra Presto real antes de adoptar. Uso posible: generar de manera reproducible CSV de certificaciones y campos para comparación con el lector nativo si se dispone de instalación autorizada.
- [ogorhc/BC3](https://github.com/ogorhc/BC3), licencia MIT publicada; parser TypeScript FIEBDC-3 (2002–2020 según README). Referencia independiente para comparación de BC3. No importa .Presto, .MEN ni bases nativas CYPE. No se ha incorporado código en el proyecto; analizar el código y probar contra muestras antes de decidir.
- No se recuperó una nueva obra nativa moderna certificada ni nuevos originales de Arquímedes en esta pasada. Mantener prioridad de certificaciones nativas efectivas, evitando repetir descargas de manuales ya inventariados.

Sin modificaciones en main ni originales añadidos al historial Git.
