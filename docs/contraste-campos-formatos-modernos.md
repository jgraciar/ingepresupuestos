# Contraste de campos de conceptos — 2026-12-17

Se ejecutó `leer_campos_conceptos()` localmente sobre los dos binarios del catálogo de Madrid 2026. El BC3 acompañante se usa únicamente como referencia de comprobación, no como entrada del lector.

| Campo | Familia 10 | Familia 12 |
|---|---:|---:|
| Registros leídos | 42567 | 42567 |
| Conceptos comunes con BC3 | 42554 | 42554 |
| Unidades coincidentes | 42554 | 42554 |
| Resúmenes coincidentes (comparación ANSI CP1252 con sustitución solo en el contraste) | 42554 | 42554 |
| Precio índice 0 coincidente a dos decimales (ROUND_HALF_UP) | 42554 | 42554 |
| Precio índice 1 coincidente a dos decimales | 27509 | 27509 |
| Precio índice 0 ausente entre conceptos comunes | 4323 | 4323 |
| Precio índice 1 ausente entre conceptos comunes | 4327 | 4327 |
| Resúmenes UTF-16LE | 0 | 15 |

Para el contraste con BC3 se normalizó el sufijo # de los códigos y se comparó la ausencia de precio con cero; el modelo conserva None frente a un cero explícito. El precio índice 0 reproduce el publicado en esta muestra, pero el significado del índice 1 queda pendiente. No se convierte la precisión binaria a dos decimales en el lector. Los campos posteriores y anexos siguen sin interpretación; no se autoriza importación editable. No se publican muestras. Validar otras revisiones y obras con mediciones y certificaciones.
