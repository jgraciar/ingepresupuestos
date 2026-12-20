# Seguimiento del desarrollo integrado

Fecha de apertura: 2026-12-20. Plan rector: [plan-desarrollo-integrado.md](plan-desarrollo-integrado.md).

## Línea base observada (no equivale a validación nueva)

- `main`: `3e644c5c9313cb267278cf05fcfe4c8e61f00972`.
- `candidato-cierre-financiero`: `5de827529c6717bef094e23f0dac6120bd402feb`, base seleccionada para la rama principal de desarrollo. Tiene suites de comparativos, certificaciones, costes, edición financiera e importación BC3, además de workflows específicos de fases 1–5, finanzas, paquetes salariales y regresión.
- `comparativos-certificaciones`: `0f2068cce175993c06d1825ae148d95baebfd473` al inspeccionar; divergente del candidato financiero (37 commits por delante y 154 por detrás en la comparación entonces consultada). No fusionar por completo: hay cambios nativos mezclados con cambios de núcleo.
- `candidato-integracion-nativa`: `38005c4d588860f3f4fdd5dfa8624aeefc07344e`; mantener para 7B. `diagnostico-descarga-obras-oficiales`: `e2ff8b56c83166a3ccb305af8fb3f0ee4adb5985`; mantener para evidencia/descarga.
- `docs/comparativos-certificaciones.md` del candidato financiero describe un catálogo salarial firmado y local, con interfaz de instalación, pero sin identidad de firma ni origen de producción; identifica cobertura territorial incompleta y dependencia de consultas externas. Separar esas tareas externas del cierre de los cálculos y del instalador local de prueba. Mantener documentación de límites y procedencia.
- El README de la rama de comparativos identifica cronograma Gantt, CPM, ida/vuelta XML de planificación, IFC y control de obra ya existentes. Auditar antes de reimplementar.

No se ejecutaron pruebas ni se determinó la completitud de cada fase al crear este seguimiento. Los estados de los requisitos deben verificarse contra código y CI en la revisión fijada.

## Inventario de control inicial

Clave: I = implementación, V = validación, C = integración en candidato, X = compatibilidad externa, D = documentación. Valores: pendiente / parcial / verificado / no aplicable. «?» = aún no auditado; no equivale a pendiente ni a completado. Las filas siguientes son bloques iniciales, no un denominador definitivo: desglosarlos en requisitos y criterios de aceptación atómicos en la primera revisión.

| ID | Requisito/bloque | I | V | C | X | D | Evidencia/bloqueo a comprobar |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0A–0B | Comparativos y certificaciones/adaptación | ? | ? | ? | ? | ? | docs/comparativos-certificaciones.md; pruebas comparativos |
| 1 | Informes de certificación | ? | ? | ? | ? | ? | validar-resumen-certificacion.yml |
| 2 | Precios contradictorios | ? | ? | ? | ? | ? | validar-precios-contradictorios.yml |
| 3 | Unidades incompletas | ? | ? | ? | ? | ? | validar-unidades-incompletas.yml |
| 4 | Costes indirectos | ? | ? | ? | ? | ? | validar-costes-indirectos.yml |
| 5 | Análisis de ofertas | ? | ? | ? | ? | ? | validar-estadistica-ofertas.yml |
| 6 | Análisis financiero | ? | ? | ? | ? | ? | validar-finanzas-ofertas.yml; tests/test_edicion_financiera.py |
| 7A.1 | Conciliar comparativos y control económico | ? | ? | ? | ? | ? | Inventariar mejoras cruzadas |
| 7A.2 | Mediciones y certificaciones, parciales/a origen y finales | ? | ? | ? | ? | ? | Pruebas independientes de importadores |
| 7A.3 | GG, BI, IVA, redondeos y precisión | ? | ? | ? | ? | ? | Fixtures con cálculo externo independiente |
| 7A.4 | Persistencia, reapertura, copias, migraciones y rectificación | ? | ? | ? | ? | ? | Pruebas de ciclo completo |
| 7A.5 | Ida y vuelta BC3 según capacidad documentada | parcial | parcial | parcial (candidatos) | parcial | parcial | Serializador y puente SQLite/Qt probados; procedencia nueva en CI; precisión por proyecto y reexportación real pendientes |
| 7A.6 | Curvas S, desviaciones e indicadores | ? | ? | ? | ? | ? | Auditar motor existente |
| 7A.7 | Informes y experiencia Qt | ? | ? | ? | ? | ? | Comprobar matriz GUI/reportes |
| 7A.8 | Regresión conjunta e integración del núcleo | ? | ? | ? | ? | ? | CI por plataformas y migración |
| 7B | Importadores nativos | ? | ? | ? | ? | ? | Línea paralela; no computa en cierre 7A |
| 8–20 | Fases siguientes | ? | ? | ? | ? | ? | Desglosar según plan al preparar cada fase |

## Siguiente actuación

Auditar código, pruebas y resultados GitHub Actions de `candidato-cierre-financiero` y de las ramas previas para cerrar pendientes internos 0–6. Registrar requisitos confirmados, fallos reproducibles y pruebas omitidas con motivo, SHA y enlace. A continuación cerrar 7A con fixtures y BC3/documentos de contraste. Mantener en paralelo 7B. No modificar main, publicar ni promover una versión sin cumplir el protocolo.

## Métricas

No calculadas todavía. Registrar por fase: requisitos principales totales, implementados, validados, integrados en candidato y documentados; cobertura externa independiente. Incorporar fecha y referencia a pruebas y commit. El porcentaje de cierre solo será verificable con un inventario completo y criterios de aceptación.

## CI propia de la rama (2026-12-20)

Se han añadido dos workflows sin publicación ni escritura fuera de los artefactos de pruebas:

- `.github/workflows/validar-desarrollo-integrado.yml`: comprobación específica y de i18n, prueba tipográfica aislada, regresión Linux completa con la referencia HTML fijada y prueba de núcleo/Calc Windows y macOS. No requiere descargas de presupuestos propietarios ni consultas BOE/INE en vivo. Las pruebas omitidas deben clasificarse al revisar el XML.
- `.github/workflows/contraste-externo-desarrollo-integrado.yml`: contrastes documentales y en línea separados de la regresión del núcleo. Usa los trabajos existentes de Alicante, Landaben, fuentes oficiales y lista MTOP con huellas verificadas donde estaban fijadas. No se convierte indisponibilidad de fuente en éxito ni se ignoran diferencias de cálculo con fuente válida.

Ejecuciones iniciales de la revisión `593d813f3a19498021e13a64c18c5bbb83afb2d8` observadas en GitHub Actions:
- [Validación interna #50661709426](https://github.com/jgraciar/ingepresupuestos/actions/runs/50661709426): pendiente, sin resultado al registrar.
- [Contraste externo #50661709543](https://github.com/jgraciar/ingepresupuestos/actions/runs/50661709543): en cola, sin resultado al registrar.
- La ejecución interna anterior [#50661682499](https://github.com/jgraciar/ingepresupuestos/actions/runs/50661682499) estaba en curso para `5e086260371f661d6dfc02845f6a2093f9bb04f2`. La concurrencia puede cancelarla al iniciar la revisión posterior; comprobar el resultado real y no imputarla al nuevo SHA.

Primera tarea del flujo: recuperar estos resultados y artefactos, identificar fallos y omisiones, inventariar requisitos internos 0–6 y resolver regresiones en la rama integrada; después 7A. Las tareas autónomas han quedado separadas y mantienen frecuencia horaria.

## Avance 7A.5 — 20/12/2026, núcleo de exportación BC3

El contraste documental base [50661709543](https://github.com/jgraciar/ingepresupuestos/actions/runs/50661709543) terminó con éxito: cuatro trabajos (Alicante, Landaben, BOE/INE y lista MTOP 606). La validación interna base [50661709426](https://github.com/jgraciar/ingepresupuestos/actions/runs/50661709426) tiene superados los trabajos de informes/persistencia, idiomas, PDF aislado, Windows y macOS; la regresión Linux conjunta seguía en ejecución al consultar. No se declaran cerradas las fases iniciales solo por ello.

La comparación de ramas ha identificado que el serializador de `exportacion-bc3` no estaba aún en el candidato integrado. Se ha recuperado selectivamente en `fase7a-exportacion-bc3`, candidato temporal del flujo principal (no 7B), commit [0381ea5](https://github.com/jgraciar/ingepresupuestos/commit/0381ea515d26ff401a6677f19c35930867a3ea79): `core/bc3_exporter.py`, `core/bc3_codigos.py`, dos convenciones del lector limitadas a archivos del propio productor, pruebas y documentación. Se añadieron controles de dimensiones y parciales no representables, protección de escritura y rechazo por defecto de redondeos mixtos cuya edición por línea aún no es reversible. Registros V/K/C/T/D/M, códigos, árbol, medición, precios, descomposición y pie nominal GG/BI/IVA.

- I: parcial, serializador candidato disponible, todavía no adaptado a la BD/UI integrada.
- V: diez pruebas específicas superadas en las tres plataformas (30 ejecuciones de prueba, con subcasos adicionales), [CI 50663753698](https://github.com/jgraciar/ingepresupuestos/actions/runs/50663753698).
- C: candidato temporal; aún no integrado en la rama común porque la regresión base no había concluido. No modificar main.
- X: contraste BC3 real de reexportación aún pendiente, sin dependencia de lectores nativos.
- D: [documentación y límites del candidato](https://github.com/jgraciar/ingepresupuestos/blob/fase7a-exportacion-bc3/docs/fase7a-bc3-nucleo.md).

La revisión candidata `7a776aef7ed1a6632e47899e3ad014afc0fee31f` (mismo código probado, sólo CI y documentación adicionales) ha iniciado [regresión conjunta 50663913141](https://github.com/jgraciar/ingepresupuestos/actions/runs/50663913141) y [contraste documental 50663913234](https://github.com/jgraciar/ingepresupuestos/actions/runs/50663913234). Comprobar resultados y omisiones, no repetir la escritura del serializador. Cuando el candidato esté validado, integrarlo selectivamente en desarrollo-principal-integrado, preservando cambios concurrentes y corrigiendo regresiones antes de cierre. Después recuperar/adaptar el puente SQLite y la interfaz desde exportacion-bc3: la rama integrada aún no tiene persistencia de códigos BC3 originales ni perfil decimal por proyecto; añadir migraciones y ensayos de reapertura y exportación/reimportación antes de considerar 7A.5 cerrado. Mantener el rechazo explícito a pérdidas en funciones no representables; no copiar el exportador entero ni el lector nativo sin revisar diferencias.

Porcentaje total 7A: no recalculado hasta completar inventario atómico. La prueba exitosa del serializador no equivale al cierre de 7A.5.

## Avance 7A.5 — puente SQLite/Qt y procedencia por línea, 20/12/2026

La [validación interna de la línea base 50661709426](https://github.com/jgraciar/ingepresupuestos/actions/runs/50661709426) está superada en sus seis trabajos, incluido Linux completo. El [contraste de la línea base 50661709543](https://github.com/jgraciar/ingepresupuestos/actions/runs/50661709543) también está superado. El contraste [50663913234](https://github.com/jgraciar/ingepresupuestos/actions/runs/50663913234) del serializador anterior está superado; su regresión [50663913141](https://github.com/jgraciar/ingepresupuestos/actions/runs/50663913141) seguía ejecutando Linux completo, con los otros cinco trabajos aprobados.

- Candidato `fase7a-bc3-sqlite-qt`, [d582ded](https://github.com/jgraciar/ingepresupuestos/commit/d582ded1be8f9833dc2e5b01f4436f875364c3cc): adaptador de SQLite a escritura BC3, exportación desde Qt, autorización por propietario, protección del destino/BD, rechazo explícito a pérdidas de decimales, desperdicio y pies no representables, i18n y pruebas. [CI 50665961874](https://github.com/jgraciar/ingepresupuestos/actions/runs/50665961874) superada en Linux, Windows y macOS: 8 pruebas obligatorias sin omisiones (24 ejecuciones); además, 40 pruebas y 16 subcasos adicionales por plataforma. [Documentación](https://github.com/jgraciar/ingepresupuestos/blob/fase7a-bc3-sqlite-qt/docs/fase7a-bc3-sqlite-qt.md).
- Se agregó CI conjunta para esta rama en [f1983e6](https://github.com/jgraciar/ingepresupuestos/commit/f1983e6c665f573c0bcbdefea1a0a6b75fd61e3d), sin cambios al código funcional. [Contraste 50666298092](https://github.com/jgraciar/ingepresupuestos/actions/runs/50666298092) superado (cuatro trabajos). [Regresión 50666298070](https://github.com/jgraciar/ingepresupuestos/actions/runs/50666298070) en curso al consultar; comprobar omisiones y resultado final.
- Candidato siguiente `fase7a-bc3-procedencia`, [898ebc1](https://github.com/jgraciar/ingepresupuestos/commit/898ebc12afa8e721ee13ea479d1492ceebc7ef25) (descendiente del puente): nueva columna nullable de procedencia en cada uso de ACU, migración idempotente, persistencia al importar, copiar análisis ordinarios de proyectos y enlaces de auxiliares, y recuperación de códigos en colisión mediante anotación propia. El catálogo no altera su identidad ni inventa procedencias de datos históricos. Se añaden tres pruebas de migración, alias de obras independientes que comparten catálogo y copia por pool, y reexportación con colisiones. [CI 50666653305](https://github.com/jgraciar/ingepresupuestos/actions/runs/50666653305) ejecutándose en tres plataformas; aún sin validación funcional de esta revisión. [Documentación y límites](https://github.com/jgraciar/ingepresupuestos/blob/fase7a-bc3-procedencia/docs/fase7a-bc3-procedencia.md).

Siguiente: revisar CI nueva, corregir cualquier fallo y lanzar regresión conjunta para la revisión con procedencia. Auditar copias integrales y edición de ACU y el flujo de biblioteca (no comprendido en la migración actual). Continuar precisión automática por proyecto (sin cambiar la configuración de otras obras), migración y contraste de reexportación de obras públicas sin pérdidas. Los contrastes documentales anteriores validan las pruebas existentes, NO una reexportación completa de esas obras. No cerrar 7A.5 mientras no se verifiquen sus criterios; no fusionar candidatos ni cambiar main sin pruebas. Las ramas temporales se han creado para no interrumpir CI anteriores; integrar selectivamente y consolidar cuando sean verdes. 

### Validación posterior de la procedencia y diagnóstico de obras

- [50666653305](https://github.com/jgraciar/ingepresupuestos/actions/runs/50666653305), revisión 898ebc1: superada en los tres sistemas. 11 pruebas obligatorias sin omisión por plataforma (33 ejecuciones, incluidas las ocho del puente), 40 pruebas adicionales y 16 subcasos por plataforma. Los alias de recursos del fixture se han comprobado después de la importación, copia por pool, reapertura y reexportación. La prueba no acredita todavía todos los caminos de copia de ACU o proyectos.
- [0b50d73](https://github.com/jgraciar/ingepresupuestos/commit/0b50d7305907ef25ee7dcc7d42e8d7ebd7337de8): se ha añadido el script de diagnóstico separado y el workflow que usa los BC3 oficiales de Alicante y Landaben con las huellas SHA256 y PEM de referencia del contraste histórico. Trabaja sobre copias temporales de la BD, mide DS/DSP, PEM original/importado/reexportado/reimportado y diferencias de partidas, ACU, mediciones y pie. Si el escritor rechaza un dato no representable, registra «bloqueado_por_exportador», nunca «validado». [Ejecución 50667003812](https://github.com/jgraciar/ingepresupuestos/actions/runs/50667003812) en curso al consultar.
- [fa8aedd](https://github.com/jgraciar/ingepresupuestos/commit/fa8aeddd7413c3d2c92e621fe16286dbd5e69f67): mismo código de procedencia validado, con CI/documentación adicional. [Regresión 50667083394](https://github.com/jgraciar/ingepresupuestos/actions/runs/50667083394) y [contraste 50667083383](https://github.com/jgraciar/ingepresupuestos/actions/runs/50667083383) iniciados.

Retomar por la lectura de los informes JSON de diagnóstico y resultados de regresión; la siguiente intervención funcional deberá aprovechar el perfil decimal de `exportacion-bc3` de forma selectiva, sin sustituir el cálculo integrado ni cambiar globalmente los decimales. Verificar que guardado, reapertura, exportación, cálculo, edición e informes de proyectos de distintas precisiones son independientes. No repetir pruebas ya verificadas sin cambio de código. No confundir ejecución correcta del diagnóstico con presupuesto conciliado.
