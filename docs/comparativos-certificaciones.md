# Comparativos y certificaciones económicas — desarrollo experimental

Rama independiente de las PR 78, 85 y 86; no publicar los informes adicionales hasta validar la gestión y los documentos.

## Comparación

Primera entrega: comparar dos proyectos existentes de la misma moneda, con permisos del núcleo. Se leen únicamente partidas reales, no auxiliares ni capítulos acumulados. Identidad provisional: subpresupuesto (principal separado), código y unidad. Los códigos ambiguos se rechazan; si cambia la descripción se exige revisión y no se atribuye el importe al efecto precio/medición. El puente de diferencias valora la cantidad nueva con el precio anterior y obtiene el residuo del efecto precio. Se comprueba que las diferencias suman exactamente la variación del coste directo. El total con pie se muestra aparte, sin atribuir variaciones del pie a partidas.

Pendiente: correspondencia manual y trazable, instantáneas y versiones congeladas, comparativas de más de dos ofertas, homogeneización de alcances, diferencias por capítulo y recursos, exportación PDF/XLSX.

## Certificaciones

El núcleo ya registra cantidades ejecutadas por período, solapamiento de fechas y PU congelados en el cierre. La API 4 propuesta expone relaciones valoradas. Primera entrega: simulación económica en euros que exige confirmar precios de proyecto sin baja, GG, BI, coeficiente e IVA. El redondeo se realiza por línea y por período. No supone pagos anteriores; el acumulado es la suma de simulaciones por período.

Referencias del modelo: RD 1098/2001 arts. 147–149 y Ley 9/2017 arts. 240 y 243. La certificación es un abono a cuenta y no acredita recepción. Se requiere el pliego/contrato, no se imponen porcentajes de forma automática.

Pendiente antes de habilitar certificaciones económicas definitivas:
- Datos contractuales persistentes, adjudicatario, expediente, contrato, importes de adjudicación, alcance, modalidad y coeficiente verificable.
- Instantáneas económicas y de mediciones al cierre; trazabilidad y rectificaciones; copia/exportación de BD y migraciones.
- Revisión de precios según contrato; acopios, anticipos, amortizaciones, retenciones, deducciones y tributos con bases explícitas.
- Estados de emisión, aprobación y pago diferenciados; saldo contractual y certificados de cierre.
- Informes económicos, certificación final y liquidación solo después de disponer de sus datos de gestión.

La simulación no registra certificaciones, facturas, aprobación, pago ni datos ficticios.

## Complemento Informes de España 0.6.0

Añade control de mediciones y simulación económica exportables en PDF/XLSX por API 4. Las condiciones se guardan por proyecto con confirmación explícita. El acumulado se calcula período por período y se verifica contra los importes registrados. Sigue pendiente el registro contractual definitivo y la publicación en el catálogo oficial.

## Ampliación 0.7.0

API 5 para ajustes propios durante ejecución (permiso obra y comprobación de concurrencia). Añade contrato y registro histórico de resúmenes económicos por período cerrado, sin recalcular el pasado con condiciones nuevas. El registro auxiliar no es una base contable inmutable y no sustituye la instantánea completa de mediciones ni la rectificación formal.

## Ampliación 0.8.0

API 6: registro transaccional de instantáneas completas por partida, archivo independiente y consulta PDF/XLSX, exportación/importación DB y detección de alteración mediante SHA-256. No constituye todavía una certificación aprobada ni una instantánea de las planillas diarias. Los registros de 0.7.0 mantienen su resumen sin detalle histórico reconstruido.


## Ampliación 0.9.0

Movimientos documentados de modificación contractual y rectificación económica, reversión enlazada e informe de conciliación. Se conserva el contrato inicial y las instantáneas de certificación. Las rectificaciones se refieren a diferencias de base e IVA, no a cambios en las mediciones del núcleo. Pendientes: rectificación física, tramitación de modificaciones, revisión de precios, acopios, anticipos, retenciones, aprobación y pagos.

## Ampliación 0.10.0

Revisión polinómica documentada por certificación y mes, regularización de importes provisionales y definitivos, reversión enlazada, informe de revisión y conciliación con el seguimiento económico. No automatiza el derecho a revisión ni sustituye las fórmulas del expediente. Se conservan los importes originales y se evita duplicar el total reconocido.

## Ampliación 0.11.0

Catálogo completo de las 81 fórmulas-tipo de obras del RD 1359/2011 (apartados 1–8), consulta automática INE 77209, importación de órdenes BOE, serie publicada de plantas y comprobación conservadora de requisitos ordinarios del artículo 103 LCSP. Se conservan las condiciones declaradas y las fuentes de índices. No se automatizan el régimen excepcional, la demora, los contratos modificados o rectificados ni el desglose de períodos mixtos. No equivale a aprobación jurídica.


## Ampliación 0.12.0

Demora imputable (menor de los coeficientes previstos y reales, art. 104 LCSP) y revisión provisional mediante último mes completo disponible, previa confirmación documental (art. 106 RGLCAP). Regularización por diferencias y comprobación de integridad del detalle. No automatiza penalidades, régimen excepcional, períodos mixtos ni contratos modificados. Se distingue el inicio del expediente de la fecha de fin de ofertas.


## Ampliación 0.13.0

Desglose documentado de bases sin IVA por mes y tramo temporal, conciliación con la certificación original, exclusión conjunta del primer 20 % ejecutado y del plazo mínimo, conservación del desglose y régimen en cada revisión mensual, regularización sin duplicidades. No supone ejecución proporcional al tiempo. No incorpora aún contratos modificados ni revisión excepcional.


## Ampliación 0.14.0

Revisión de contratos modificados exclusivamente en unidades existentes a precios iniciales, con confirmación documental del criterio y conservación del precio inicial como referencia del 20 %. Se congela el contexto de modificaciones conocido al registrar cada revisión, sin alterar los períodos históricos. Nuevas unidades, precios contradictorios, rectificaciones económicas y régimen excepcional quedan fuera del cálculo automático.


## Ampliación 0.15.0

Revisión de unidades nuevas con precio referido a la aprobación del modificado: ámbito independiente por unidad, importe aprobado, plazo, 20 %, ejecución asignada, índices y saldo de regularización. Se comprueba la ausencia de solapamiento con otras unidades y revisiones globales. Pendientes: coexistencia de revisiones de la obra original y las nuevas unidades dentro de la misma certificación, unidades con base temporal distinta, períodos mixtos de unidades nuevas, demora imputable y revisión excepcional.


## Ampliación 0.16.0

Revisión de la obra original y las unidades nuevas dentro de una misma certificación mediante reparto documentado y conciliado. La parte nueva no computa en el acumulado original. Control de asignaciones, histórico, regularizaciones y reversiones independientes. No se clasifican partidas automáticamente y no se automatizan todavía los supuestos excepcionales ni la demora y los períodos mixtos de unidades nuevas.


## Ampliación 0.17.0

Desglose temporal de unidades nuevas por mes y plazo mínimo propio, umbral económico sobre la ejecución de la unidad y demora imputable documentada del tramo mensual (art. 104 LCSP), con revisión provisional y regularización independiente. No admite varios meses previstos o situaciones de demora distintas dentro del mismo tramo mensual. No automatiza penalidades, certificaciones que comiencen antes de la aprobación del modificado ni régimen excepcional.

## Ampliación 0.18.0

Simulación histórica del régimen excepcional RDL 3/2022: impacto de materiales admitidos superior al 5 %, fórmula de cuantía sin energía, límite del 20 % de adjudicación, índices definitivos y referencia territorial declarada. Informe independiente, sin reconocimiento de derecho ni registro de pago. No automatiza particularidades territoriales, contratos modificados, pagos a cuenta ni liquidación.


## Ampliación 0.19.0

Fórmula específica del pliego editable a partir del catálogo oficial, con ponderaciones, término fijo, identificación documental, consulta de índices oficiales y conservación en regularizaciones y revisiones del mismo ámbito. No se altera el catálogo ni se presume la legalidad de una fórmula distinta de la fórmula-tipo aplicable. La simulación excepcional sigue limitada al catálogo; calendario histórico pendiente.


## Ampliación 0.20.0

Fórmulas específicas del pliego o proyecto en la simulación excepcional y selección histórica por fecha de publicación del BOE en los flujos ordinario y de unidades nuevas. Calendario inicial de nueve trimestres (enero 2024–marzo 2026); fecha de cálculo admitida 25/10/2024–18/09/2026. Tratamiento separado de la publicación de plantas de 17/04/2026. Conserva procedencia de los índices y huellas; rechaza cálculos fuera de cobertura en modo histórico. Pendiente ampliar períodos, actualizar automáticamente el catálogo y tratar correcciones posteriores.


## Ampliación 0.21.0

Calendario histórico incorporado de 21 trimestres (enero 2021–marzo 2026), fechas de cálculo de 28/12/2021 a 18/09/2026 inicialmente. Actualización incremental por proyecto mediante la API de sumarios BOE, con confirmación documental, períodos consecutivos de hasta 31 días, conservación de eventos de publicación por índice y copia de la extensión utilizada en cada revisión. No sobrescribe registros previos; las correcciones parciales no reconocidas y ambigüedades bloquean el avance. La detección por título no garantiza exhaustividad, y el contraste de red se distingue de las pruebas locales.


## Ampliación 0.22.0

Abonos a cuenta por operaciones preparatorias y reintegros vinculados a certificaciones, con límites reglamentarios, crédito y garantía documentados, saldo por lote y conciliación auxiliar. Informe 24 (PDF/XLSX). No acredita pagos ni cancelación de garantía; revisión de precios sobre acopios/no recuperables, reversiones y plan de devolución estructurado quedan pendientes.


## Ampliación 0.23.0

Planes documentados de devolución y sus sustituciones sobre el saldo pendiente, control de reintegro anticipado, vencimientos, cancelaciones documentadas de garantía y reversiones conservadoras de abonos/reintegros sin dependencias posteriores. No se tramitan cancelaciones, ni se revierten automáticamente planes y liberaciones. Corrige las pruebas fallidas de la 0.22.0. Pendiente revisión de precios de acopios.


## Ampliación 0.24.0

Revisión de precios ordinaria sobre líquido sin IVA: obra + abonos revisables − reintegros revisables. Excluye anticipos recuperables; aplica requisitos temporales y económicos al líquido documentado, conserva los movimientos originales y bloquea cambios incompatibles con revisiones activas. Cobertura inicial: ámbito único, contrato sin modificaciones/rectificaciones, mes posterior al plazo mínimo, sin demora y abonos vinculados a relaciones valoradas. Otros casos requieren conciliación individual. No reconoce automáticamente el derecho a revisión.


## Ampliación 0.25.0

Retenciones, garantías por retención en precio, penalidades y otras deducciones documentadas, devoluciones y reversiones. Conciliación con certificaciones, revisiones y abonos, control de disponible e informe 25. No calcula ni impone penalidades, no reajusta garantías de contratos modificados, no rectifica IVA ni registra pagos.


## Ampliación 0.26.0

Cálculo auxiliar de penalidad diaria ordinaria o específica del pliego, exclusiones documentadas y múltiplos del 5 %. Reajuste de garantía por última modificación, diferencia con saldo efectivo y plazo nominal/hábil acreditado. Informe 26. No impone ni ejecuta penalidades, reajustes o devoluciones, ni automatiza la reposición de garantía ejecutada o nuevas retenciones en contratos modificados.


## Ampliación 0.27.0

Aprobaciones documentadas con líquido y huella congelados, factura única conciliada, presentación correcta y plazos nominales, cobros parciales/totales, saldos y reversiones ordenadas. Informe 27 y conciliación de cobros. No tramita documentos, ni realiza pagos, ni calcula automáticamente mora legal; regularizaciones pospago, múltiples facturas, documentos independientes, cesiones y liquidación final requieren ampliación.


## Ampliación 0.28.0

Registro atómico de rectificación económica y factura rectificativa por diferencias, conservación de cobros originales y sucesivos líquidos, saldo pendiente separado del exceso a devolver, reembolsos efectivos acreditados. No emite ni anula facturas reales; no admite todavía sustitución, revisión de precios posaprobación, compensación entre certificaciones ni nuevo vencimiento automático de deudas rectificadas.


## Ampliación 0.29.0

Intereses comerciales simples sobre principal exigible, tramos semestrales BOE 2021–2026 y cobros parciales, convenciones de días documentadas, indemnización fija de 40 euros y costes adicionales acreditados. Informe 28 con cálculo reproducible a fecha de corte. No reconoce ni contabiliza automáticamente intereses, no calcula rectificativas ni extrapola tipos posteriores.


## Ampliación 0.30.0

Medición general reconstruida desde el archivo completo, comparación por partida, excesos y defectos, límite global del 10 % para excesos documentados y diferencia de valoración a origen respecto a las certificaciones a cuenta. Plazos nominales de medición, expedición y aprobación, informe 29 y propuesta compacta reproducible. Limitado a contratos sin modificaciones/rectificaciones y precios y condiciones fijos. Pendientes revisión del adicional final, registro de aprobación/factura/cobro final y liquidación.


## Ampliación 0.31.0

Revisión auxiliar del adicional final por media aritmética de los coeficientes mensuales activos (art. 106 RGLCAP), una sola fórmula e índices base invariantes, sin ponderación por importes. Se contrasta la lista completa de meses documentados, se toma el último movimiento activo por certificación y mes y se rechazan coeficientes distintos para el mismo mes. Se separan revisión del adicional, diferencias respecto de revisión e IVA previamente reconocidos y total estimado; se identifican índices provisionales. La base revisable firmada se acredita y no puede superar el adicional en valor absoluto. El cálculo se guarda por separado con huella de la propuesta y de sus fuentes, sin registrar deuda. Integrado en el informe 29. No reconstruye meses ausentes ni automatiza la elegibilidad del adicional, la regularización aprobada o el pago; requiere recalcular si cambian las revisiones o la propuesta. Contratos modificados, ámbitos diferenciados, abonos revisables y revisión excepcional requieren conciliación independiente.


## Ampliación 0.32.0

Medición general de contratos modificados con conciliación del catálogo contractual inicial y de cada catálogo posterior archivado. Admite cambios de cantidades, unidades nuevas con precio aprobado y supresión de partidas sin ejecución. Cada modificación ha de estar aprobada entre dos períodos completos y su importe sin IVA ha de coincidir exactamente con la diferencia de valoración contractual. El informe 29 separa adjudicación inicial, importe vigente, altas y variaciones, y exceso/defecto respecto del vigente; el límite de exceso conserva como denominador el precio inicial (art. 242.4.i LCSP), sujeto a acreditación de los excesos ya consumidos. No reconstruye catálogos ausentes, modificaciones dentro de un período, varias modificaciones sin archivo intermedio, precios contradictorios posteriores, supresiones con ejecución o modificaciones revertidas. La revisión del adicional modificado por ámbitos queda pendiente.


## Ampliación 0.32.1

Revisión auxiliar diferenciada del adicional de contratos modificados: ámbito original y uno por unidad nueva identificada por modificación y código. Estimación de la base de cada ámbito desde sus PEM final y a cuenta, con condiciones archivadas; el residuo de conciliación global queda sin revisar. Lista completa de meses y bases revisables acreditadas por ámbito, medias independientes, regularizaciones y fuentes. Las revisiones originales posteriores al alta requieren reparto documentado; se rechazan códigos ambiguos, ámbitos no presentes y abonos revisables. No equivale al reparto oficial ni reconoce deuda.


## Ampliación 0.33.0

Registro histórico independiente de aprobación de la certificación final, factura y cobros parciales, con reversión documentada en orden de dependencias. La aprobación conserva base de obra, IVA, revisión definitiva conciliada o justificación de ausencia, deducciones finales no contabilizadas previamente y líquido; las huellas vinculan propuesta, revisión y fuentes económicas anteriores. Se bloquea sustituir la propuesta o revisión aprobada. El informe 30 conserva la aprobación histórica aun si cambian las fuentes, advierte de la discrepancia y distingue vencimientos nominales y acreditados. No admite revisión provisional, saldos negativos, rectificativas finales ni cálculo de intereses de la certificación final; no realiza pagos ni liquidación.


## Ampliación 0.34.0

Registro de plazo de garantía de obra (recepción total conforme y PCAP), ventana nominal de informe facultativo, incidencias, instrucciones y plazo de reparación, subsanación verificada, informe favorable o desfavorable y reversión documentada de la última actuación. Se exige informe favorable posterior a las últimas incidencias y ausencia de pendientes para identificar la fecha nominal de disponibilidad para liquidar. El informe 31 se exporta en PDF y XLSX. No devuelve garantías económicas, no reconoce pagos ni extingue responsabilidades por vicios ocultos. Ámbito: plazos de garantía expresados en meses de 1 a 120, con caso especial justificado si son inferiores a un año; no recepción parcial, ocupación anticipada o contratos sin garantía.


## Ampliación 0.35.0

Propuesta y aprobación documental de liquidación ordinaria tras el vencimiento de la garantía y el informe favorable vigente. Exige todas las certificaciones a cuenta y la final aprobadas y conciliadas. Separa importes reconocidos, cobros efectivos, pendientes y adicional de liquidación; admite diferencias documentadas con base, IVA y deducción firmados, sin cálculo automático de una nueva revisión. Conserva audiencia, referencias nominales de plazos y huella de las fuentes de reconocimiento, independiente de los cobros posteriores. Informe 32 PDF/XLSX. No ejecuta pagos, compensaciones, rectificaciones de liquidación aprobada ni devolución de garantía. El cierre y los pagos propios de liquidación quedan pendientes.


## Ampliación 0.36.0

Registro de pagos y reintegros parciales del adicional de liquidación, con justificante, control de signo y saldo y reversión del último movimiento vigente. Devolución o cancelación efectiva de la garantía definitiva en el supuesto ordinario (arts. 110 y 111 LCSP), separada del saldo de certificaciones; se exige acreditar responsabilidades depuradas y conciliación previa de las retenciones en precio. Cierre documental solo cuando las certificaciones y el adicional de liquidación quedan individualmente saldados y la garantía está resuelta. Informe 33 PDF/XLSX con instantánea histórica y aviso si cambian las fuentes. No cambia el estado del proyecto, no ordena pagos ni elimina responsabilidades por vicios ocultos.


## Comparativos: correspondencia manual (primera ampliación)

El comparador de escritorio conserva el emparejamiento exacto por subpresupuesto, código y unidad. Las partidas sin pareja pueden vincularse manualmente de una en una, aunque difieran sus códigos, descripción o subpresupuesto, si comparten unidad de medida no vacía. El usuario confirma su equivalencia técnica; no hay conversión de unidades, asignación automática por similitud ni agrupación de varias partidas. No se pueden reutilizar partidas o desplazar coincidencias exactas. Se identifican los vínculos manuales, ambos códigos y subpresupuestos y los efectos medición/precio con conciliación del coste directo. Se pueden eliminar los vínculos para restaurar las altas y bajas. Los vínculos son de sesión, no modifican proyectos ni se conservan al cambiar de oferta o cerrar el diálogo. Si desaparece una clave o entra en conflicto, se informa en lugar de recalcular silenciosamente. La persistencia versionada y las comparaciones de más de dos ofertas quedan pendientes. Esta ampliación afecta al núcleo y diálogo del programa, no al complemento descargable de informes de España.


## Comparativos: matriz simultánea de ofertas

Desde el comparador se abre «Comparar varias ofertas…», seleccionando entre dos y veinte proyectos visibles y distintos del presupuesto de referencia. Se leen todos los presupuestos en una única transacción, con moneda común y sin modificar los originales. El resumen muestra coste directo, total con pie, diferencias y recuentos de altas, bajas, descripciones pendientes de revisar y vínculos manuales por oferta. La matriz presenta cantidades, precios unitarios, importes, diferencias y estado de cada partida. Se distinguen partidas omitidas, partidas ofertadas a precio cero y adicionales no incluidas en otra oferta; los adicionales con mismo código y descripción distinta se mantienen separados. El núcleo admite vínculos por proyecto; el diálogo reutiliza los vínculos de la comparación individual abierta cuando se incluye esa oferta. Se comprueba que cada columna concilie exactamente con su propio coste directo y diferencia. El comparativo aún no homogeneiza el alcance ni recomienda adjudicación por precio. La edición simultánea de vínculos para varias ofertas, conservación de versiones y exportación quedan pendientes.


## Comparativos: homogeneización del alcance

El nuevo diálogo de homogeneización está disponible en la comparación individual y múltiple. Utiliza las mediciones del presupuesto de referencia y los precios unitarios de las partidas equivalentes de cada oferta, con el redondeo del núcleo. Los adicionales se excluyen del coste directo común y se muestran separadamente. Las omisiones no se valoran a cero: requieren precio unitario estimado y referencia explícita. Las discrepancias de descripción requieren confirmación técnica documentada, conservando el precio ofertado. Se distingue el precio cero realmente ofertado de la ausencia de oferta. El total homogeneizado solo se muestra si no quedan partidas pendientes; el subtotal parcial y el importe de referencia pendiente permanecen visibles.

El puente concilia exactamente CD original menos adicionales menos importes originales pendientes de equivalencia, más ajuste de medición y omisiones estimadas, con el subtotal valorado. Los presupuestos originales no se modifican. Las decisiones son de sesión, no se guardan al cerrar el diálogo; no se homogeneizan gastos generales, beneficio, impuestos ni conceptos del pie, no se convierten unidades, no se recomiendan adjudicaciones y no se presume equivalencia técnica de ofertas por el mero cálculo. La persistencia y exportación quedan pendientes.


## Comparativos: capítulos y subcapítulos

Se incorpora un árbol jerárquico para la comparación individual y múltiple. Los capítulos se obtienen de los títulos reales de cada subpresupuesto mediante la jerarquía de códigos usada por el cálculo del núcleo, sin inventar títulos. Se incluye un grupo explícito de partidas sin capítulo. Se muestran importes, desviación absoluta y porcentual (solo si la base no es cero), efectos de medición/precio y otras diferencias; el detalle permite inspeccionar las partidas que componen cada subtotal. El modo de referencia imputa cada pareja al capítulo base y las altas a su ubicación en la oferta. El modo original conserva ambos lados en su estructura efectiva y distingue traslados entre capítulos sin atribuirlos artificialmente a medición o precio. Los padres contienen a sus descendientes; se concilian los totales sumando únicamente raíces. Se muestran las ofertas en columnas simultáneas y se selecciona una para inspeccionar el detalle. No se aplican ajustes de homogeneización a este árbol, que compara importes originales; el desglose de recursos, conservación de versiones y exportación permanecen pendientes.


## Comparativos: recursos del presupuesto

El diálogo «Comparar recursos…» relee los proyectos autorizados en una transacción común y conserva la moneda original. Reutiliza el desglose de insumos del núcleo, incluyendo desperdicios, porcentajes y subpartidas según su expansión estándar. Agrupa por naturaleza, código (o identificador de catálogo si falta), unidad y descripción normalizada; no vincula recursos de descripción distinta por mera coincidencia de código. Se muestran cantidades, importes atribuidos, diferencias y un puente cantidad/coste unitario atribuido cuando ambos consumos son positivos y tienen unidad física. El coste unitario atribuido es el cociente entre coste directo asignado y cantidad del informe de insumos, no el precio de compra ni necesariamente el precio de cada línea del ACU. Los porcentajes no tienen consumo físico comparable. El coste directo no distribuido por el núcleo (partidas sin análisis útil, diferencias de precisión) se muestra como residuo explícito y no se atribuye a recursos inexistentes. El resumen por naturaleza concilia cada presupuesto completo; la vista de detalle permite seleccionar una oferta y filtrar recursos. Se usa la precisión de cantidades e importes del informe de insumos existente. No se modifica ningún presupuesto, no se homogeneizan consumos y no se comparan aún las líneas de cada precio descompuesto ni sus rendimientos. El guardado de instantáneas y exportación específica siguen pendientes.


## Comparativos: precios descompuestos

El diálogo «Comparar descompuestos…» lee los análisis directos de precios unitarios (ACU) de los proyectos seleccionados, conserva las correspondencias manuales de la sesión y permite inspeccionar cada partida por oferta. Muestra rendimiento, PU, suma del análisis y residuo PU menos análisis. Las líneas originales incluyen código, descripción, naturaleza, unidad, cuadrilla, cantidad neta, desperdicio, cantidad efectiva, precio elemental (o base del porcentaje), parcial y condición de subpartida. Las subpartidas no se abren en este informe para evitar sumar simultáneamente el análisis directo y sus hojas. Las equivalencias pendientes y partidas sin pareja conservan sus análisis originales, sin calcular diferencias de PU comparables. Los grupos de recursos con identidad técnica coincidente muestran altas, bajas, diferencias de parciales y el puente consumo/precio cuando hay una única línea por lado y unidad no porcentual. Las líneas duplicadas se agrupan económicamente, sin emparejarlas arbitrariamente ni atribuirles efectos individuales; se conserva el detalle original. La diferencia de PU concilia exactamente la diferencia de la suma de análisis y la diferencia de residuos; no se distribuye el residuo entre recursos. No modifica datos ni recalcula rendimientos, no atribuye causalmente los cambios de rendimiento a un precio y no compara el desglose interno recursivo de subpartidas. Las comparaciones utilizan una nueva lectura de los proyectos; la persistencia histórica y los informes comparativos exportables siguen pendientes.


## Comparativos: versiones históricas

Los diálogos individual y múltiple permiten guardar una versión de una serie identificada por nombre, así como recuperar versiones anteriores. El archivo se guarda en una tabla independiente de la base de datos, con propietario, proyecto base, numeración correlativa por serie, fecha UTC, esquema de datos y SHA-256 del contenido. Una nueva versión no modifica la anterior. Al guardar se comprueba que las partidas y totales visibles coinciden con la lectura actual; los recursos y descompuestos se obtienen en la misma transacción de guardado. Se almacenan los resultados originales, las correspondencias manuales, las decisiones de homogeneización, sus resultados y los árboles por capítulos, recursos y descompuestos. Los ajustes de homogeneización se conservan al cerrar y reabrir el diálogo de alcance dentro de la misma comparación; recalcular o cambiar las correspondencias obliga a documentarlos nuevamente.

La consulta utiliza exclusivamente las instantáneas de cálculo almacenadas, con vistas de solo lectura y comprobación de integridad; no recalcula los precios históricos con los datos vivos. El archivo es privado del usuario que lo creó, exige acceso vigente a los proyectos incluidos y no permite guardar desde una sesión de invitado. Si se elimina el proyecto base, el archivo queda sujeto a la eliminación en cascada de la base de datos; si una oferta deja de estar accesible, no se abre su versión. La huella comprueba integridad, no equivale a firma electrónica. El histórico no es una copia completa del proyecto ni permite restaurarlo o modificarlo; tampoco es un repositorio de documentos justificativos adjuntos. Exportación PDF y XLSX de las comparaciones: pendiente.


## Comparativos: exportación PDF y XLSX

Se incorpora «Exportar informe…» en las comparaciones individuales, múltiples y versiones guardadas. Se puede seleccionar resumen económico, partidas, homogeneización, capítulos, recursos, precios descompuestos o informe completo. Los informes indican presupuesto base, moneda, serie, versión y fecha UTC de captura. El informe vigente captura todas las secciones en una transacción de lectura, comprueba los datos visibles frente al presupuesto actual y no crea una versión histórica. Los informes de versiones usan exclusivamente los importes, resultados y decisiones conservados; no vuelven a consultar precios o nombres actuales para su contenido. El PDF reutiliza la plantilla apaisada del programa (formato de impresión vigente, sin incorporar metadatos de cliente o ubicación no archivados); el XLSX usa el exportador común, con códigos y referencias como texto, valores monetarios numéricos y secciones en una hoja. Los blancos representan datos no disponibles, no ceros; no se ejecutan fórmulas introducidas como texto. La generación es atómica y no modifica los presupuestos. No se incluyen todavía hojas independientes por sección ni fórmulas de recálculo de Excel. Pendientes: pruebas integrales con presupuestos reales extensos y revisión visual de la paginación.


## Comparativos: Excel dinámico para simulación

Se añade «Excel dinámico (simulación completa)» a las opciones de exportación, sin sustituir el PDF ni el XLSX estático. El libro contiene resumen, partidas, homogeneización, capítulos, materiales, mano de obra, maquinaria, subcontratas, otros recursos, descompuestos, parámetros económicos, datos de partidas, recursos originales, comprobaciones e instrucciones, más una hoja auxiliar oculta. La medición base es común a todas las ofertas. Las entradas editables se distinguen en azul claro; los códigos, descripciones y referencias se exportan como texto literal. Las fórmulas son internas y se recalculan al abrir el archivo, sin macros ni vínculos externos.

El recálculo conserva los decimales capturados de montos, mediciones y cantidades ACU, calcula consumo efectivo con desperdicio, precio unitario como suma de análisis más residuo editable, importes, diferencias, desviaciones porcentuales y efectos de medición/precio. Incluye porcentajes del ACU sobre tipos de recurso, coste directo bruto o redondeado y acumulados anteriores BC3 cuando se conoce el orden. Las partidas omitidas requieren precio estimado no negativo y justificación; las equivalencias de descripción requieren justificación técnica. Los totales homogeneizados quedan en blanco si quedan partidas pendientes.

El pie se captura por proyecto conservando el orden, bases sobre CD/subtotal/utilidad e importes fijos; estos últimos son editables, pero no se reconstruye el detalle de gastos generales. Las versiones anteriores sin reglas de pie conservan sus totales originales sin simular un total no documentado. En archivos antiguos sin orden del ACU que contiene %PREV se conservan las bases porcentuales capturadas; las precisiones no archivadas utilizan los valores por defecto. Los rendimientos y cuadrillas se muestran como datos informativos: no se reconstruyen automáticamente los consumos a partir de ellos. El resumen de recursos simulados utiliza las líneas directas de ACU y el residuo de PU y redondeo, sin expandir subpartidas; el reparto proporcional original del núcleo se conserva en una hoja separada. No se presupone que ambos repartos sean idénticos.

Se incluyen controles de conciliación de partidas, diferencias, homogeneización, capítulos, recursos y variaciones respecto al original. El libro no permite importar cambios ni modificar los proyectos de origen. Se mantiene la exportación estática como documento de referencia. Se han añadido pruebas de estructura XLSX y recálculo real con LibreOffice Calc en CI, incluyendo cambios de medición/precios, pie personalizado, omisiones y porcentajes BC3 encadenados; la compatibilidad con Microsoft Excel se basa en fórmulas estándar y todavía no se ha probado con una instalación real de Excel.


## Simulación de rendimientos y alcance normativo español

La versión ampliada captura la jornada laboral de cada presupuesto y conserva rendimientos y cuadrillas originales. Los recursos elegibles se recalculan conforme a las funciones de clasificación del núcleo: consumo horario = cuadrilla × jornada / rendimiento; consumo diario = cuadrilla / rendimiento. Partidas globales/alzadas, subpartidas y porcentajes permanecen en modo directo. Se conserva el consumo original mientras no cambien sus parámetros; si el rendimiento cambia y no hay cuadrilla positiva, no se presume una cuadrilla. Cuando se cambian parámetros sin disponer de rendimiento/jornada válidos, se conserva la cantidad directa y se registra una alerta. La jornada desconocida de una versión antigua debe introducirse explícitamente. La edición de desperdicios respeta la clasificación de recursos del núcleo.

El cálculo de rendimientos no es una fórmula impuesta por la legislación española. En obra pública, [art. 130 RGLCAP](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a130) distingue costes directos e indirectos, sin IVA, y exige justificar el porcentaje uniforme de indirectos salvo gastos valorados en partidas propias. [Art. 131 RGLCAP](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a131) define el PEM, gastos generales de estructura, beneficio e IVA del régimen aplicable. La suma de unidades de obra es PEM si contiene todos los costes pertinentes, no necesariamente coste directo. El simulador reproduce el pie capturado; no certifica el cumplimiento de los porcentajes, la justificación de indirectos, los precios de mercado, los costes salariales ni el contenido exigible del proyecto por los [arts. 100, 102 y 233 LCSP](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902). Las estimaciones de omisiones no son ofertas contractuales.

### Comprobación nativa en Microsoft Excel

Las pruebas de recálculo se ejecutan normalmente con Calc. En una sesión interactiva de Windows con Microsoft Excel de escritorio instalado y activado, instalar las dependencias del repositorio y pywin32, y ejecutar en PowerShell desde la raíz de la rama:

```powershell
python -m pip install -r requirements.txt pytest pywin32
$env:QT_QPA_PLATFORM = "offscreen"
$env:VALIDAR_EXCEL = "1"
python -m pytest tests/test_comparativos_certificaciones.py -k excel_dinamico -v -s
```

La prueba abre cada libro generado en una instancia independiente de Excel COM, deshabilita macros y actualización de vínculos, fuerza CalculateFullRebuild, guarda una copia y comprueba sus valores calculados con openpyxl. Si no hay Excel real disponible no se sustituye por Calc bajo VALIDAR_EXCEL. Se imprime versión y compilación. No se recomienda automatizar Office como servicio desatendido; esta prueba es para una sesión de escritorio autorizada. Hasta ejecutar estas pruebas en Excel no se puede afirmar validación nativa de Microsoft.


## Comparativos: revisión económica para España

El Excel dinámico incorpora cinco hojas de revisión específica («España - presupuesto», «España - costes», «España - indirectos», «España - mano de obra» y «España - criterios»). No altera el presupuesto original ni impone el régimen público a todos los proyectos. El régimen se selecciona expresamente: sin definir, público art. 131 RGLCAP, público de otro régimen o privado. Se propone clasificar las líneas físicas ordinarias como directas; las líneas porcentuales, subpartidas y residuos requieren revisión. Los componentes mixtos permiten declarar una porción indirecta, con referencia. Los residuos de PU no nulos, incluyendo partidas sin ACU, requieren documentación incluso cuando se clasifiquen como directos. Los importes negativos se dejan pendientes de revisión. No se adicionan nuevamente los indirectos ya incluidos en el PU. Se muestra el importe pendiente y se exige confirmar clasificación y ausencia de IVA dentro de los precios unitarios antes de identificar el PEM clasificado.

El contraste del porcentaje común de indirectos se realiza por unidad de obra, con redondeo del núcleo; las partidas propias requieren referencia específica. El modelo GG + BI + IVA parte de ese PEM y conserva por separado el total del pie original y su diferencia. Los porcentajes capturados se precargan solo si existe una regla inequívoca del tipo y código esperado. El contraste ordinario del art. 131 verifica GG entre 13 y 17 y BI 6, sin determinar por sí solo si ese régimen es aplicable. La fiscalidad y las excepciones requieren comprobación documental. Se identifica un PBL **modelo** exclusivamente para el presupuesto base público, nunca para una oferta. El modelo no calcula valor estimado del contrato ni sustituye los documentos de licitación. Los costes salariales se contrastan con referencias aportadas de convenio, categoría y coste comparable por unidad; no se incluyen tablas salariales inventadas ni se certifica el cumplimiento del convenio. Se incluyen referencias para la documentación de mercado y desglose de proyecto, así como controles de pendientes y conciliación.

Las fórmulas son estándar y se incorpora un caso de recálculo real en Calc (CD 95, CI 8, PEM 103; GG 13%, BI 6%, IVA 21%; total 148,31). La ejecución nativa de Microsoft Excel sigue dependiendo de disponer de una sesión interactiva de Windows con Excel instalado. El control es una ayuda documental y económica, no una declaración de conformidad jurídica. Fuentes: arts. 130 y 131 del RD 1098/2001 y arts. 100, 102 y 233 de la Ley 9/2017.


## Comparativos: referencias salariales españolas

El Excel dinámico contiene dos nuevas hojas. «España - mínimos estatales» incorpora las 55 referencias anuales (11 niveles II–XII, ejercicios 2022–2026) del art. 53.2 del VII Convenio General del Sector de la Construcción, según el acuerdo 3 de la Resolución de 24/11/2025 (BOE-A-2025-25234, publicada el 10/12/2025; convenio 99005585011900). Son remuneraciones mínimas anuales a jornada completa computando todos los conceptos, no tarifas horarias, ni tablas provinciales, ni costes de empresa. No se extrapolan a 2027, a otros sectores ni a categorías sin correspondencia documentada.

«España - coste horario» registra ámbito, convenio, categoría, ejercicio, publicación territorial, retribución salarial anual (pagas incluidas), percepciones extrasalariales, cotizaciones empresariales, pensiones, otros costes, fuente y horas efectivas anuales. Calcula coste empresarial anual y coste por hora. La selección de un mínimo estatal es opcional, explícita y exige coincidencia del ejercicio; el contraste es aritmético. Para enlazar ese cálculo con la comparación de un recurso debe confirmarse la equivalencia de unidad y alcance y disponer de referencias completas; no convierte divisas ni jornadas automáticamente. Se conserva el método manual anterior. No se inventan tablas provinciales, tipos de cotización, bonificaciones o correspondencias de categorías. El catálogo es una captura versionada y no se actualiza automáticamente en el archivo exportado. Quedan pendientes la incorporación de tablas territoriales oficiales, la detección de publicaciones nuevas y su validación por ámbito y vigencia.

Fuente: https://www.boe.es/diario_boe/txt.php?id=BOE-A-2025-25234 (acuerdo 3). Las pruebas usan importes empresariales ficticios identificados como datos de prueba, sin atribuirles naturaleza normativa.


## Contraste con proyecto público real: Landaben–Arazuri-Orkoien

Se añade una prueba de regresión del resumen publicado del proyecto de reposición de viales de acceso a los polígonos (Gobierno de Navarra, documento 4, diciembre de 2024, apartados 4.3.3 y 4.3.4; expediente 8388_0005-CP01-2025-000024).

Fuente del anuncio y BC3: https://hacienda.navarra.es/sicpportal/mtoAnunciosModalidad.aspx?Cod=2503310900192BA02875
Fuente del presupuesto: https://obraspublicas.navarra.es/documents/8789247/45072411/DOC%2B4_PRESUPUESTO%2Brev2B.pdf/77d96475-9f05-ce91-3b01-7a75898b0eb6?t=1741951417725

El caso agrega ocho capítulos con importe (no reconstruye sus partidas ni sus descompuestos), conserva GG 10 %, BI 6 % e IVA 21 % y contrasta PEM 5.959.081,44 €, PEC sin IVA 6.912.534,47 € y PBL con IVA 8.364.166,71 €. Se selecciona «Pública otro régimen» como hipótesis de revisión, sin emitir una conclusión jurídica acerca del 10 %; debe verificarse el régimen foral y el pliego. El libro deja pendiente la clasificación CD/CI sin descompuestos documentados. El anuncio indica además un valor estimado distinto (8.295.041,36 €), que no se confunde con el PBL ni se deduce automáticamente.

Se incluye una prueba optativa del BC3 completo: descargar `PC-1 PRESUPUESTO_rev 2.bc3` del anuncio oficial, indicar su ruta en la variable `LANDABEN_BC3` y ejecutar `python -m pytest tests/test_comparativos_certificaciones.py -k landaben_bc3_integro -v -s`. La prueba importa dos copias, compara el PEM y total oficiales, genera el libro dinámico y verifica el recálculo y la conciliación. No se confunde la prueba del resumen con la del fichero íntegro. Si la descarga no está disponible, queda omitida la prueba íntegra. Las dos copias se emplean para contraste de identidad, no representan ofertas reales.


## Segundo contraste íntegro: Urbanización Plaza Ciudad de la Justicia, Alicante

Expediente 45/19. El presupuesto municipal firmado de junio de 2016, p. 62, recoge PEM 697.444,60 €, GG 90.667,80 €, BI 41.846,68 €, PEC sin IVA 829.959,08 €, IVA 174.291,41 € y total 1.004.250,49 €. El pliego de licitación de 2019 confirma esos importes globales. La nota de descarga del modelo BC3 advierte expresamente de posibles diferencias según la precisión de mediciones y precios; se toma el PDF firmado como referencia, sin alterar los importes importados para hacerlos coincidir.

Fuentes:
- Proyecto y documentación municipal: https://www.alicante.es/es/noticias/urbanizacion-plaza-ciudad-justicia
- Presupuesto firmado: https://www.alicante.es/sites/default/files/documentos/noticias/urbanizacion-plaza-ciudad-justicia/2-presupuesto-jgl-19072016.pdf
- Fichero BC3 publicado: https://www.alicante.es/docs/contratacion/Ciudad_Justicia_BC3.zip

La prueba `test_excel_dinamico_alicante_bc3_integro` lee los decimales de medición del BC3, importa dos copias, cuenta partidas y líneas de análisis, conserva sus precios y cantidades, aplica el pie firmado (13/6/21) y verifica la identidad, el recálculo inicial y una variación de medición contrastada con el núcleo. El límite de aceptación de las cifras recalculadas es inferior a medio céntimo. Comprueba los importes oficiales al final y no oculta diferencias. La copia modificada es una simulación, no una oferta presentada. La prueba es optativa en la regresión general mediante `ALICANTE_BC3`. El flujo independiente `validar-bc3-alicante.yml` intenta descargar el ZIP por HTTPS, verifica su tipo y que contiene exactamente un BC3, registra huellas SHA256 y ejecuta la prueba con Calc. Una descarga fallida o un descuadre producen fallo explícito en dicho flujo, sin declarar validada una fuente que no se ha podido obtener. No se redistribuye el fichero oficial.

Alternativa localizada: obras de urbanización de Artomaña (Álava), expediente Artomaña 01/2020, 999.709,87 € sin IVA y 1.209.648,94 € con IVA. El anuncio contiene el BC3 17-028-ARTOMAÑA_REV04 y el proyecto; su portal muestra una pantalla intermedia de descarga. Fuente: https://www.euskadi.eus/web01-tramite/es/contenidos/anuncio_contratacion/expjaso26978/es_doc/es_arch_expjaso26978.html. No se ha ejecutado la prueba de este archivo.


### Resultado obtenido y ampliación del contraste de Alicante

La ejecución [49339969574](https://github.com/jgraciar/ingepresupuestos/actions/runs/49339969574), sobre la revisión `2ccec1d422f06d4cee804d9fee9e0e5e6db65f49`, descargó y validó el ZIP oficial. SHA256: `07b7afa5ec28f2a73c8a93f3b5992e6c4e0a4a06ae8e88f8f108fa5dcc171324`. Resultado: 152 partidas de presupuesto, 152 ACU, 213 insumos, 59 partidas con mediciones, 11 auxiliares; 163 registros de partida no título y 862 líneas de ACU en la base de datos importada. Precisión de medición: 3 decimales. PEM 697.444,60 € y PBL 1.004.250,49 €, sin diferencia frente al PDF firmado. Pasó también el contraste con Calc de una modificación de medición. La ejecución citada precede a la reducción posterior de tolerancia de recálculo a menos de medio céntimo; no se atribuye esa tolerancia estricta retroactivamente.

Se amplía el flujo con la huella fija de la fuente y una prueba de integración que importa tres copias de ese BC3: referencia, escenario A (cambio de medición) y escenario B (cambio de PU). Se contrasta el resultado de la matriz de ofertas con las comparaciones individuales, se archiva una versión, se modifica después la referencia y se comprueba la conservación del histórico. El libro dinámico debe recalcular ambas ofertas al cambiar la medición base; se contrasta con el núcleo con tolerancia inferior a medio céntimo. También se genera el informe completo estático en PDF y XLSX de la versión conservada; se comprueba ausencia de fórmulas en el XLSX estático, orientación apaisada y texto no vacío en cada página del PDF. Se guardan imágenes de primera, central y última página para revisión visual, además de los informes y un JSON con resultados. Las imágenes no equivalen a revisión humana de todas las páginas. Los escenarios son ficticios, no ofertas reales. La validación con Excel de escritorio sigue siendo independiente de estas pruebas con Calc.


### Resultado de la comparación múltiple y nuevo informe de diferencias

Ejecución [49342006257](https://github.com/jgraciar/ingepresupuestos/actions/runs/49342006257), revisión `d26feff1702768286e5d118675fd47dd32c64c60`: dos pruebas íntegras superadas, incluido el contraste estricto al céntimo. Referencia 697.444,60 €; escenario de medición 697.447,18 € (+2,58 €), total 1.004.254,19 €; escenario de PU 698.616,85 € (+1.172,25 €), total 1.005.938,40 €. La medición base modificada en el simulador produce 697.449,76 € en ambas comparaciones, y sus diferencias quedan en −2,58 € y +1.167,09 €, respectivamente, igual que en el núcleo. El archivo previo se conserva. El informe estático completo tiene 394 páginas; se verificaron automáticamente texto no vacío y orientación de todas y se inspeccionaron muestras renderizadas. No se afirma una revisión visual de las 394 páginas.

Para facilitar una revisión operativa se añade «Informe de diferencias y alertas» (PDF/XLSX), seleccionado por defecto en el diálogo; el completo se conserva. Incluye resumen, recuento de estados y conciliación sobre toda la captura, partidas con cambios o alertas, alcance y referencias, capítulos afectados, recursos con cambios o sin desglose, variaciones y residuos de análisis y diferencias en las reglas del pie. No elimina una diferencia por ser de importe cero; conserva altas/bajas, cambios compensados, discrepancias de descripción, unidades vacías y correspondencias manuales. Las descripciones idénticas se imprimen una sola vez. Las tablas parciales indican omisiones de filas y remiten al informe completo para detalle original; no se usan sus filas filtradas como totales de oferta. La prueba de Alicante exige que el informe compacto ocupe menos de un tercio de las páginas del completo y guarda ambos PDF/XLSX y muestras de páginas.


### Presentación del libro de simulación y resultado del informe compacto

Ejecución [49343652798](https://github.com/jgraciar/ingepresupuestos/actions/runs/49343652798): dos pruebas reales de Alicante superadas; el informe completo tiene 394 páginas y el informe de diferencias 7 (reducción del 98,2 % en ese escenario, no una garantía de tamaño en cualquier obra). Se mantiene la exportación completa para consultar los datos omitidos en el informe compacto.

El XLSX dinámico incorpora una hoja Inicio con enlaces internos a las hojas visibles y retorno al índice desde el título de cada hoja. Las entradas de simulación se identifican en azul y se desbloquean; las fórmulas, datos congelados e identificadores se bloquean. La protección de hoja y estructura es sin contraseña, únicamente para evitar modificaciones accidentales. Se permite filtrar y consultar celdas, no ordenar, insertar o eliminar filas/columnas: los enlaces entre hojas utilizan posiciones. No constituye protección criptográfica ni impide que alguien desproteja el libro. Los controles de identidad tienen estado OK/REVISAR; las variaciones frente al original se identifican como modificaciones, no errores. El resumen incluye estado de conciliación, número de controles de variación afectados y cobertura del alcance (completa, estimada o pendiente). Se añaden formatos condicionales para alertas y pendientes, y pruebas de enlaces, protección, fórmulas y recálculo. Las hojas muy anchas no se comprimen en una sola página de impresión: se recomienda el PDF estático para imprimir. La validación interactiva en Microsoft Excel sigue pendiente.


## Cierre de la fase de exportación: candidato integrado y Excel nativo

El candidato integrado de la revisión `4a58c9d1e6c83ea7699f031fc1fd0da4acc15c5b` ([ejecución 49345894423](https://github.com/jgraciar/ingepresupuestos/actions/runs/49345894423)) ha superado las pruebas de Windows (351 aprobadas, 12 omitidas: 7 recálculos Calc sin Calc instalado, 3 pruebas con ficheros externos no suministrados y 2 contrastes externos opcionales) y los dos contrastes íntegros de Alicante con Calc en Linux. La regresión completa del núcleo aún debe terminar antes de dar el candidato por validado. La prueba Windows no ejecuta Microsoft Excel.

Se añade `scripts/validar_excel_comparativos.ps1` para la ejecución de escritorio de las 10 pruebas del Excel dinámico (incluido BC3 real de Alicante individual y múltiple; excluye Landaben íntegro, cuyo fichero no está disponible). Descarga o acepta el ZIP original de Alicante, comprueba su SHA256 fijo, fuerza VALIDAR_EXCEL=1 sin fallback a Calc, exige ausencia de pruebas omitidas y conserva JUnit, registro con versión/build de Excel y documentos de evidencia. En PowerShell, con el entorno Python del proyecto ya preparado:

```powershell
python -m pip install pytest pywin32 pypdfium2
& .\scripts\validar_excel_comparativos.ps1
```

Puede suministrarse `-AlicanteBC3` con el ZIP original y `-Python` con la ruta del intérprete del entorno virtual. El directorio de evidencias se indica al finalizar y puede especificarse con `-EvidenceDirectory`. El script no instala Office, no necesita una base de producción ni cambia los presupuestos del usuario: las pruebas usan bases temporales. No se ha ejecutado todavía en una instalación autorizada de Microsoft Excel. No considerar cerrada esa validación por aprobar Windows o Calc.

La reimportación de XLSX modificados queda expresamente excluida del alcance del desarrollo. El Excel dinámico es un documento de simulación independiente; sus cambios no se trasladan al presupuesto del programa.


### Regresión general del candidato integrado

La ejecución 49345894423 terminó con 2.124 pruebas superadas, 16 fallidas y 15 omitidas en Linux. Windows y Alicante superaron sus pruebas. No se generó el paquete integrado. Los fallos afectan a metadatos del gestor de complementos, traducciones, edición de índices INEI, una prueba de auxiliares que aún prohibía el anidamiento, legibilidad/extracción de PDF, paginación y paralelización de informes. Se añadieron la imagen y traducciones del complemento, 92 cadenas por idioma, ancho mínimo del editor, prueba de anidamiento con rechazo de ciclos, fuentes reales para los módulos PDF afectados y diagnóstico de procesos PDF. No se reducen las tolerancias económicas ni se omiten las pruebas fallidas. La ejecución 49352309061 contrasta los módulos afectados; la regresión general deberá repetirse antes de publicar.


## Revisión de cierre de las fases iniciales

Se distingue la evidencia ya obtenida de las comprobaciones pendientes en el
candidato más reciente. No se repiten desarrollos superados ni se extrapola
un resultado a otra revisión del código.

- La ejecución [49375877654](https://github.com/jgraciar/ingepresupuestos/actions/runs/49375877654)
  superó regresión general, contraste íntegro de Alicante, pruebas Windows y
  distribución conjunta de comparativos y certificaciones.
- La ejecución [49397546030](https://github.com/jgraciar/ingepresupuestos/actions/runs/49397546030)
  superó 2173 pruebas de regresión, con 15 omitidas, y los contrastes y
  compilaciones experimentales de las fases 1 a 5.
- La ejecución [49400251348](https://github.com/jgraciar/ingepresupuestos/actions/runs/49400251348)
  contrastó las fuentes oficiales y el BC3 íntegro de Landaben. El PEM y los
  ocho capítulos con importe conciliaron con las referencias oficiales al
  aplicar tres decimales de medición; con dos decimales, el PEM difería
  en 4,99 euros.
- La ejecución [49405038586](https://github.com/jgraciar/ingepresupuestos/actions/runs/49405038586)
  superó las comprobaciones adicionales de Windows con Calc, fuentes en
  línea y presupuestos originales.
- Se recupera el diagnóstico de precisión por capítulo de Landaben, que
  faltaba en la revisión financiera posterior. Se exige igualdad de importes
  antes y después de guardar y conciliación con los ocho capítulos oficiales
  cuando se utiliza la precisión declarada.
- El flujo `cierre-fases-iniciales.yml` verifica todo ello sobre la misma
  revisión, sin publicar ni modificar la rama principal. Las pruebas de
  fuentes y los contrastes obligatorios no pueden omitirse.

### Pendientes y límites

La comprobación de escritorio con el motor de cálculo propietario no se
considera superada por las pruebas con Calc; queda pendiente de un entorno
autorizado. Se excluye definitivamente reimportar cambios de las hojas de
simulación. Las tablas salariales territoriales, sus fuentes y vigencia
requieren incorporación y contraste propios. La gestión contractual ordinaria
está implementada hasta el cierre documental; las variantes no admitidas,
incluidas rectificaciones posteriores al cierre, devoluciones excepcionales
de garantías, garantías mixtas y mora de la certificación final, se mantienen
como limitaciones expresas, no como prestaciones validadas.

Orden de trabajo: cierre de comparativos y certificaciones y sus pruebas;
revisión de las fases 1 a 5; análisis financiero completo; importación de
formatos nativos; modelos de administraciones públicas; editor de informes
en último lugar. La publicación conjunta requiere validación de la revisión
definitiva.


### Referencias territoriales ampliables mediante datos

Se incorporan 160 referencias territoriales de construcción: Alicante (28),
Valencia (22), Castellón (22), Murcia (34) y Sevilla (54), ejercicios 2025 y
2026, además de las 55 referencias mínimas estatales previamente disponibles.
Murcia utiliza la subsanación del BORM de 15/06/2026, anuncio 2844.
Sevilla se obtiene del BOP 35 de 20/02/2026, CVE BOP-SE-2026-035033. Se
excluyen los grupos de formación y los que incluyen categorías sujetas a
edad. El anuncio de Sevilla no contiene cómputo anual individual ni tabla
individual de pensiones; estos campos permanecen vacíos, sin estimarlos.

El fichero `resources/salarios_territoriales/sevilla-2025-2026.json` es un
ejemplo real del esquema declarativo 1. Los paquetes se incluyen como datos
en la distribución. Para incorporar nuevas referencias locales, preparar un
JSON según dicho esquema, cotejar cada importe y unidad con el documento
publicado y comprobar su estructura:

    python scripts/validar_catalogo_salarial.py ruta/al/catalogo.json

Una vez revisado, copiarlo al subdirectorio `salarios_territoriales` de
`USER_DATA_DIR` (directorio de datos del usuario de la instalación).
Al generar una nueva simulación se incluyen los paquetes locales; las
exportaciones existentes no cambian. No se admiten identificadores
duplicados, importes negativos, campos desconocidos ni horas anuales sin
fuente declarada. Las referencias nuevas deben tener IDs propios, incluso
cuando documenten una corrección de un ejercicio previo; no se modifica
silenciosamente una referencia anterior. La comprobación de estructura no
certifica autenticidad, vigencia o procedencia jurídica de los datos
declarados. No se descargan ni ejecutan los documentos enlazados, ni se
reimportan hojas de cálculo. No hay todavía asistente gráfico de instalación
ni detección automática de nuevas publicaciones.

El catálogo conserva el ámbito, código REGCON, ejercicio, categoría y
fuentes. Se separan los pluses extrasalariales de transporte y suplidos.
No se extienden las tarifas de horas extraordinarias a categorías agrupadas
en la tabla base cuando el anuncio no las asigna a todas. El contraste anual
permanece pendiente si no hay cómputo publicado.


### Ampliación territorial de Andalucía

El catálogo distribuido contiene 363 referencias territoriales y 55 mínimos
estatales. Las ocho provincias andaluzas cuentan con referencias:
Sevilla (54), Granada (22), Málaga (42), Almería (36), Cádiz (11),
Córdoba (28), Jaén (32) y Huelva (32). Cádiz incluye únicamente 2025;
el calendario publicado para 2026 no sustituye a su tabla retributiva.

Las fuentes, ejercicios, conceptos y limitaciones se conservan en cada
paquete JSON. En Córdoba no se infiere la aportación anual a pensiones
a partir de componentes ni se presupone el resultado de la subsanación.
Huelva utiliza la recopilación de CCOO de las tablas de febrero y la
corrección de pensiones de marzo de 2026, contrastada con una segunda
reproducción de la subsanación; el original del BOP no se ha podido
consultar directamente. Las tarifas diferenciadas de horas extraordinarias
no se convierten en una única tarifa genérica. Los campos no documentados
quedan vacíos; el contraste anual no se activa con datos parciales.

Se amplían las pruebas de recuento, unicidad, valores representativos,
ausencia de cómputo anual y trazabilidad. La incorporación de datos
no equivale a superar la regresión integral, que debe verificarse en
la revisión final del candidato.


### Revisión documental de los pendientes de Andalucía y estrategia de actualización

Fecha de contraste: 15/12/2026. Se mantienen 363 referencias territoriales
y 55 mínimos estatales. No se asigna un ejercicio 2026 a una tabla de 2025.

* Cádiz: la consulta pública REGCON 11000735011981 muestra, como trámite
  posterior al acuerdo de 05/01/2026, una mediación publicada el 30/06/2026.
  El complemento específico de operadores de grúas torre de 13 EUR por día
  trabajado, con efectos desde 01/01/2026, no es una revisión general de
  la tabla. Queda fuera del catálogo ordinario; no se ha localizado tabla
  provincial general 2026. Fuente: BOP 123/2026.
* Córdoba: BOP 132/2026, anuncio 2338, pp. 10460-10461, incorpora los
  cuadros de pensiones de 2025 y 2026 por conceptos. Se conservan en las
  notas individuales de 28 referencias, sin sumarlos como aportación anual.
  Su cálculo anual exige datos de devengo y unidades de aplicación.
* Sevilla, Córdoba, Jaén, Málaga y Almería: se incorporan las 1736 horas
  ordinarias anuales para 2026, con fuente de calendario y advertencia de
  que no equivalen a horas productivas reales. Málaga: la corrección del
  06/02/2026 afecta al anexo de distribución, no a la cifra del acuerdo.
* Huelva: cotejadas las aportaciones anuales de 2025 y 2026 con el anexo III
  de la copia del BOP 56/2026, alojada por un tercero; consta CSV. Los
  valores coinciden. Continúa pendiente el cotejo directo de la tabla
  salarial de febrero y su calendario.
* Murcia: no se ha localizado calendario sectorial provincial para 2026.
  No confundir con el de derivados del cemento. El artículo 71 del VII
  Convenio General (BOE-A-2023-19903) fija 1736 horas ordinarias anuales
  durante su vigencia; no sustituye un calendario territorial ni la
  estimación empresarial de horas productivas.
* Las tablas parciales que no publican total anual no se transforman
  automáticamente en salario anual. Tampoco se calculan cotizaciones,
  antigüedad, complementos personales, tipos de contrato ni horas productivas
  mediante presunciones. No se considera completa la cobertura nacional.

Fuentes de detección: consulta pública de REGCON por código
(`https://expinterweb.mites.gob.es/regcon/pub/consultaCodigoMapas?convenioMapa=CODIGO`),
BOE API oficial para disposiciones estatales
(`https://www.boe.es/datosabiertos/api/api.php`) y sumarios de los boletines
territoriales, con adaptadores específicos. No se ha identificado una API
pública documentada de tablas salariales normalizadas de REGCON. Los
metadatos de vigencia de un expediente registral no son necesariamente
los efectos económicos de sus tablas. Una corrección puede figurar como
acuerdo parcial, modificación o incluso no aparecer como nuevo trámite.

Prototipo de detección registral (no instalador ni actualizador automático):

    python scripts/vigilar_convenios.py --salida regcon-inicial.json
    python scripts/vigilar_convenios.py --anterior regcon-inicial.json --salida regcon-nuevo.json

Opcionalmente, `--codigo` repetible restringe los convenios consultados.
Se consulta únicamente la primera página visible de cada código. Se
detectan altas y cambios de filas, pérdidas de la ventana visible y errores
de consulta. Una pérdida de fila no significa derogación. Si se pierde el
ancla común con la captura previa, se requiere revisar paginación.
No se sobrescribe la captura anterior ni se modifica el catálogo. Las
pruebas locales usan HTML sintético con la estructura observada; queda
pendiente probar el cliente contra REGCON real en ejecución y desarrollar
paginación/adaptadores BOP.

Arquitectura de actualización propuesta: tarea periódica centralizada que
detecte novedades por código y boletín; descarga de documentos identificados
con URL, fecha, referencia, CSV y SHA-256; revisión humana de categoría,
unidad, fecha de efectos y cifras; generación de JSON, diferencias y pruebas;
publicación de un catálogo versionado con manifiesto firmado por el proyecto.
El complemento comprobará dicho manifiesto antes de instalar una versión,
conservará la versión anterior y no modificará presupuestos, certificaciones
ni simulaciones históricas. Las futuras correcciones tendrán relación explícita
de sustitución y fecha de efectos; no basta con generar otro ID, pues podría
seguir seleccionándose el anterior. Falta implementar esta gestión de
versiones, el instalador gráfico y el seguimiento periódico. El detector
por sí solo no acredita autenticidad ni garantiza cobertura completa.


### Versiones documentales y sustitución de referencias salariales

Se amplía el esquema declarativo 1 con dos campos opcionales por fila:
`sustituye` (ID de la referencia anterior) y `efectos_desde` (fecha ISO
AAAA-MM-DD del ejercicio). Una corrección debe tener ID propio, fecha de
efectos documentada y publicación posterior, sin cambiar provincia, código
de convenio, ejercicio, categoría/régimen ni sector. No se admiten
referencias huérfanas, bifurcaciones ni referencias paralelas de un mismo
ámbito sin relación explícita. La ordenación de los ficheros no determina
la prioridad.

Se conservan todas las versiones. El selector anual de las nuevas
exportaciones utiliza la última publicación conocida a la fecha local
de exportación. Si una corrección tiene efectos desde el 1 de enero,
sustituye la referencia anterior; si comienza en otra fecha, el ámbito
queda excluido del contraste anual automático. Las referencias heredadas
sin fecha de efectos conservan el ejercicio declarado, pero no se presume
su fecha jurídica de entrada en vigor.

La API `catalogo_territorial_versionado()` permite consultar las versiones,
seleccionar referencias anuales a una fecha de conocimiento y consultar
una fecha económica con otra fecha de conocimiento explícita. La consulta
por fecha económica exige efectos documentados. No se prorratean salarios,
ni se convierten tramos en totales anuales.

La hoja «España - historial salarial» de cada nueva simulación conserva
las filas, su antecedente, fecha de efectos y estado de selección anual.
No alimenta las fórmulas del contraste salarial. Los Excel ya generados,
los presupuestos y las certificaciones no se reescriben. La reexportación
de un comparativo emplea el catálogo disponible al exportar; todavía no
constituye una restauración reproducible de un paquete histórico firmado.

Se añaden pruebas de retroactividad, modificación parcial, fechas
desconocidas, cadenas inválidas y rechazo en Calc de un identificador
sustituido. Sigue pendiente el instalador de paquetes firmados con
versiones persistentes y restauración explícita de un catálogo anterior.


### Paquetes salariales firmados y almacén local

El formato de paquete 1 consiste en un manifiesto JSON canónico, un
inventario de catálogos con tamaño y SHA-256, una firma Ed25519 del
manifiesto con separación de dominio, y los catálogos declarativos en
Base64. Se reutiliza `cryptography`, dependencia existente. El lector
limita tamaños, nombres de archivo y número de documentos, rechaza
claves JSON repetidas, inventarios incompletos, claves ajenas, firmas
inválidas, modificaciones y referencias duplicadas. No admite rutas
relativas, código ni macros. La clave pública se proporciona por un canal
de confianza independiente del paquete.

La clave privada de publicación debe pertenecer al responsable del
proyecto, mantenerse fuera del repositorio y no incluirse en la
distribución. No se ha generado ni provisionado una clave de producción.
La firma acredita la procedencia e integridad del paquete, no la
aplicabilidad jurídica de los datos.

Preparación desde las fuentes, utilizando un PEM Ed25519 privado cifrado:

    python scripts/paquete_salarial.py crear --version 1 --publicado AAAA-MM-DD --clave-privada privada.pem --salida paquete.json actualizaciones/*.json
    python scripts/paquete_salarial.py verificar --clave-publica clave-publica.pem paquete.json

Sustituir AAAA-MM-DD por la fecha real de publicación. La contraseña
de la clave privada se solicita interactivamente; no se pasa en la línea
de comandos. Los documentos del paquete son ampliaciones acumulativas
de la base distribuida, no una copia de los catálogos ya incluidos.
Las correcciones conservan un ID nuevo y el vínculo de sustitución.

Instalación local desde el código fuente: provisionar previamente
`USER_DATA_DIR/salarios_paquetes/clave-publica.pem` con la clave pública
auténtica, comprobando su huella mediante un canal independiente. Después:

    python scripts/paquete_salarial.py instalar paquete.json
    python scripts/paquete_salarial.py versiones
    python scripts/paquete_salarial.py restaurar 1

La instalación valida la firma y los catálogos frente a la base
distribuida y las ampliaciones locales. El paquete se archiva por número
de versión y SHA-256. Una actualización debe superar el número de la
última versión archivada y conservar byte a byte todos sus catálogos.
La activación utiliza un puntero sustituido atómicamente; restaurar una
versión es una acción explícita. Si hay una actualización interrumpida,
se conserva el paquete anterior y se requiere revisar el almacén; no se
elimina un bloqueo existente automáticamente. Las nuevas exportaciones
leen y verifican el paquete activo. Una clave ausente o un paquete
alterado impide utilizarlo: no se vuelve silenciosamente a otra tabla.
No se modifica la base de presupuestos ni los archivos ya generados.

Quedan pendientes la clave de publicación oficial, el canal de
distribución y rotación de claves, la descarga desde una ubicación
autorizada, la interfaz gráfica y la migración explícita de paquetes
cuando una versión futura del programa incorpore referencias ya
distribuidas por separado. Actualmente se rechazan duplicidades con la
base incluida. La restauración selecciona un paquete anterior dentro de
la base compatible instalada; no reconstruye una versión antigua del
programa. No se afirma protección frente a un atacante con control
completo del directorio local y de su ancla de confianza.

Las pruebas usan claves generadas para cada ensayo y referencias
sintéticas, no una identidad de publicación real. El flujo
`validar-paquetes-salariales.yml` ejecuta las pruebas aisladas de
versionado, firma, almacén y detector REGCON en Linux y Windows, además
de las regresiones integrales existentes. No publica versiones.


### Actualizador gráfico y origen de descarga

El gestor de complementos incluye el acceso «Catálogo salarial de España»,
reservado a administradores y deshabilitado en modo seguro. Permite comprobar
un archivo local, consultar el paquete publicado en un origen configurado,
examinar versión, fecha, huellas e inventario, instalar mediante confirmación
y restaurar una versión archivada. Comprobar o descargar no activa nada.
La instalación vuelve a comprobar la firma, el catálogo base y el historial.

El origen se configura por separado en
`USER_DATA_DIR/salarios_paquetes/origen.txt` (una URL HTTPS de un paquete
acumulativo) y la clave pública Ed25519 en `clave-publica.pem` del mismo
directorio. No se incluye todavía un origen oficial ni una clave de
producción. La interfaz permite trabajar con paquetes locales aunque no
exista origen de descarga. No descarga sin una acción del usuario. La
descarga utiliza un hilo separado, límites de tamaño y tiempos de red,
y rechaza redirecciones a otros dominios. El servidor de distribución
deberá entregar directamente el paquete en su dominio o mediante una
redirección autorizada del mismo origen. Las pruebas de red simulan la
respuesta y no dependen de un servidor externo. No se envían presupuestos
ni credenciales. Se conservan las limitaciones del almacén local y la
necesidad de revisar documentalmente los datos publicados.

Sigue pendiente aprovisionar la identidad de publicación del proyecto,
establecer el canal oficial de distribución y automatizar la detección
periódica de boletines. La compatibilidad visual y el funcionamiento
contra el servidor de producción requieren pruebas adicionales.
