# Proyección económica de presupuesto simple moderno — 2026-12-17

Muestra oficial Navarra 2022, reforma y ampliación del frontón cubierto de Caparroso, descargada en 50049201288. SHA-256 del binario df761d32e9d672b0f8a5f8d6d1bdfce88263ae2bfc52de567dc89b57e06b38d7. Se ejecutó localmente core/proyeccion_presupuesto_simple_moderno.py sobre el original íntegro, sin BC3 como entrada, y se comparó posteriormente la proyección con los registros C/D del BC3.

| Resultado | Valor |
|---|---:|
| Conceptos dentro de la raíz económica, incluida la raíz | 277 |
| Capítulos y subcapítulos | 27 |
| Partidas simples sin descomposición | 249 |
| Relaciones económicas | 276 |
| Cantidades/precios coincidentes con BC3 | 276/276 en cada campo |
| Grupos con orden coincidente con BC3 | 28/28 |
| PEM declarado y recalculado | 382106,37 |
| Diferencia en todos los capítulos y raíz | 0,00 |

Los cinco conceptos fuera de la raíz económica corresponden a la raíz interna y una rama de planificación; no se suman al PEM ni se eliminan del original. Se preserva el dato nativo: tres cantidades de capítulo ausentes se proyectan como uno únicamente en el patrón de cola 1304140400 observado. 28 cantidades y 28 precios de partidas ausentes se proyectan como cero en este ensayo; coinciden con el BC3 y los totales. No se generaliza esta hipótesis ni se altera la fuente. La raíz se selecciona explícitamente. Cuatro pruebas unitarias locales superadas.

Se ha preparado scripts/validar_presupuesto_simple_moderno.py y el flujo de ensayo correspondiente para utilizar la base real de IngePresupuestos en SQLite temporal, verificar importes al reabrir, editar una cantidad y revertir la edición, con el original y un mapa de los códigos conservados. No se ha ejecutado localmente ese ensayo de motor por falta de dependencias. Se configura el pie a cero solo para el ensayo de PEM: no es una interpretación del pie nativo. No crea ACU, mediciones editables ni certificaciones activas. La proyección económica es estrictamente para familia 12/revisión 0 y partidas simples, sin análisis. Se mantienen pendientes la integración de mediciones y textos (tres controles RTF nuevos en esta muestra), el pie económico y la interfaz. No se autoriza importación general ni se modifica main.

## Ensayo económico superado y ampliación al detalle

La ejecución 50115766420 finalizó correctamente en Linux y Windows: PEM 382106,37, modificado 383601,37 y restaurado 382106,37, 27 capítulos y 249 partidas, con todos los importes comprobados.

La nueva proyección core/detalle_presupuesto_simple_moderno.py se ejecutó localmente con el original de Navarra: 306 líneas de medición distribuidas en 167 partidas, sin fórmulas, con todas las dimensiones representables a dos decimales. Los productos de dimensiones y sumas de parciales coinciden exactamente con los 167 subtotales y las cantidades del presupuesto. Se conservan las seis líneas sin dimensiones con parcial cero. Las restantes 82 partidas no tienen detalle nativo y no se generan líneas artificiales. Se ampliaron los controles RTF admitidos con highlight, tx, tqdec, rtlch y ltrch (formato, tabulación y dirección); los 238 textos extensos están asociados a partidas de la raíz y coinciden con los 238 registros T del BC3 tras normalizar espacios exclusivamente para el contraste. Se conserva el texto extraído sin esa normalización y el binario original. Cuatro pruebas unitarias adicionales superadas localmente.

El nuevo ensayo en SQLite incluye el detalle, las especificaciones, la reapertura, los IDs de las mediciones y la edición con rollback de una línea. La ejecución multiplataforma de este ensayo ampliado está pendiente; no se confunde con el ensayo económico anterior superado. No incluye aún el pie económico nativo, certificaciones activas, ACU ni la interfaz general de importación. Main no se modifica.

## Mediciones y textos superados; contraste documental del pie económico

La ejecución [50121708230](https://github.com/jgraciar/ingepresupuestos/actions/runs/50121708230) terminó correctamente en Linux y Windows. Conserva las 306 líneas de 167 partidas y los 238 textos. La edición de una línea de medición produce PEM 391272,33; la reversión recupera 382106,37. Todos los datos persistidos del ensayo se verificaron al reabrir la base.

La ficha oficial de licitación (https://hacienda.navarra.es/sicpportal/mtoAnunciosModalidad.aspx?Cod=220318111839486DFF70) declara 439422,32 sin IVA. Se descargó realmente el PDF de presupuesto (https://hacienda.navarra.es/sicpportal/mtoGeneraDocumento.aspx?DOA=220318111839486DFF70&DOL=2, SHA-256 303f4ba5c3b9ece59dfef8c909078bc2fdc73f7da743bff84e30850c026990e1, 57 páginas) en la ejecución [50122520447](https://github.com/jgraciar/ingepresupuestos/actions/runs/50122520447). La página 57 documenta PEM 382106,37, GG 6% = 22926,38, BI 9% = 34389,57, suma 57315,95 y total 439422,32. La página 2 agrupa GG+BI al 15% = 57315,96, total 439422,33. La diferencia de 0,01 procede del redondeo separado frente al agregado; se conserva como incidencia, no se ajusta ninguna cifra. El resumen detallado coincide con el anuncio de licitación. No se asigna un tipo de IVA inexistente en este resumen.

El nuevo módulo core/pie_documental_moderno.py se ejecutó localmente con la evidencia JSON obtenida de dicho PDF, conciliando todos los campos; cuatro pruebas unitarias adicionales pasaron localmente. El ensayo ampliado descarga el PDF fijado por huella y renderiza las páginas 2 y 57, guarda los porcentajes documentados como rubros independientes, conserva la evidencia asociada al original, comprueba los importes con el motor, modifica el metrado, revierte la edición y reabre la base. Validación automática pendiente. La extracción documental NO equivale a la lectura de porcentajes de la cabecera nativa: esa lectura permanece pendiente. También quedan pendientes el pie con impuestos, los ACU y la integración general. No se publica main.
