# Fase 7A.5 — núcleo de escritura BC3

Trabajo candidato basado en desarrollo-principal-integrado, no afecta main. Recuperación selectiva desde exportacion-bc3: serializador económico y asignador de códigos. Se mantienen los módulos de persistencia y el lector actual, salvo dos convenciones de naturaleza/porcentaje exclusivamente para productores identificados como IngePresupuestos.

- Generación de registros V, K, C, T, D, M con divisa, precisión declarada, mediciones, descomposición, porcentajes y pie simple (GG/BI/IVA); el precio de raíz es PEM, no total con impuestos.
- Validación de árbol, relaciones, precios, duplicados, ciclos y precisión; escritura atómica y rechazo de números, texto o dimensiones no representables. Sin modificación silenciosa del archivo previo ante un error de validación.
- Los redondeos mixtos expresados mediante ROUND son rechazados por defecto hasta disponer de persistencia editable por línea; la modalidad explícita genera expresiones y conserva dimensiones en el archivo, pero no se garantiza la edición reversible al reimportarlo. No se modifica la rama experimental existente.
- Pruebas recuperadas y ampliadas: relectura, cálculos, pies, precisión K/D/M, códigos, naturalezas, porcentajes, errores y protección del archivo original. Las ocho pruebas locales que no requieren Werkzeug pasaron (incluidos diez subcasos de errores de estructura y seis casos de dimensiones no válidas). Las dos pruebas de _Calculo requieren la dependencia de base de datos ausente en el entorno local; se ejecutarán en CI de tres plataformas. No declarar su resultado antes de comprobar CI.
- Pendiente para cierre de 7A.5: adaptar el modelo SQLite y la interfaz Qt, persistencia de códigos originales y precisión por proyecto, ida y vuelta de presupuestos reales, tratamiento explícito de pérdida en planillas de acero, factores adicionales y redondeos mixtos. No se afirma que la exportación de proyectos SQLite esté ya disponible. No se incluyen certificaciones históricas en el subconjunto BC3 generado.

Rama temporal de validación: fase7a-exportacion-bc3. Integrar en desarrollo-principal-integrado después de la validación específica y la regresión del núcleo, sin cancelar la regresión de referencia ya iniciada. No fusionar masivamente exportacion-bc3 o candidatos nativos.

## Resultado de la validación específica

La ejecución [50663753698](https://github.com/jgraciar/ingepresupuestos/actions/runs/50663753698) del commit `0381ea515d26ff401a6677f19c35930867a3ea79` ha superado las 10 pruebas en Ubuntu 22.04, Windows y macOS. Se activa la regresión general y el contraste documental en esta rama temporal, sin cancelar los trabajos del candidato financiero. La integración definitiva en la rama principal de desarrollo sigue pendiente hasta comprobar ambos resultados.
