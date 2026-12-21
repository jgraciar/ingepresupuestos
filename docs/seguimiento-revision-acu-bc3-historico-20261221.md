# Revisión conjunta de ACU y mediciones BC3 históricas — 21/12/2026

Código validado: `a55d5b7797a196075dcbe2bc720993db7cca4a98` en `candidato-integracion-nativa`.

## Resultado
Ciclo completo de los valores representables de ACU históricos sin PZH: edición en el motor, exportación, importación de la revisión como proyecto independiente y aplicación en el mismo proyecto. Se mantienen los identificadores, las marcas de medición, los archivos de origen y los ACU no conciliados.

Muestra OB-3:
- Exportación sin cambios idéntica byte a byte al BC3 original.
- Cambios simultáneos de rendimiento y precio de un recurso ordinario, tasa de otro porcentaje (20% → 21%) y dimensión de una línea marcada. PU de las partidas editadas: 38,81 € y 826,33 €. PEM de 842.818,85 € a 842.978,07 €.
- BC3 revisado de 394.448 bytes. Conserva la descomposición y el precio declarado del único ACU archivado (277,00 €), las 350 planillas y 1.255 líneas. Importa de nuevo 348 ACU editables y 1 archivado; el PEM vuelve a ser 842.978,07 €. Segunda exportación idéntica a la revisión.
- Aplicación sobre otro proyecto con la misma fuente: 2 ACU/2 líneas de ACU y 1 planilla modificados, fuente intacta, mismo PEM y reexportación idéntica.
- Prueba sintética: rendimiento, precio, tasa y medición editados; PU 4,27 → 7,58 €, PEM 13,54 → 27,74 €. Aplicación, reversión y nueva aplicación con los mismos IDs; rechazo de huella obsoleta/archivo alterado y rollback íntegro. Otra prueba demuestra precio común consistente en dos ACU y bloqueo cuando también interviene en un análisis archivado.

## Implementación y límites
- Exportación explícita: `exportar_presupuesto_bc3(..., revision_acu_historicos=True)`. Se recalculan C de recursos y partidas activas, D de rendimientos y relaciones porcentuales, y C/D/M de la jerarquía y mediciones. Los registros ajenos a la modificación permanecen byte a byte. Se conserva el dialecto y la plantilla histórica, no se presenta como conversión moderna.
- Una normalización estricta de los valores de cantidad/precio/PU de los ACU con traza permite verificar el resto del estado contra la huella registrada al importar. Los proyectos previamente importados con la modalidad de ACU históricos y esa huella son compatibles. No se admiten altas, bajas, reordenamientos, desperdicios, cambio de código, texto, naturaleza, estructura o pie.
- Rendimientos ordinarios representables a tres decimales; precio/tasa a dos decimales y tasa/100 a tres. Precio o tasa de un mismo código C debe ser común a todas sus ocurrencias. Si su cambio afectara a un ACU archivado o una dependencia ajena, se rechaza; no se crean códigos alternativos en el fichero. Se exige que el motor haya recalculado los PU, y que la nueva lectura autónoma reproduzca cada parcial.
- Aplicación en sitio: `aplicar_revision_acu_bc3_historica(..., sha256_actual=..., confirmar=True)`. Se verifica la huella actual, se aplican los valores y mediciones en una sola transacción, y se exige igualdad byte a byte al reexportar; una discrepancia revierte la aplicación. La fuente original y su traza permanecen intactas.
- CLI: `PYTHONPATH=. python scripts/planillas_bc3_historicas.py BASE.db huella-acu ID_PROYECTO`; `exportar-acu ID_PROYECTO REVISION.bc3 --confirmar`; `aplicar-acu ID_PROYECTO REVISION.bc3 --sha256-actual HUELLA --confirmar`. La modalidad independiente de mediciones sigue rechazando ACU editados. Se requiere destino nuevo sin sobrescribir.
- No se publican las muestras originales.

## Pruebas
143 pruebas dirigidas BC3/PZH/OLE: 133 correctas, 10 omitidas por ausencia de muestras. Después se añadía la cuarta prueba específica (precio común y dependencia archivada) y se repetían las cuatro de revisión ACU: todas correctas. Total de pruebas distintas verificadas: 134 correctas y 10 omitidas. Sin regresión general ni validación Qt. Entorno local sin Werkzeug: sustituto que falla si se utiliza autenticación; no ejercitada.

Pendiente: edición Qt, traslado selectivo seguro, cambios estructurales y división de códigos para expresar precios distintos en usos independientes, ampliar el análisis archivado solo con evidencia documental adicional.
