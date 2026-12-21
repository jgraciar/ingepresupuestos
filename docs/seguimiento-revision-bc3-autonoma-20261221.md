# Revisión autónoma BC3 histórica — 21/12/2026

Código validado: `a360cd50a23c923579c2319f8d1d627e3d95e7ca` en `candidato-integracion-nativa`.

## Resultado
Ciclo completo de mediciones para la variante histórica ANSI Presto 8.8/FIEBDC-3/2002 contrastada, sin disponer del PZH: importación, edición, exportación, importación de la revisión como proyecto independiente y aplicación de la revisión en el mismo proyecto.

Muestra OB-3:
- BC3 sin cambios: 394.382 bytes, SHA-256 `0de42491c7f143fde598959ca185c50876b0f4c3d96060fcc7f14f486d944d6b`, idéntico al original.
- BC3 al aumentar una unidad de la línea marcada: 394.442 bytes, SHA-256 `575d403d283e5ddc6a6c2c7e719bd1b47bff55d9697e8d4527b76b490e7569ef`, idéntico a la revisión obtenida anteriormente desde el PZH; PEM de 842.818,85 € a 842.854,83 €.
- Reimportación autónoma: 350 planillas, 1.255 líneas, 47 marcas de subtotal; nueva exportación idéntica a la revisión. Se conservan las descomposiciones originales, incluidos los 41 ACU archivados; solo cambia una descomposición jerárquica de capítulo a partida y los correspondientes importes C.
- Aplicación sobre otro proyecto con la misma fuente: una planilla y una fila modificadas, manteniendo los IDs y la fuente de origen. Se conserva la revisión al reexportar.
- Pruebas sintéticas: aplicación y reversión de la revisión; confirmación, huella obsoleta, archivo ajeno, rollback después del fallo, protección de ACU y precios, archivo no sobrescrito.

## Implementación
- Importación registra una huella determinista del estado inicial económico (proyecto, jerarquía, precios, ACU, recursos asociados, auxiliares, textos, archivos de ACU, pie y otras mediciones); excluye los metrados protegidos y preferencias visuales/sello de modificación. La revisión rechaza cambios económicos externos a las mediciones. Se contrasta la jerarquía y el PEM real con el BC3 reescrito.
- Exportación explícita: `exportar_presupuesto_bc3(..., revision_mediciones_historicas=True)`.
- Aplicación en sitio: `aplicar_revision_bc3_historica(..., sha256_actual=..., confirmar=True)`. Se reconstruye el archivo desde la plantilla y las mediciones antes de aplicar; se exige igualdad byte a byte al reexportar. Se usa una transacción y una huella de la revisión actual.
- CLI: `PYTHONPATH=. python scripts/planillas_bc3_historicas.py BASE.db huella ID_PROYECTO`; también `exportar ID_PROYECTO REVISION.bc3 --confirmar` y `aplicar ID_PROYECTO REVISION.bc3 --sha256-actual HUELLA --confirmar`.
- Proyectos de la versión anterior sin huella inicial: no se presupone que su estado sea el original. Deben partir de una nueva importación del BC3 original para exportar mediante esta modalidad. No se modifican automáticamente.
- Las ediciones permitidas son dimensiones y comentarios representables en el dialecto, con las restricciones de la revisión histórica. No se exportan cambios de ACU, precios, estructura, pie ni altas/bajas/cambios de marca. El BC3 no es una copia completa de todos los datos de planificación/ejecución del programa. La salida requiere crear un archivo nuevo sin sobrescribir (enlace duro en el directorio de destino). No se publican las muestras.

## Pruebas
137 pruebas dirigidas BC3/PZH/OLE: 127 superadas, 10 omitidas por ausencia de muestras originales. Las cinco pruebas de planilla histórica se volvieron a ejecutar tras el ajuste final de validación de precios jerárquicos, todas correctas. Sin regresión general ni validación Qt. Entorno local sin Werkzeug: sustituto que rechaza las operaciones de autenticación; ninguna se ejercitó.

Pendiente: activar los análisis de precios descompuestos archivados que puedan conciliarse con la semántica histórica, exportar cambios de ACU cuando se pueda demostrar equivalencia, traslado selectivo y edición Qt.
