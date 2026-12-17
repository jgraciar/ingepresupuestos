# Importación parcial de las revisiones 12/9 y 10/2

Contraste real de las fuentes públicas con hashes fijados en contraste-jerarquias-9-2.yml. Ejecución 50152334098 superada: 799 grupos y 3804 líneas de ACU. En 12/9: 537 conciliados, 11 incompletos; en 10/2: 247 conciliados, 3 incompletos, uno discrepante (JURCAB). Se preservan las ausencias, valores adicionales, bases y diferencias de redondeo. La coincidencia del precio declarado no acredita una regla de edición.

## Persistencia parcial contrastada

En ejecución 50152887093, Linux y Windows superaron los dos originales, importación transaccional, recuperación íntegra por SHA-256, verificación de cada partida y de cada parcial editable, comprobación del pie, edición de cantidad y ACU, rollback forzado y restauración.

| Revisión | Capítulos | Partidas | PEM | Total con pie | ACU editables únicos | Ocurrencias de ACU editables | ACU archivados |
|---|---:|---:|---:|---:|---:|---:|---:|
| 12/9 | 80 | 623 | 2438841,83 | 3393648,40 | 448 | 463 | 100 |
| 10/2 | 35 | 317 | 1392644,80 | 1922406,88 | 158 | 167 | 93 |

Los grupos no representables no generan líneas ficticias. Mantienen su PU declarado y modelo de origen, con motivo de exclusión. Las clasificaciones de recursos son provisionales y la operación requiere confirmación del alcance. No crea mediciones, certificaciones activas ni biblioteca residual editable. No habilitar aún la importación general en interfaz.

## Ampliación a auxiliares enlazados

En 71141b8 se incorpora selección de un subgrafo acíclico de auxiliares representables, orden topológico y enlaces reales sub_partida_id. Los auxiliares no entran en la vista de partidas presupuestarias y sus precios se propagan a los padres mediante el motor existente. Los auxiliares simultáneamente presentes como partidas presupuestarias se excluyen por ahora para evitar copias económicas independientes. Se añaden pruebas unitarias de representabilidad, ciclos, ausencias, máscaras y redondeos y contraste de persistencia/edición de auxiliares. La ejecución 50153471535 está pendiente al escribir este registro; no sustituir los recuentos anteriores hasta obtener su resultado.

## Pendiente

- Verificación de nuevas reglas de bases porcentuales y diferencias de redondeo en 87 líneas (80 y 7 respectivamente).
- Reglas de edición de porcentajes con máscara, datos ausentes y JURCAB.
- Auxiliares compartidos con partidas del presupuesto y clasificación definitiva.
- Mediciones, certificaciones, biblioteca residual, interfaz y regresión de la nueva revisión.
- Versiones recientes con factores de expresión, subtotales jerárquicos y órdenes de cambio: se necesitan muestras verificables. No interpretar automáticamente fechas de obra como versión de formato.

La rama principal no se modifica.


## Coeficiente porcentual a tres decimales y conceptos sin naturaleza

La ampliación de auxiliares superó Linux, Windows y macOS en 50153471535: 644 grupos editables (454 de 12/9 y 190 de 10/2, incluidos 16 auxiliares).

En los dos originales se comprobaron localmente 748 líneas porcentuales con coeficiente explícito: en todas, la base observada coincide con la suma de parciales de la máscara correspondiente y el coeficiente redondeado coincide con ROUND(base/100,3). Son 709 líneas de 12/9 y 39 de 10/2. En 87 líneas el parcial calculado redondeando dicho coeficiente difiere del porcentaje directo. Se añaden las modalidades explícitas %prev3 y %ci_prev3 al motor, sin modificar %prev ni %ci_prev históricos. Se admite solo máscara vacía y base de todos los anteriores comprobada. El precio/base mostrado es el coeficiente efectivo multiplicado por 100. Se adapta la fórmula de comparativos Excel y el reconocimiento de costes indirectos en el complemento español; su regresión queda pendiente.

La ejecución 50155690067 superó Linux (10 pruebas unitarias, dos originales persistidos, edición y restauración):
- 12/9: 525 ACU de partidas, 3 auxiliares, 20 archivados.
- 10/2: 183 ACU de partidas, 13 auxiliares, 55 archivados.
- Total 724 de 799 grupos editables; PEM y pie intactos.

Contraste adicional: las 75 líneas de clase 9 ordinaria de 10/2 tienen tipo 0 en el BC3 independiente (naturaleza no asignada) y sus unidades coinciden. Las 34 ocurrencias ordinarias sin unidad (31 de 12/9, 3 de 10/2) también se exportan con unidad vacía. Se admite su cálculo cuando cantidad y precio constan, conservando la unidad vacía y la clase de origen en el mapa. La asignación MAT del motor para conceptos sin naturaleza es provisional, no acredita clasificación. Estimación local de selección: 775 de 799 grupos editables; no es una validación de persistencia. Ejecución 50156080589 en cola al registrar este texto.

JURCAB: se verificó de nuevo el concepto 1.15 (identificador 176) y la relación 1737. El concepto no tiene precio, unidad ni resumen y la relación no contiene valores de cantidad (campo 5); los campos adicionales no acreditan una cantidad presupuestaria. El BC3 confirma ausencia de descripción y precio/cantidad cero. No se asigna 1,15 a un precio por coincidir con el código ni se inventa el desglose de 1,55.

Pendientes: máscaras no vacías (F y U), líneas sin coeficiente explícito, discrepancia JURCAB, auxiliares compartidos y clasificación definitiva. Las reglas recientes posteriores a 2024 requieren nuevas muestras. Main intacta.


## Máscaras porcentuales, auxiliares compartidos y ausencias contrastadas

La ejecución 50158066798 superó Windows: 13 pruebas unitarias, importación de las dos obras originales, reapertura, edición y restauración. 12/9: 533 ACU presupuestarios y 5 auxiliares, 10 archivados. 10/2: 233 ACU presupuestarios y 14 auxiliares, 4 archivados. Total 785 de 799 grupos editables. Se identificaron y reprodujeron máscaras F y U por prefijo de código (sensibles a mayúsculas), sin modificar las modalidades históricas. Las cuatro líneas porcentuales iniciales sin coeficiente tienen base vacía y parcial cero; el coeficiente es derivado y la ausencia original se conserva. Se adaptan fórmulas de comparativos y consultas de cálculo; falta regresión completa.

El código U01EZ010 figura en cuatro ocurrencias presupuestarias y también como auxiliar de USJ0202012. Se implementa un subanálisis canónico y enlaces unitarios a las ocurrencias de presupuesto, de modo que la edición del análisis común actualiza sus usos sin incluir el auxiliar como partida adicional. El contraste local de selección arroja 234 ACU presupuestarios y 16 auxiliares exclusivos de 10/2, con un único grupo archivado (JURCAB). Ejecución 50158506640 pendiente de validación de persistencia.

Para 12/9, diez grupos incompletos contienen campos ausentes de precio/rendimiento, y tres de ellos carecen también de PU declarado. El BC3 acompañante contiene ceros explícitos en dichos campos. El módulo core/contraste_ausencias_92.py contrasta toda la jerarquía y todos los descompuestos antes de permitir una proyección opcional de cálculo a cero. No afirma que los ceros existieran en el archivo nativo. Exige consentimiento expreso, conserva ambos originales y sus hashes, el modelo nativo sin modificar y la relación individual de campos proyectados. Un BC3 no coincidente se rechaza; un grupo discrepante no se corrige. El contraste local sobre las dos parejas reales identificó exactamente los diez grupos y verificó la selección de 548/548 grupos de 12/9 (543 presupuestarios, 5 auxiliares), y 250/251 de 10/2 (234 presupuestarios, 16 auxiliares exclusivos). De los 798 grupos seleccionados, diez requieren completar datos originalmente ausentes. La persistencia y el comportamiento en tres sistemas quedan pendientes de la ejecución 50159572436. Sin BC3 de contraste, los diez grupos siguen archivados.

JURCAB es una discrepancia documental, no de redondeo: PU nativo 1,55, componente sin precio ni rendimiento, suma 0,00. Se conserva el precio presupuestado y el análisis fuente, sin inventar ningún dato. No equivale a certificar un descompuesto editable. El cierre completo de las variantes requiere además mediciones, certificaciones, clasificación, informes/exportaciones, interfaz y regresión. Main intacta.


## Persistencia local de la última ampliación (17 de diciembre de 2026)

Se ejecutaron cuatro ensayos completos de scripts/validar_proyecto_92.py sobre SQLite aislado, con las dos muestras reales y sus BC3 acompañantes y nuevamente sin BC3. Los blobs Git de database.py (3f976ac), proyecto_moderno_9_2.py (182509a), contraste_ausencias_92.py (6e4f6ac) y validar_proyecto_92.py (1d67e4e) coincidieron con los del repositorio. Los cuatro ensayos finalizaron correctamente.

| Revisión | BC3 | ACU presupuestarios únicos | Auxiliares exclusivos | Compartidos (incluidos en presupuestarios) | Archivados | Total con pie |
|---|---|---:|---:|---:|---:|---:|
| 12/9 | Sí | 543 | 5 | 0 | 0 | 3393648,40 |
| 12/9 | No | 533 | 5 | 0 | 10 | 3393648,40 |
| 10/2 | Sí | 234 | 16 | 1 | 1 | 1922406,88 |
| 10/2 | No | 234 | 16 | 1 | 1 | 1922406,88 |

Se comprobó la reapertura, los originales y hashes, los parciales, la edición y restauración del PEM y pie, la reversión ante un error forzado, el consentimiento para proyección de ausencias, su trazabilidad y la actualización de los enlaces del auxiliar compartido. En 10/2 persiste JURCAB como grupo archivado. No se crearon certificaciones activas.

Límite del entorno local: no estaba instalada la dependencia de autenticación werkzeug. Se utilizó exclusivamente un módulo de guarda local cuyas funciones de autenticación lanzan una excepción si se invocan; no se invocaron. No se alteró el código de cálculo ni se incorporó dicha guarda al repositorio. Esta prueba acredita la persistencia económica local, no autenticación ni regresión multiplataforma. La ejecución 50159572436 seguía en cola al registrar los resultados.


## Mediciones presupuestarias editables (17 de diciembre de 2026)

Se implementa core/mediciones_revision_9_2.py y la opción incluir_mediciones en el importador. Exige precisión de medición de dos decimales (y tres para cantidades de ACU), verifica que esta precisión no altera las cantidades presupuestarias y conserva el original. Se ordenan los ordinales explícitos antes de los ausentes, conservando el orden físico entre estos últimos; se comprueba cada acumulado de índice 0. En 12/9 se verifican también los parciales almacenados y la suma de subtotales. En 10/2 los parciales se derivan de las dimensiones y se contrastan con los acumulados; los índices de fase no se suman al presupuesto. Las expresiones decimales literales se convierten en el factor editable existente de la planilla, sin ejecutar fórmulas arbitrarias.

| Revisión | Registros fuente | Grupos editables | Líneas editables | Factores literales | Archivados |
|---|---:|---:|---:|---:|---:|
| 12/9 | 1202 | 235 | 1201 | 126 | 1 |
| 10/2 | 544 | 310 | 540 | 0 | 4 |

Excepciones: registro 438 de 12/9, referencia ajena al presupuesto (0611/zxcvbnm.); registros 124 y 191 de 10/2, fases no presupuestarias; registro 125 de 10/2 (11.01/10UMOB004), cantidad de línea 7 frente a cantidad de partida 14, no se completa artificialmente; registro 322 de 10/2, referencia incompleta ajena al presupuesto (2.2/107087). Las mediciones originales se conservan en el binario archivado y sus identificadores se registran en el mapa de procedencia. No se crean certificaciones activas.

Los dos ensayos locales de scripts/validar_mediciones_92.py finalizaron correctamente: reapertura de 1741 líneas, verificación de cada parcial mediante la misma regla de la hoja de mediciones, edición de una línea, recálculo y restauración del PEM y pie, rollback forzado y rechazo de precisión incompatible. El PEM editado fue 2439137,83 en 12/9 y 1393451,58 en 10/2; se restauraron 2438841,83 y 1392644,80 respectivamente. Se mantuvo la guarda local de autenticación no invocada descrita anteriormente. No se ha probado la interfaz gráfica en este ensayo. La ejecución multiplataforma 50162453712 está en cola. Main intacta.


## Textos, clasificación de recursos y fases archivadas

Se amplía el lector RTF para comillas tipográficas y tablas (tabuladores por celda, salto por fila); los objetos y binarios siguen rechazados. El RTF se conserva íntegro en la fuente y el texto editable se persiste en especificaciones de cada partida o subanálisis. Los textos de recursos, conceptos residuales y raíz se archivan como texto y hash del RTF. El BC3 no sustituye al texto nativo.

| Revisión | Anexos recuperados | Ocurrencias de presupuesto con texto | Diferencias con BC3 | No exportados | Recursos con naturaleza no asignada en destino |
|---|---:|---:|---:|---:|---:|
| 12/9 | 1467 | 620 | 12 | 2 | 74 |
| 10/2 | 863 | 317 | 0 | 0 | 38 |

Se contrasta la naturaleza de los recursos ordinarios con los BC3: clases 6, 7 y 8 corresponden a tipos 1 (mano de obra), 2 (maquinaria) y 3 (material); las clases 5/9 ordinarias son tipo 0 (sin naturaleza). Se conserva código, clase, naturaleza y tipo de destino de cada recurso. El tipo MAT de destino para los no asignados sigue siendo provisional; no es una clasificación acreditada.

El proyecto 10/2 enlaza al archivo de certificaciones ya contrastado, con 55 fechas, 351 relaciones de fase, 12 fases mensuales de 2011 y 544 registros de medición archivados. Dos fases tienen importes explícitos 4683,65 y 123,32; acumulado 4806,97. No se crean periodos activos, pues no se dispone de precios históricos acreditados, certificaciones independientes ni pie por periodo. El archivo 12/9 conserva el inventario de 1892 fechas y 268 relaciones; 60 fechas clase 5 y ninguna relación clase 2, sin evidencia positiva de certificaciones registradas.

En Linux local se ejecutó el script validar_mediciones_92.py de blob 331f6326, con ambos originales y BC3 de contraste, y se verificaron los hashes de los tres módulos modificados. Los dos ensayos superaron la reapertura, coincidencia de cada texto y hash, edición/restauración de especificaciones, recuperación del archivo de fases y clasificación registrada, mediciones, ACU, presupuesto, pie y rollback. Las cuatro pruebas unitarias RTF también superaron, incluida la prueba nueva de comillas/tablas. PEM y pie conservados. Se utilizó la misma guarda local de autenticación no invocada descrita previamente. No se valida todavía la presentación gráfica de tablas ni las certificaciones activas. La ejecución multiplataforma de esta ampliación está pendiente. Main intacta.


## Catálogo residual y reutilización

Se incorpora core/catalogo_residual_92.py como operación separada, optativa y transaccional sobre un proyecto importado con BC3 de contraste archivado. No se altera el presupuesto ni se agregan conceptos residuales al PEM. Se crea un grupo de biblioteca por hash de fuente y recursos con códigos no colisionantes, sin modificar los recursos existentes. Se requiere aceptación expresa del alcance global y de la naturaleza provisional. El catálogo registra todos los conceptos residuales y sus relaciones salientes, incluidas las ausencias y motivos de exclusión. Las dependencias auxiliares anidadas no se aplanan para aparentar editabilidad.

| Revisión | Conceptos residuales | Recursos simples | ACU reutilizables | Archivados | Relaciones conservadas |
|---|---:|---:|---:|---:|---:|
| 12/9 | 35 | 8 | 3 | 24 | 35 |
| 10/2 | 952 | 584 | 228 | 140 | 1828 |

En 116 líneas porcentuales de 91 grupos, el índice 1 es exactamente igual al 0. Se admite su proyección presupuestaria solo si ambos coinciden y el grupo concilia todos los componentes y precios con el BC3. Se conserva el índice adicional sin atribuirle significado de fase. Esta ampliación recupera 91 ACU adicionales respecto de los 140 inicialmente seleccionados.

Ensayos locales: ambos catálogos se importaron y reabrieron en SQLite, con PEM y pie intactos; se verificaron los 231 ACU recalculándolos y copiándolos a un proyecto de prueba mediante acu_de_pool y copiar_items_acu. Todos conservaron el CU original. Se probó también el rechazo de importación duplicada en la primera ampliación y la reversión de la copia de prueba en la última. Se utilizó la guarda de autenticación local descrita anteriormente. No se ha ensayado todavía la interfaz gráfica. Los 164 conceptos archivados incluyen registros no económicos, precios ausentes, dependencias anidadas, discrepancias y referencias incompletas; no se consideran 164 ACU pendientes. La fuente y el mapa siguen vinculados al proyecto de origen; si este se elimina, no está garantizada la conservación de la trazabilidad del catálogo global. Falta validar esta gestión del ciclo de vida antes de publicar la operación en la interfaz.

Se añade scripts/validar_catalogo_92.py al contraste de las dos obras en los tres sistemas. Incluye autorización, rollback forzado, rechazo de duplicados, reapertura, recálculo y copia de los 231 ACU, y aislamiento del presupuesto. Main intacta.


## Archivo global independiente y porcentajes directos residuales

Se separa la procedencia del catálogo global del ciclo de vida del proyecto: fuentes_catalogos_92 conserva ambos originales, sus SHA-256 y el mapa histórico con su propio hash. La deduplicación se basa en el hash nativo y sobrevive al borrado del proyecto. Los catálogos de la implementación anterior se migran transaccionalmente al iniciar la base, antes de permitir el borrado, sin crear nuevos recursos ni ACU. Se rechazan archivos alterados. El mapa es histórico, no una garantía de que un recurso no pueda ser editado o eliminado posteriormente por el usuario.

En 10/2 se recuperan 25 análisis adicionales con 48 porcentajes sin coeficiente explícito (índice 0 ausente, sin otros índices económicos), clase 9 y máscara vacía. La tasa se contrasta con el BC3 y el parcial se deriva directamente del subtotal anterior, sin redondear base/100 a tres decimales. Se utiliza la modalidad histórica %prev, mientras que los porcentajes con coeficiente explícito mantienen %prev3. Se conserva la ausencia nativa, sin inventar un coeficiente.

| Revisión | Recursos residuales | ACU reutilizables | Archivados | Total |
|---|---:|---:|---:|---:|
| 12/9 | 8 | 3 | 24 | 35 |
| 10/2 | 584 | 253 | 115 | 952 |

El ensayo local scripts/validar_catalogo_92.py (blob 5c4bddcd13b43a24e838d9c59988f708677227b5) superó ambas parejas reales con los blobs de catálogo 5636f4ba, importador 45ff3b9e y motor c43af8a2, coincidentes con GitHub. Se verificaron migración de la base anterior al reiniciar, rechazo de fuente y mapa alterados, rollback, independencia del PEM, borrado real del proyecto con claves foráneas activas, reapertura de ambos originales y reutilización de los 256 ACU en otro proyecto con sus PU exactos. Se comprobó edición de una cantidad con recálculo independiente de porcentajes derivados y rechazo de duplicados incluso después del borrado del origen. No quedaron errores de claves foráneas. Se persistió en configuración la precisión de cantidades de ACU para el reinicio. Se utilizó la guarda de autenticación local no invocada descrita anteriormente. No se ha validado la interfaz gráfica ni la regresión multiplataforma de esta ampliación. Quedan 139 conceptos archivados, incluidos 16 grupos económicos con auxiliares anidados en 10/2; el resto incluye conceptos no económicos, porcentajes fuera de contexto, precios ausentes, referencias incompletas y discrepancias. Main intacta.
