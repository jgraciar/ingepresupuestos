# Inventario de fases modernas y límites del pie económico — 2026-12-17

Se ejecutó localmente core/inventario_fases_f12.py sobre cuatro originales públicos, con índices recíprocos de ocho bytes, cabeceras de 20 bytes (tabla 2) y 16 bytes (tabla 7), longitudes, identificadores y terminadores contrastados. Se conservan los sufijos sin interpretar.

| Revisión | Muestra | Fechas | Fechas clase 5 | Relaciones clase 1 | Relaciones clase 2 |
|---|---|---:|---:|---:|---:|
| 0 | Navarra | 1 | 0 | 192 | 0 |
| 9 | Descalzos sin adjuntos | 1892 | 60 | 268 | 0 |
| 10 | Arlegui | 51 | 24 | 141 | 0 |
| 11 | Descalzos derribo | 1 | 0 | 302 | 0 |

Arlegui tiene 24 fases mensuales de 2017–2018 y Descalzos sin adjuntos 60. No hay relaciones de clase 2 en estas cuatro muestras, a diferencia de la muestra 10/2 de San Jorge. No se puede validar con ellas la semántica de certificaciones modernas pobladas. No convertir automáticamente calendario o relaciones de clase 1 en certificaciones activas. La ausencia de clase 2 tampoco demuestra que cualquier otra variante use esa misma clase para certificar.

Cuatro pruebas unitarias nuevas superadas localmente; contraste reproducible de las cuatro muestras mediante el flujo contraste-fases-modernas.yml, con SHA-256 de los originales y verificación de recuentos. No se suben binarios.

## Pie económico

Los registros K de los BC3 independientes de Descalzos contienen sendos bloques de porcentajes 0/10/5/0/21 (sin adjuntos) y 0/0/0/0/0 (derribo). Navarra y San Jorge contienen solo 0 en ese bloque. Estos datos pertenecen al BC3, no acreditan el valor nativo. Una comparación de las cabeceras de las cuatro muestras modernas permite identificar un patrón repetido en la codificación, pero no asignar inequívocamente posiciones a los porcentajes de GG, BI o impuestos. No se añade un lector que suponga esos valores. Se requiere una pareja de archivos de la misma obra que difiera únicamente en esos parámetros o evidencia equivalente.

Queda pendiente interpretar sufijos de fases modernas, conseguir una muestra poblada y contrastar el pie nativo. Main intacta.
