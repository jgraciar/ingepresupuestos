# Seguimiento: revisión histórica BC3 de mediciones PZH — 21/12/2026

Código validado: `c5d06186aee77b3b7a0744774055fb809e10fdd5` (rama `candidato-integracion-nativa`).

## Evidencia reproducida
- Muestra OB-3, pareja PZH/BC3 original contrastada. SHA-256 del BC3: `0de42491c7f143fde598959ca185c50876b0f4c3d96060fcc7f14f486d944d6b`. No se publican los archivos de origen.
- Formato histórico FIEBDC-3/2002: 350 registros de mediciones, 1.255 líneas, 47 marcas de subtotal.
- Sin cambios, el archivo exportado coincide byte a byte con el BC3 original; PEM 842.818,85 €.
- Edición de una dimensión de una línea con marca de subtotal y del comentario de una línea ordinaria: PEM 842.854,83 €, mismas 350 planillas, 1.255 líneas y 47 marcas. Se conservan las descomposiciones de precios originales.
- Aplicación en otro proyecto preparado desde la misma pareja PZH/BC3: 2 planillas y 2 filas modificadas; se mantienen identificadores, procedencia y ausencias de dimensiones. Segunda exportación idéntica en bytes a la revisión. Persistencia comprobada al reabrir SQLite; integrity_check=ok.
- Importación por el lector BC3 general con política de precios declarados: mismo PEM y 384 filas jerárquicas; este lector aún no conserva toda la semántica especial de las planillas. La aplicación especializada sí la mantiene.

## Implementación y límites
- Exportación optativa de revisión de mediciones conservando la plantilla, el dialecto y los registros originales ajenos a la modificación; no se presenta como conversión general al formato de 2024 ni como exportación PZH nativa.
- Validación de fuentes, estructura, precios y ACU; no admite cambios de ACU, precios, jerarquía, alta/baja de líneas o modificación de marcas. Rechaza dimensiones que no puedan expresarse con dos decimales y comentarios no representables (máximo 64 bytes CP1252, sin separadores reservados).
- La reimportación especializada exige una base preparada desde la misma pareja, confirmación y SHA-256 de la revisión actual; aplica las modificaciones en una transacción y compara la nueva exportación antes de aceptar. La escritura a disco crea un archivo nuevo sin sobrescribir (archivo temporal y enlace duro).
- API: `exportar_presupuesto_bc3(..., revision_mediciones_pzh=True)`. La exportación ordinaria mantiene sus restricciones para proyectos PZH.
- CLI: `PYTHONPATH=. python scripts/revision_pzh_bc3.py PROYECTO.db PROYECTO_ID` consulta huella; añadir `--exportar REVISION.bc3 --confirmar` o `--aplicar REVISION.bc3 --sha256-actual HUELLA --confirmar`.

## Pruebas
112 pruebas PZH ejecutadas: 104 correctas, 8 omitidas por ausencia de las muestras requeridas. Incluidas tres nuevas pruebas de revisión, dos con la pareja original. Se prueba confirmación, no sobrescritura, rechazo de cambios ajenos al alcance, protección frente a revisión obsoleta y conservación de fuentes. Entorno local sin Werkzeug: sustituto que falla si se invoca autenticación; esas funciones no se ejercitan. Sin regresión general ni validación de interfaz Qt en esta etapa.

Pendiente: intercambio BC3 autónomo con semántica completa y exportación de cambios de ACU, precios o estructura; validación en aplicaciones externas.
