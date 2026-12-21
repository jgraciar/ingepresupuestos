# Conciliación de precios declarados BC3 (2026-12-21)

Código probado y publicado en `candidato-integracion-nativa`: b47c84081a2be3334756150d82039d48cdbe13b2.
Base: 8a4b5681b34d23b45adfc832b8076dbb887a03d3.
Continuación de `seguimiento-muestras-nuevas-20261221.md`. Evidencias por SHA-256 en `evidencia-precios-declarados-bc3-20261221.json`. No se publican los originales.

## Política de importación

La modalidad predeterminada recalcula según los análisis. La modalidad explícita `declarados` conserva el precio unitario declarado (redondeado a dos decimales) y comprueba cada partida, capítulo y PEM. No acepta una jerarquía o importe que no concilie; no cambia automáticamente la precisión global. Conserva los análisis utilizables que cuadran. Si no cuadran o no son utilizables, guarda el precio directo, archiva el análisis original, el motivo y los precios, y conserva el BC3 original íntegro con su huella. No agrega recursos ficticios. El cuadro de materiales de estas partidas no puede considerarse completo. Ambas modalidades se guardan en una única transacción: si falla la comprobación o el archivo de procedencia, se revierte la importación.

## Contraste real

| Muestra | PEM declarado | PEM persistido | Diferencia | Análisis archivados |
|---|---:|---:|---:|---:|
| OB-1 | 2.139.239,46 | 2.139.239,46 | 0,00 | 20 |
| OB-2 | 4.744.415,45 | 4.744.415,45 | 0,00 | 33 |
| OB-3 | 842.818,85 | 842.818,85 | 0,00 | 41 |

Las tres obras conservan 632 análisis activos y archivan 94: 49 discrepancias de precio y 45 desgloses no utilizables. Los nueve catálogos restantes también cierran al céntimo sin archivar análisis. En los doce casos se verifican importes tras persistir y se recupera el archivo BC3 idéntico al original. Tres bibliotecas se importaron por su vía específica, con 87.059 conceptos y 38.039 análisis persistidos en conjunto; no implica contraste monetario de todos esos análisis.

## Pruebas y alcance

- 11 pruebas nuevas de conciliación, redondeo, jerarquía, renumeración, recuperación del original, corrupción, edición y reversión: aprobadas.
- 17 comprobaciones del importador BC3 anterior: aprobadas utilizando una base aislada inicializada, pues no estaba la base semilla original; una comprobación opcional omitida por falta de su muestra.
- 4 comprobaciones de equivalencia nativa/BC3: aprobadas, incluidas 336 planillas originales.
- 15 archivos BC3 reales reimportados. No se ejecutó regresión general. La autenticación no se probó; el entorno carece de su dependencia y solo se sustituyeron las funciones de autenticación por funciones que fallan si se invocan.
- El diálogo de importación contempla la elección explícita de política y advierte del alcance del cuadro de materiales. Código compilado; queda pendiente la ejecución gráfica real con Qt.
- Pendientes: traslado del archivo de procedencia mediante importación/exportación de proyectos SQLite, visualización y gestión de los análisis archivados, contraste de informes, resolución de la variante de relaciones PZH pendiente y demás lectores nativos. No se declara cerrada la importación nativa ni se cambia la rama principal.
