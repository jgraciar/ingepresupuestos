# Conciliación de cantidades de catálogo moderno — 2026-12-17

Contraste local reproducido con `madrid2026.PrestoObra` y `madrid2026.Presto`, leyendo sus binarios de forma independiente y comparando con el BC3 acompañante. Los dos contenedores representan el mismo catálogo, no dos obras independientes.

| Comprobación | Cada variante |
|---|---:|
| Relaciones nativas | 144183 |
| Parejas comunes con BC3 | 144180 |
| Cantidades de contraste exactas (sin tolerancia) | 106022 |
| Cantidades interpretadas discrepantes | 0 |
| Cantidades sin valor nativo, exportadas como cero | 38158 |
| Parejas internas no exportadas | 3 |

Las 12 excepciones porcentuales anteriores se explican por bases escaladas (0,0001 a 0,0003) que redondean a cero a tres decimales; las cuatro diferencias residuales de precisión se eliminan al redondear el porcentaje/100 a tres decimales. No se modifica la base original ni el precio del concepto.

Las 130 discrepancias entre capítulos se reproducen por dos patrones:
- 127 casos con cantidad nativa 1 y cola binaria específica de la familia, cuyo BC3 contiene 0.
- 3 casos sin valor 5/0 y cola 00, cuyo BC3 contiene 1.

Se implementan exclusivamente como reglas observadas de contraste en `core/contraste_cantidades_modernas.py`. No se atribuye significado universal a dichas colas. Las restantes 38158 relaciones sin valor nativo son de capítulo (clase 4) a clases 5/6/7/8: 17415, 155, 755 y 19833 respectivamente. Todas figuran con cantidad cero en el BC3, pero el lector preserva la ausencia (None). Las tres parejas internas adicionales se conservan.

Tres pruebas unitarias nuevas superadas localmente. Pendiente corroborar reglas en obras independientes con mediciones y certificaciones y convertir el catálogo preservando la estructura, los textos anexos y la precisión. No se autoriza importación editable ni se publica en main.
