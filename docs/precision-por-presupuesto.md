# Bloqueo de cierre: precisión económica por presupuesto

## Estado

Pendiente. Impide certificar la interoperabilidad económica general, tanto BC3 como SQLite. El desarrollo de exportación puede continuar en rama independiente, pero no se dará por finalizado ni se publicará como interoperabilidad íntegra antes de resolver este bloqueo.

El núcleo mantiene los decimales como configuración global. El importador BC3 lee DS y DSP de ~K, pero avisa cuando DS difiere de la configuración activa; no adapta automáticamente la precisión del nuevo presupuesto. El intercambio SQLite rechaza perfiles incompatibles cuando el archivo declara metadatos de precisión. El caso real de Landaben necesita tres decimales de medición; la configuración global de dos decimales produce una desviación.

## Requisitos

- Persistir el perfil económico de cada proyecto, incluidos decimales de importes, mediciones, líneas de medición, cantidades de ACU por naturaleza y precisiones diferenciadas de FIEBDC cuando proceda.
- Leer los campos aplicables del registro ~K según versión y distinguir metadatos explícitos, valores por defecto de la especificación y datos ausentes o ambiguos. No deducir una precisión económica por la mera apariencia de las cifras.
- Asignar automáticamente el perfil del archivo al proyecto importado sin cambiar la configuración de otros proyectos. La configuración global será el valor inicial de proyectos nuevos, no un sustituto de su perfil persistido.
- Revisar cálculos, descompuestos, mediciones, recálculos, informes PDF/XLSX/ODS/DOCX/ODT, comparativos, certificaciones, escenarios financieros y exportación/importación SQLite y BC3. Los históricos conservarán su propia precisión.
- Mantener compatibilidad con bases anteriores mediante migración explícita que preserve los resultados de partida; no inventar precisión histórica.
- No retirar las comprobaciones conservadoras actuales hasta demostrar aislamiento entre proyectos de distinta precisión, también en operaciones concurrentes.

## Criterios de aceptación

1. Importación de Landaben con DS=3 sin intervención sobre los ajustes globales y PEM de 5.959.081,44 EUR.
2. Proyectos de dos y tres decimales abiertos simultáneamente; importar, recalcular, editar y exportar uno no altera el otro.
3. Persistencia tras reiniciar, exportación y reimportación nativa, y BC3 de ida y vuelta con comparación estructural y económica.
4. Pruebas específicas de perfiles ausentes, incompatibles, precisión límite, diferentes naturalezas de recursos y redondeos por línea; después regresión Linux y Windows con Calc.
5. Contraste de importes con fuentes reales y mantenimiento de los bloqueos ante casos no representables.

No confundir la exportación de un subconjunto BC3 ya probado con la resolución de este requisito transversal.
