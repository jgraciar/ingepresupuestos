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
