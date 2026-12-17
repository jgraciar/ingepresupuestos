# Contraste de descompuestos en obras modernas — 2026-12-17

Se ejecutó localmente el lector de revisión de relaciones y el auditor económico existente sobre las obras originales recuperadas en 50049201288. Se consideran grupos de clase 5, 6, 7 u 8 con precio explícito y referencias completas, excluyendo capítulos y raíces internas.

| Obra | Grupos comparables | Coincidencias con auditor inicial | Diferencias | Grupos sin precio o referencia completa excluidos |
|---|---:|---:|---:|---:|
| San Jorge 2020 | 521 | 494 | 27 | 2 |
| Descalzos sin adjuntos 2025 | 548 | 548 | 0 | 3 |
| Descalzos derribo 2025 | 551 | 427 | 124 | 3 |

Navarra 2022 no tiene análisis de precios descompuestos. Los totales coincidentes no prueban todas las bases porcentuales: el auditor inicial compara contra un subtotal global, y los porcentajes pueden depender de subconjuntos de componentes.

## San Jorge: porcentajes sin base explícita

El módulo core/auditoria_porcentajes_f10.py aplica el orden físico y la tasa del concepto porcentual sobre los importes anteriores que coinciden con la máscara anterior a %. Solo se ensaya para familia 10/revisión 2. Los porcentajes con valor explícito, incluso cero, conservan ese valor. Las cantidades ordinarias ausentes siguen señaladas; el cálculo exploratorio con cero no sustituye el dato.

Ensayo real local: 51 bases inferidas en 28 grupos; orden completo de los 28 grupos y 51 tasas coincidentes con los registros D del BC3, que no se usa como entrada del cálculo. Resultado: 519/521 grupos coincidentes. Los dos excluidos por referencia ausente (ED028, ED058) no se consideran validados. Diferencias que permanecen:

- E02TT030: 12,10 declarado, 12,18 recalculado; los tres componentes y sus rendimientos coinciden con el BC3.
- JURCAB: 1,55 declarado, 0,00 recalculado; componente 1.15 sin precio ni rendimiento nativo, con rendimiento cero exportado al BC3.

Tres pruebas unitarias nuevas superadas localmente. El resultado es una auditoría, no una importación editable; las bases inferidas requieren confirmación de alcance y las diferencias no se corrigen por conjetura.

## Descalzos

En derribo, la tasa de %CI es 1, mientras que en el archivo sin adjuntos es 7. Un contrafactual local con tasa 7 reduce las discrepancias de 124 a 88, pero no se aplica ningún cambio: son archivos distintos y el resto de diferencias exige estudiar cada revisión. En sin adjuntos los 548 precios concilian, pero las bases porcentuales individuales no están todas verificadas. Se conserva la tasa nativa, no se autoriza el importador.

## Pie económico

La ejecución 50123343519 superó en Linux y Windows el ensayo con pie documental, mediciones y textos de Navarra. El total sin IVA es 439422,32, el editado 441141,57 y el restaurado 439422,32. La inspección local de la cabecera nativa no ha identificado los porcentajes de GG y BI inequívocamente. No se asignan por inferencia. Continúa pendiente su lectura directa, la fiscalidad, la reconstrucción editable de ACU y la validación externa. No se modifica main.

## Separación de presupuesto activo y catálogo residual — contraste posterior

Se recuperaron los archivos públicos originales del artefacto 17114021432 de la ejecución 50049201288 y el código de la revisión 1ad3993. Se recorrió la raíz económica explícita 2208, excluyendo la raíz interna ### y las ramas de planificación. No se eliminan conceptos ni se sustituyen tasas.

| Obra | Revisión familia 12 | Conceptos alcanzables incluida raíz | Conceptos fuera de raíz | Grupos activos conciliados en auditoría | Activos incompletos | Activos excluidos | Diferencias numéricas activas |
|---|---:|---:|---:|---:|---:|---:|---:|
| Descalzos derribo | 11 | 129 | 1866 | 3 | 0 | 0 | 0 |
| Descalzos sin adjuntos | 9 | 1784 | 35 | 538 | 7 | 3 | 0 |

En derribo, las 124 discrepancias del auditor inicial pertenecían a grupos fuera de la raíz. Con el auditor actualizado hay 121 diferencias numéricas residuales (120 grupos discrepantes completos y uno incompleto); de los 548 grupos residuales evaluados, 420 concilian y ocho contienen ausencias, además de tres grupos excluidos. No equivale a certificar toda la biblioteca. Los tres descompuestos activos C03.08, C03.09 y C03.11 concilian (14,90; 1,81; 30,97). Los siete capítulos activos también reproducen sus importes mediante cantidad de tres decimales y precio/parcial de dos: 37748,25; 150594,65; 108264,16; 16730,53; 22277,80; 3643,50; 8663,77. Total 347922,66, idéntico al concepto raíz DERRIBO 55-61 del BC3 independiente (código distinto de la raíz nativa).

En sin adjuntos siguen pendientes 0405, 0406, 0413, 0415, 0416, 0417 y 0510 por ausencias ordinarias, y 2319, 2320, 2322 por exclusión. Las igualdades numéricas no son evidencia de reconstrucción editable.

El módulo core/alcance_economico_moderno.py distingue ambos alcances, preserva referencias ausentes y mantiene importacion_autorizada=False. Tres pruebas nuevas y seis pruebas del auditor anterior superadas localmente; ejecución local sobre los dos originales confirmada. Quedan pendientes proyección editable, persistencia/reapertura y contraste de cantidades, orden, mediciones y certificaciones. No se modifica main.

## Proyección de derribo con porcentajes encadenados y contraste de ausencias

Sobre el original público de derribo (SHA-256 f43e314bfa24844400b801ce472a617a8cde26b7ffe9ade05cd0f43d36dcb26b), core/proyeccion_derribo_moderno.py reprodujo localmente 12 capítulos/subcapítulos y 106 partidas, con 118 relaciones de presupuesto coincidentes en orden, cantidades y precios con los registros C/D del BC3 independiente. PEM 347922,66; tres ACU, 14 componentes y cinco porcentajes. La unidad % identifica porcentajes incluso si la clase de origen es 8. Para cada porcentaje se comprueba que el valor nativo de base multiplicado por 100 coincide con la suma de parciales anteriores. Los tres ACU reproducen 14,90, 1,81 y 30,97. La proyección rechaza bases diferentes, datos ausentes, jerarquía repetida y auxiliares con nuevos niveles. No elimina los 1866 conceptos residuales.

En sin adjuntos, el BC3 confirma todas las ausencias de los diez grupos pendientes: 28 relaciones a equipos auxiliares sin precio ni rendimiento (0405, 0406, 0413, 0415, 0416, 0417), una relación MO sin rendimiento (0510) y seis relaciones de tres grupos de gestión de residuos (2319, 2320, 2322) con precio del recurso ausente o rendimiento porcentual ausente. Los tres grupos de gestión carecen también de precio declarado. El BC3 expresa como cero esos campos ausentes y conserva los valores presentes. No cambiar el binario ni adoptar la equivalencia como regla general; el alcance de esta evidencia es la pareja concreta.

Tres pruebas unitarias nuevas superadas localmente; 24 pruebas test_*moderno.py superadas. Se prepara ensayo aislado de persistencia y recálculo ACU en SQLite, con porcentajes de subtotal anterior mediante %prev y %ci_prev, sobre Linux, Windows y macOS. Clasificación MAT para recursos ordinarios de clase 5 provisional; no acredita informes de clasificación. El ensayo usa pie cero explícito para contrastar PEM, no interpreta pie nativo. Falta ejecutar el ensayo (dependencia werkzeug no disponible localmente), comprobar mediciones, textos, certificaciones y biblioteca residual. Main no modificado.
