# Contraste de relaciones y detalle de medición PZH (2026-12-21)

Código probado y publicado en `candidato-integracion-nativa`: 9d937685c8dec36f137ab274df9a2fa03ef53cb9.
Base: b47c84081a2be3334756150d82039d48cdbe13b2.
Continuación de `seguimiento-muestras-nuevas-20261221.md` y `seguimiento-precios-declarados-bc3-20261221.md`.
Inventario agregado y huellas: `evidencia-detalle-medicion-pzh-20261221.json`. No se redistribuyen originales ni datos de los conceptos.

## OB-3: lectura y contraste de la variante histórica

- 1.975 relaciones recuperadas. El campo 29 admite dos bytes opacos inmediatamente antes del campo 31, que guarda una anotación terminal de revisión; se conservan ambos sin interpretar. 181 anotaciones recuperadas.
- 1.255 líneas de medición recuperadas: dos índices dispersos de 8 entradas (32 y 33 bytes respectivamente), comprobados por posición, clave y primera aparición en el índice completo. Los índices primarios y los límites físicos siguen siendo obligatorios.
- 504 registros en la tabla de fases: 350 de fase 1 y 154 de fase 97. La fase 1 conserva dos registros con el único campo 1=1 y sin cantidades; el modo estricto continúa rechazando esta variante. No atribuir significado de certificación a la fase 97. Sus 154 relaciones son unívocas, el campo 7 coincide con el campo 14 de relación en 149 y difiere en 5. El directorio de líneas certificadas contiene 0 registros.
- Contraste documental exacto de las 1.255 líneas en las 350 parejas PZH/BC3 (orden, comentario, dimensiones ausentes frente a presentes y marca). Indicador nativo 2 y tipo 1 de BC3 coinciden en 47 líneas. Campo 16 coincide al redondear a dos decimales con el subtotal del bloque en las 45 apariciones en que está presente; dos marcas sin campo 16 conservan su ausencia.
- La hipótesis de producto con dimensiones ausentes neutras concilia 349 de 350 totales M. La única excepción contiene una línea sin unidades con otras dimensiones: el producto matemático 13,8875 se excluye de la cantidad, lo que reproduce el total 91,28 y el subtotal del bloque documentado. La hipótesis de contribución cero cuando faltan unidades concilia 350/350 totales M, incluida la excepción. No se asigna cero al campo ausente ni se modifica la operación de medición general.
- En 348 parejas el campo 14 de relación y los campos 2/7 de fase 1 concilian con el total BC3. Dos grupos constituidos exclusivamente por líneas sin dimensiones tienen total BC3 0 pero cantidad nativa ausente; se conserva esta distinción.
- El contraste de las 1.975 relaciones con el procedimiento existente da 1.383 cantidades exactas, 1 por redondeo, 373 bases porcentuales conciliadas, 30 porcentajes pendientes y 188 discrepancias. Entre estas últimas hay 184 casos en que la cantidad externa es el precio del concepto dividido por 100 y el código contiene el signo de porcentaje (152 con valor nativo distinto y 32 ausentes); 4 relaciones presentan ausencia frente a cero. La base porcentual dependiente del prefijo requiere una prueba específica antes de activarse.

## Pruebas y alcance

- 12 pruebas nuevas: extensiones opacas, rechazo de variantes desconocidas, índices dispersos y corrupción, ausencia de cantidades, contraste exacto, rechazo de importación ampliada y subtotal incorrecto. Total junto a las pruebas PZH disponibles: 81 aprobadas y 8 omitidas por falta de los originales requeridos. Se sustituyeron únicamente dos funciones de autenticación ausentes por funciones que fallan si se llaman; no se ejercitó autenticación.
- Cinco archivos PZH/BAK reales releídos, incluida una copia de seguridad; seis corrupciones deliberadas del archivo OB-3 rechazadas. Las otras cuatro muestras mantienen los mismos recuentos de relaciones y mediciones. La tabla de fases de esas cuatro sigue fuera del alcance del lector probado.
- La lectura es de auditoría. El importador ampliado rechaza expresamente las nuevas anotaciones hasta conocer su posible efecto económico. No hay certificaciones activadas ni regresión general o GUI. No se modifica la rama principal.

Pendientes prioritarios: contrastar el alcance de las bases porcentuales y las diferencias de precio, interpretar fase 97, conseguir muestras con certificaciones reales, habilitar solamente grupos persistibles con evidencia completa.
