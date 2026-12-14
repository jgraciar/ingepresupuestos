# Informes de España

Complemento experimental de IngePresupuestos. Seleccionar el tema en Reportes y activar el complemento para obtener los veinte informes propios (PDF y XLSX). Requiere la API 6 y las ampliaciones de temas de esta rama de desarrollo; no sustituye al complemento `pais-espana` ni modifica los precios, impuestos, cantidades o totales del proyecto.

## Referencias normativas

- [Ley 9/2017 de Contratos del Sector Público](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902), artículos 233.1.d (presupuesto, precios unitarios y descompuestos, estado de mediciones) y 240 (certificaciones y abonos a cuenta).
- [Real Decreto 1098/2001](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995), artículos 130 (costes directos e indirectos de las unidades de obra) y 131 (presupuesto de ejecución material y presupuesto base de licitación).
- [Real Decreto 314/2006, Código Técnico de la Edificación](https://www.boe.es/buscar/act.php?id=BOE-A-2006-5515), parte I, anejo I (contenido del proyecto de edificación).

Los cuadros de materiales, mano de obra, maquinaria y herramientas, y subcontratas y servicios son informes auxiliares clasificados conforme a las naturalezas internas del programa; no se afirma que la normativa exija esos cuatro documentos separados. El ámbito de cada norma depende del proyecto y contrato.

La relación de recursos conserva las cuatro naturalezas internas; los informes españoles separan los costes indirectos y los otros conceptos porcentuales de las subcontratas y servicios. El cuadro de materiales solo incluye MAT. Se conserva «Cantidad» en recursos y «Medición» en el presupuesto PDF. En certificaciones se utiliza «Importe» para evitar calificar como certificado el saldo pendiente. «Material» se usa para el rótulo del almacén, no para el informe general. Los rótulos por informe distinguen «Medición» (presupuesto), «Rendimiento» (descompuestos) y «Cantidad» (recursos) en Excel y PDF. La configuración requiere el núcleo de esta rama de desarrollo.

## Cuadros de precios y justificación

- Cuadro de precios auxiliares: solo auxiliares utilizados, incluidos los anidados.
- Cuadro de precios descompuestos: rendimientos, precios e importes registrados.
- Cuadro de precios n.º 1: descripción y precio unitario en cifra y letra.
- Cuadro de precios n.º 2: desglose por naturaleza, con auxiliares abiertos. Es una base documental; los criterios de valoración de obras incompletas dependen del pliego.
- Anejo de descomposición de precios: cuadros de recursos, auxiliares y descompuestos. No pretende sustituir la justificación documental completa de precios.

Las diferencias no desglosadas se muestran explícitamente, sin identificarlas automáticamente como costes indirectos. Los importes globales y los precios declarados sin descomposición utilizable se separan de las subcontratas en el cuadro de precios n.º 2 y el anejo. Su naturaleza no se deduce del recurso técnico de salvaguarda creado por el importador. No se reparten gastos generales, beneficio industrial ni IVA en los precios unitarios. Si faltan datos sobre el origen de los precios o el cálculo de costes indirectos, debe completarlos el autor del proyecto. Los documentos no acreditan por sí mismos el cumplimiento normativo.

## Mediciones y presupuesto

- Estado de mediciones: detalle de las cantidades sin importes económicos; incluye áreas y pesos lineales de armaduras cuando existen.
- Mediciones y presupuesto: conserva las mediciones, precios e importes registrados; añade resumen por capítulos y resumen económico.
- Presupuesto por capítulos: reproduce las partidas, títulos y subtotales del proyecto.
- Resumen del presupuesto: capítulos y pie económico, sin sumar dos veces los títulos subordinados.

La acción «Informes de España: criterios del presupuesto» permite confirmar si la suma de partidas incluye los costes indirectos de ejecución aplicables y si se trata de una licitación pública. El modelo general del artículo 131 distingue gastos generales (13–17 %, según el régimen aplicable), beneficio industrial (6 %) e IVA sobre el subtotal. Se comprueba el desglose registrado y se muestran advertencias si difiere; no se fijan ni se cambian automáticamente las tasas. Se reserva PBL para el modelo confirmado y coherente con estas comprobaciones básicas (artículo 100 de la Ley 9/2017). No sustituye a la revisión del proyecto, el pliego o el régimen fiscal aplicable.

## Ejecución de obra

La API 4 permite leer las certificaciones del proyecto autorizado. Se selecciona un período desde «Informes de España: seleccionar certificación»; si no se elige uno, se usa el último. Los documentos reproducen los importes del núcleo (incluidos los precios unitarios congelados al cierre).

- Relación valorada del período: medición, precio e importe del período.
- Relación valorada a origen: medición acumulada, importes anterior, actual y acumulado, y saldo respecto al presupuesto.

No son certificaciones administrativas completas: no incorporan de oficio gastos generales, beneficio industrial, IVA, revisión de precios, retenciones ni otros ajustes contractuales. El cierre interno no acredita aprobación, firma ni pago. Si existen períodos abiertos se advierte expresamente.

### Ampliación 0.6.0 — certificaciones

- Control de mediciones certificadas: prevista, anterior, del período, a origen y pendiente por unidad de obra. No suma unidades heterogéneas.
- Simulación económica de certificación: ejecución a precios de proyecto, GG, BI, coeficiente, base antes de IVA, IVA y total, en columnas anterior, período y a origen. Seleccionar el período y configurar las condiciones mediante la nueva acción «Informes de España: condiciones de certificación…». No se deducen tasas del presupuesto; la confirmación es explícita. Los ajustes se conservan por proyecto.
- Se redondea a céntimos en cada período; el acumulado suma los resultados históricos, y se comprueba la conciliación con la relación valorada. Solo en euros con dos decimales. Se mantienen los importes del núcleo y se advierte de períodos abiertos.

Esta ampliación es un candidato experimental, no un registro contractual inmutable ni una certificación administrativa. No incluye ajustes adicionales, firma, aprobación, pago ni liquidación. No instalar en versiones oficiales que no dispongan de API 5 y de los cambios de temas requeridos.

## Validación con presupuestos españoles reales

Se han contrastado los importes mediante importación BC3 nativa, sin corregir los precios finales mediante ajustes artificiales. Las pruebas económicas de referencia son:

| Proyecto | Partidas | Capítulos | PEM (€) | Presupuesto sin IVA (€) |
| --- | ---: | ---: | ---: | ---: |
| Prolongación de la arteria Urdalur-Irurtzun, Sakana | 226 | 36 | 1.675.118,06 | 1.943.136,95 |
| Urbanización SG-EL-05, Allo | 105 | 12 | 245.205,97 | 264.822,45 |
| Reposición de viales Landaben–Arazuri-Orkoien | 420 | 101 | 5.959.081,44 | 6.912.534,47 |
| Ansoáin, renovación de redes | 450 | 34 | 849.835,56 | 985.809,25 |
| Ansoáin, urbanización | 151 | 26 | 892.368,94 | 1.035.147,97 |

Las últimas auditorías económicas de grandes obras y Sakana están documentadas en las ejecuciones [49168638504](https://github.com/jgraciar/ingepresupuestos/actions/runs/49168638504) y [49168638470](https://github.com/jgraciar/ingepresupuestos/actions/runs/49168638470). Las fuentes y sus huellas digitales figuran en los artefactos de esas ejecuciones.

- La precisión de medición debe coincidir con la declarada en el BC3. La auditoría configura los decimales en una base temporal; el importador avisa de las discrepancias con la configuración activa, sin cambiar automáticamente los demás proyectos.
- Landaben: 413/413 mediciones detalladas, 417 partidas cotejadas en el PDF y tres de medición cero que solo aparecen en el BC3. El capítulo de seguridad y salud sin desglose se conserva como importe global.
- Ansoáin: los 156 enlaces anidados se mantienen dinámicos y se conservan los 456 desgloses de mediciones. Las 64 partidas de medición cero no aparecen en los presupuestos impresos.
- Allo: once precios declarados sin rendimientos utilizables se conservan como tales, no como una descomposición verificada. El pie conjunto de GG y BI procede del PDF; no consta IVA en la referencia utilizada.
- Cuando el BC3 carece de datos del pie económico, deben introducirse conforme al documento firmado. No se deducen tasas del importe final.
- Los informes son exportaciones de los datos disponibles. La coincidencia económica no implica que todos los datos de justificación existan en origen.

Los auxiliares anidados se enlazan sin ciclos, con recálculo de precios y expansión de recursos. Se distinguen los porcentajes sobre el subtotal de una naturaleza, sobre todos los componentes directos, sobre su valor previo al redondeo y sobre las líneas anteriores. Cualquier máscara de porcentaje que el motor no pueda representar debe quedar advertida, no presentada como dinámica.

La publicación permanece pendiente de la validación íntegra de la revisión definitiva, incluido el cierre correcto del proceso de pruebas de Qt.

## Alcance y desarrollos diferidos

El catálogo activo se limita a informes derivados de datos registrados y cálculos disponibles en el programa. No se ofrecen la liquidación de obra ni formularios que simulen un registro contractual o contable inexistente. Se difieren las valoraciones de unidades incompletas, la justificación documental de costes indirectos, las certificaciones económicas completas, la liquidación, los comparativos de ofertas y versiones, y los demás informes que requieran nuevas funciones de gestión.

La implementación requiere pruebas de ejecución y revisión visual antes de su publicación en el catálogo oficial. Esta rama no modifica la PR #78.

## Licencia

GPL-3.0-or-later. No contiene bases de precios ni datos de terceros.


### Ampliación 0.7.0 — registro económico interno

La API 5 permite conservar ajustes en ejecución sin desbloquear el presupuesto, con control de permisos y concurrencia. Selección de período y condiciones económicas usan esta operación en obras en ejecución.

- Datos del contrato: expediente, contrato, promotor, contratista e importe de adjudicación sin IVA, introducidos expresamente.
- Registro de un resumen económico por período cerrado, por orden correlativo, con condiciones, importes históricos a céntimos y huella SHA-256 del detalle ejecutado.
- Registro histórico exportable en PDF y XLSX, acumulados históricos y diferencia respecto al importe de adjudicación sin IVA. Advierte cambios o desaparición de los datos de ejecución originales. Las condiciones de futuros períodos no recalculan los registros anteriores.

El registro reside en los ajustes del proyecto (límite global del complemento: 60 KB), no es un libro inmutable, no conserva las mediciones completas ni implica aprobación o pago. Es reversible mediante el sistema de copias/deshacer; no dispone todavía de rectificación formal ni registro de modificaciones contractuales. La huella comprueba cambios de los datos actuales respecto a la referencia, no es una firma. No es una certificación administrativa ni una liquidación.

### Ampliación 0.8.0 — instantáneas completas

Cada nuevo registro archiva, en una tabla independiente, las mediciones y precios de las partidas, importes de referencia, anterior, del período, a origen y saldo, junto con el resumen económico y una huella SHA-256. Se comprueba dentro de la transacción que todos los períodos consultados siguen cerrados y no han cambiado. El informe «Certificación archivada: detalle y resumen» se genera exclusivamente desde el archivo, también después de exportar/importar el proyecto DB. La nueva acción selecciona el período archivado. Los registros anteriores a 0.8.0 no contienen detalle completo y no se reconstruyen automáticamente.

La instantánea conserva las cantidades por partida, no las planillas diarias desglosadas. El archivo no se puede sobrescribir mediante la API, pero puede eliminarse al borrar el proyecto o deshacer su registro. No constituye una firma electrónica, certificación administrativa aprobada ni liquidación. El resumen sigue sujeto al límite de ajustes de 60 KB; las instantáneas tienen un límite independiente de 32 MB por período. La exportación DB conserva estos archivos, no garantiza la conservación del historial vivo de Control de obra.


### Ampliación 0.9.0 — modificaciones y rectificaciones económicas

El contrato inicial queda bloqueado en las acciones del complemento cuando existen certificaciones o movimientos registrados. Se admiten modificaciones documentadas del importe contractual sin IVA, aumentos o reducciones, y rectificaciones de certificaciones económicas por diferencias de base e IVA expresamente introducidas. Se exige fecha, referencia única, motivo y confirmación de existencia de documento justificativo; una reversión genera otro movimiento de signo contrario, enlazado con el original, sin borrarlo.

El informe «Seguimiento económico del contrato y rectificaciones» separa importe de adjudicación inicial, modificaciones, importe contractual actualizado, bases e IVA de certificaciones originales, rectificaciones y diferencia contractual. No duplica importes ni transforma modificaciones del contrato en obra ejecutada. Los informes archivados no se recalculan. Los movimientos se conservan al exportar/importar el proyecto DB y usan el permiso de ejecución y control de concurrencia de la API 5, sin cambiar el requisito general de API 6.

Limitaciones: es un registro auxiliar económico, reversible mediante el sistema de deshacer y sujeto al límite de 60 KB de ajustes. No rectifica mediciones ni precios de unidades, no automatiza expedientes ni acredita aprobación jurídica, no cambia el presupuesto vigente, no registra pagos ni equivale a una liquidación. La fecha es la del documento y los movimientos se muestran por orden de registro; no se reconstruyen saldos a fechas anteriores.


### Ampliación 0.10.0 — revisión de precios

Cálculo polinómico con fórmula contractual introducida por el usuario: término fijo y ponderaciones de índices, suma exactamente uno, índices base y del mes positivos. Se conserva la referencia de la fórmula y fuente documental, mes base, mes de ejecución, base revisable sin IVA y situación provisional o definitiva. Kt se redondea a doce decimales y la diferencia calculada a céntimos. La base revisable se indica expresamente, sin deducir automáticamente el derecho a revisión. Se admiten varias mensualidades de una certificación sin superar la base original.

El usuario confirma el importe total de revisión reconocido y su IVA según el documento; se registra solo el incremento respecto al saldo anterior del mismo mes. Se conservan las regularizaciones y reversiones en el libro de movimientos, y se muestra el cálculo teórico separado de los importes reconocidos. El informe de seguimiento añade los totales de revisión sin modificar la adjudicación ni las certificaciones originales.

Referencias del marco español: artículo 103 de la Ley 9/2017 (https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902) y Real Decreto 1359/2011 (https://www.boe.es/eli/es/rd/2011/10/07/1359/con). No incorpora selección automática de fórmulas-tipo, descarga de índices oficiales, determinación de procedencia jurídica, regímenes excepcionales, penalizaciones por demora ni revisión de bases corregidas superiores a la certificación original. No acredita aprobación ni pago. Usa API 6 y el límite de ajustes existente de 60 KB.


### Ampliación 0.11.0 — fórmulas-tipo, índices oficiales y control ordinario

El catálogo contiene las 81 fórmulas de obras de los apartados 1 a 8 del anexo II del RD 1359/2011 (carreteras, ferrocarriles, puertos, aeropuertos, hidráulicas, costas, forestales y edificación). Las ponderaciones se guardan en centésimas exactas y las denominaciones se abrevian. No se incluyen las fórmulas de suministros militares. La fórmula se selecciona según el pliego, sin asignarla automáticamente a partir de la descripción de la obra.

La acción «revisión de precios con datos BOE» descarga y selecciona por material y mes la tabla de materiales generales del INE 77209 (base diciembre 2011), o las órdenes ministeriales BOE-A indicadas. Si no hay conexión, admite el CSV o HTML oficial previamente descargado. El índice O (plantas) se completa cuando falta con las series expresamente publicadas en las órdenes HAC/351/2026, HAC/423/2026, HAC/618/2026, HAC/725/2026 y HAC/976/2026, hasta marzo de 2026; no se extrapola. Se conserva fuente, valores y huellas SHA-256 de los documentos consultados.

La comprobación conservadora del régimen ordinario de obras LCSP exige pliego, justificación, régimen temporal declarado y ausencia de demora imputable. Calcula fecha de referencia (formalización o fin de ofertas más tres meses), primer año o dos años según régimen confirmado y base máxima tras excluir el primer 20 % del contrato, usando las certificaciones originales registradas. Bloquea períodos que crucen el límite temporal o incluyan varios meses, importes negativos, contratos modificados o rectificados y supuestos ajenos al régimen ordinario. La selección de régimen requiere comprobar las disposiciones transitorias y el expediente; no constituye dictamen jurídico. Las revisiones excepcionales, los retrasos del artículo 104 y los índices aún no publicados requieren el flujo documentado manual. La comprobación no acredita aprobación, firma ni pago.

Fuentes:
- [RD 1359/2011, anexo II](https://www.boe.es/eli/es/rd/2011/10/07/1359/con).
- [LCSP, artículos 103 a 105](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902).
- [Ley 11/2023, disposición final séptima](https://www.boe.es/diario_boe/txt.php?id=BOE-A-2023-11022).
- [RD 55/2017](https://www.boe.es/eli/es/rd/2017/02/03/55/con).
- [INE, tabla 77209](https://www.ine.es/jaxiT3/Tabla.htm?t=77209) y [CSV](https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/77209.csv).
- [Orden HAC/351/2026, plantas](https://www.boe.es/buscar/doc.php?id=BOE-A-2026-8464).
- [Orden HAC/976/2026, primer trimestre 2026](https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-19466).

Se añade además un informe independiente, «Catálogo español de fórmulas-tipo de revisión», exportable en PDF y XLSX. El catálogo de informes pasa a 22. CI verifica el catálogo e índices contra las fuentes en línea cuando son accesibles desde el ejecutor y deja constancia expresa si omite esa prueba por falta de conexión.


### Ampliación 0.12.0 — demora y revisión provisional

- Conforme al artículo 104 LCSP, cuando consta demora imputable al contratista, se calcula Kt con los índices de la fecha prevista en el programa contractual y con los de ejecución real; se aplica el menor de ambos coeficientes completos. No se combinan índices mínimos por material.
- Conforme al artículo 106 RGLCAP (RD 1098/2001), si no constan los índices del mes real y se autoriza el cálculo provisional, se propone el último mes completo anterior disponible. El usuario debe confirmar que corresponde a los últimos índices publicados en la fecha del cálculo. No se inventan ni interpolan índices. Se exige el mes base exacto y, en caso de demora, los índices definitivos del mes previsto.
- Se conservan ambos conjuntos de índices, sus coeficientes, la fecha de índices aplicada, las fuentes y las huellas de los documentos. Al disponer de los índices definitivos, la acción registra la diferencia respecto al importe previamente reconocido para el mismo mes y certificación, sin duplicar la revisión.
- El control temporal permite consignar la fecha de inicio del expediente para distinguirla del fin de ofertas. La aplicabilidad de las reglas transitorias sigue siendo una comprobación documental.

El flujo automático continúa limitado a certificaciones de un solo mes, contratos sin modificaciones ni rectificaciones y régimen ordinario. La determinación del mes programado y la procedencia de la demora requieren documentación. No calcula penalidades ni revisión excepcional; tampoco dispone de un calendario histórico de publicación de índices para comprobar automáticamente qué datos se conocían en una fecha pasada. La regularización se vincula al período de origen, no genera por sí misma la certificación de pago siguiente.

Fuentes: [LCSP art. 104](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902) y [RGLCAP art. 106](https://www.boe.es/eli/es/rd/2001/10/12/1098/con).


### Ampliación 0.13.0 — períodos mixtos

La revisión ordinaria con fuentes oficiales admite certificaciones de varios meses y períodos que cruzan el plazo mínimo. Cuando es necesario, exige el desglose de toda la base sin IVA original por mes y tramo anterior/posterior a la fecha mínima, con referencia documental y confirmación de los importes efectivamente ejecutados. No prorratea por días. Se exige un máximo de 36 meses, importes no negativos y conciliación exacta a céntimos. Para cada mes, la base revisable máxima es el menor del importe posterior a la fecha mínima y el exceso acumulado sobre el primer 20 % del contrato (con mínimo cero y redondeo hacia abajo a céntimos). Se conserva el mismo desglose y régimen en revisiones sucesivas y entre meses; los movimientos incompatibles deben revertirse antes de cambiarlo.

Los documentos de revisión muestran el desglose y el acumulado anterior al tramo. El cálculo sigue siendo por mes y la aplicación de revisión a cada tramo se registra por separado. El desglose es una declaración documental introducida por el usuario: no deduce fechas de ejecución a partir de las mediciones acumuladas. No se automatizan contratos modificados/rectificados ni regímenes excepcionales. El control de publicación histórica de índices continúa sujeto a confirmación documental.


### Ampliación 0.14.0 — modificaciones de unidades existentes

Se admite el cálculo ordinario en contratos con modificaciones registradas cuando se acredita documentalmente que todas afectan a unidades existentes a precios iniciales, sin unidades nuevas, precios contradictorios ni prestaciones que exijan un ámbito de revisión independiente. El umbral del primer 20 % conserva el importe inicial de adjudicación sin IVA; no se sustituye por el importe actualizado. Este criterio interpretativo se apoya en el informe de 11 de mayo de 2023 de la Secretaría Técnica de la Junta Consultiva de Contratación Pública de Cataluña sobre el porcentaje no susceptible de revisión en contratos modificados o cedidos parcialmente. La acción exige confirmar su aplicabilidad al expediente y consignar la referencia justificativa.

Cada revisión conserva el importe inicial, las modificaciones netas, el importe actualizado y los movimientos registrados hasta el momento del cálculo (incluidas las reversiones). Se comprueba la coherencia de estos datos al releer el registro y se muestran en el informe. Las modificaciones posteriores no cambian retrospectivamente una revisión registrada. La regularización posterior registra únicamente la diferencia de revisión y conserva la referencia inicial.

No se automatiza la revisión de unidades nuevas o precios contradictorios: requieren determinar de forma separada su base económica y temporal y los requisitos aplicables (STS 167/2020, de 10 de febrero, sobre la normativa anterior). Tampoco se automatizan contratos con rectificaciones económicas, ya que el registro auxiliar no permite identificar por sí solo si afectan a la ejecución computable. No se tramitan ni aprueban modificaciones contractuales. Los movimientos muestran el contexto existente al registrar la revisión, no reconstruyen el estado administrativo a una fecha pasada.

Referencia: [Informe de la Secretaría Técnica de la JCCP de Cataluña, 11/05/2023](https://www.carm.es/web/descarga?ALIAS=ARCH&ARCHIVO=Informe+STJCCP.pdf&IDCONTENIDO=196024&IDTIPO=60&RASTRO=c709%24s9%24m3652%2C69798).


### Ampliación 0.15.0 — revisión diferenciada de unidades nuevas

Nueva acción «revisión diferenciada de unidades nuevas». Para cada código de unidad ligado a una modificación positiva vigente se declara el importe aprobado sin IVA, el régimen temporal aplicable, la fórmula y la ejecución documentada por certificación. Se exige que el precio nuevo se refiera a la fecha de aprobación del modificado, coincidente con la fecha del movimiento registrado, y que conste la procedencia de la revisión separada en el expediente. El fundamento interpretativo es la [STS 167/2020, de 10 de febrero, FJ 9](https://vlex.es/vid/840632745), relativa a la legislación anterior, que exige distinguir los nuevos adicionales a efectos del plazo y del umbral económico. No se aplica mecánicamente su plazo histórico: se confirma el régimen aplicable al contrato.

Se calcula el límite temporal y el primer 20 % del importe de cada unidad de forma independiente, y se obtienen los índices base del mes de aprobación y los del mes de ejecución del INE o BOE. Se permite revisión provisional con confirmación documental y posterior regularización por diferencias. El saldo es independiente por certificación, mes, modificación y código de unidad. Se conservan las fechas, el desglose de ejecución, índices, fuentes, coeficientes e importes originales. Se rechazan importes aprobados de unidades superiores al adicional positivo y asignaciones acumuladas de varias unidades que superen la base original de una certificación. Se exige conservar el desglose ya documentado, la fórmula y los índices base. No se puede revertir una modificación con revisiones de unidades todavía activas.

Alcance conservador: hasta 120 certificaciones por desglose, certificaciones objeto de revisión de un solo mes posteriores al plazo propio, unidades con precio actualizado a la aprobación del modificado, sin demora imputable ni rectificaciones económicas. No admite adicionales netos negativos, unidades nuevas compensadas con bajas de otras prestaciones que excedan el adicional neto, ni bases de precios distintas de la aprobación. Para evitar doble cómputo, se impide la coexistencia de revisiones globales en certificaciones con ejecución asignada a unidades nuevas; la revisión ordinaria automática global tampoco se admite cuando existen unidades nuevas revisadas. Queda pendiente el cálculo separado de las unidades originales en una certificación que mezcle ambos tipos y el tratamiento de demoras o períodos mixtos de unidades nuevas. No se deduce automáticamente el derecho a revisión ni se aprueba el precio contradictorio. Sigue vigente el límite de almacenamiento de ajustes del complemento.


### Ampliación 0.16.0 — coexistencia de obra original y unidades nuevas

La acción «revisión de precios con datos BOE» permite seleccionar el cálculo exclusivo de obra original. El reparto documentado de cada certificación, hasta la seleccionada, separa toda la obra original de todas las unidades nuevas (incluidas las aún no revisadas), y ambas cantidades deben conciliar a céntimos con la base sin IVA registrada. Se calcula la exclusión del primer 20 % de la adjudicación inicial sobre la ejecución acumulada exclusivamente original. Los períodos mixtos de obra original pueden desglosarse sobre su parte del reparto. El usuario confirma la procedencia del criterio en el expediente.

La revisión de cada unidad nueva utiliza su propia acción, fecha base, importe aprobado, plazo, fórmula e índices. Las asignaciones de ejecución de las unidades no pueden superar la parte nueva del reparto, ni las bases revisables superar la certificación. Ambas revisiones pueden coexistir en un mismo mes, con saldos, regularizaciones y reversiones independientes. Se comprueba el historial de repartos activos y se impide alterar la ejecución previamente asignada. Se conserva el contexto de modificaciones al registrar cada revisión. Las revisiones globales incompatibles deben revertirse antes de usar el reparto, incluidas las que utilizaron el acumulado de ejecución de nuevas unidades. No se permite revertir modificaciones vinculadas a revisiones activas.

El reparto es documental, no una clasificación automática de las partidas. Máximo 120 certificaciones por reparto. Siguen fuera del cálculo automático las rectificaciones económicas, nuevas unidades con precios no referidos a la aprobación del modificado, demoras o períodos mixtos de nuevas unidades, adicionales que excedan la modificación neta positiva y revisión excepcional. La revisión se registra por ámbitos mediante acciones separadas, no mediante una aprobación administrativa conjunta.


### Ampliación 0.17.0 — períodos mixtos y demora de unidades nuevas

La acción de revisión diferenciada admite certificaciones de varios meses y períodos que cruzan el plazo mínimo propio de una unidad nueva. Se exige el desglose documentado de toda la ejecución de esa unidad en la certificación, por mes y por tramo anterior/posterior a la fecha mínima; la suma debe conciliar exactamente con el importe asignado a la unidad. No se prorratea por días. El máximo revisable del mes se calcula excluyendo simultáneamente el plazo mínimo y el primer 20 % del importe aprobado de la unidad, computando su ejecución anterior, no la obra original. Se conserva el mismo desglose en posteriores movimientos activos.

Cuando se acredita demora imputable de todo el tramo mensual revisado, se exige el mes contractual previsto y sus índices definitivos. Conforme al artículo 104 LCSP se comparan los coeficientes completos del mes previsto y real y se aplica el menor. Admite regularización de índices provisionales del mes real (art. 106 RGLCAP), con confirmación documental de los últimos índices publicados. Se conserva la situación de demora y el mes previsto entre regularizaciones del mismo ámbito y mes. El informe muestra el desglose temporal y ambos coeficientes.

Fuentes: [LCSP art. 104](https://www.boe.es/eli/es/l/2017/11/08/9/con) y [RGLCAP art. 106](https://www.boe.es/eli/es/rd/2001/10/12/1098/con). Alcance conservador: no admite varios meses previstos o situaciones de demora diferentes dentro de un mismo tramo mensual de una unidad; no calcula penalidades. Sigue excluida la ejecución de la unidad en certificaciones que comiencen antes de la aprobación del modificado, incluso si parte es posterior. Máximo de 36 meses por desglose y 120 certificaciones por unidad. Siguen pendientes el régimen excepcional, las rectificaciones económicas, los adicionales que excedan la modificación neta positiva y el calendario histórico de publicación de índices. Las condiciones legales y las fechas previstas se acreditan documentalmente, no se deducen del presupuesto.


### Ampliación 0.18.0 — simulación histórica excepcional (RDL 3/2022)

Nueva acción e informe independiente de revisión excepcional, conforme a los artículos 6–10 en su redacción consolidada y la Orden HFP/1070/2022. Comprueba documentalmente el supuesto del art. 6, solicitud anterior a la aprobación final, duración mínima de cuatro meses, período de impacto de 12–24 meses (o toda la ejecución posterior al 1/1/2021 para contratos más cortos), fórmula-tipo y régimen territorial. Art. 7: calcula el impacto con los materiales admitidos y exige superar estrictamente el 5 %. Art. 8: calcula por mes de ejecución con fórmula sin energía y término fijo recompuesto; con fórmula en pliego, exige indicar el inicio acreditado del derecho ordinario; sin fórmula, hasta la conclusión. El límite es el 20 % del precio de adjudicación sin IVA. No aplica el umbral ordinario del primer 20 % a este cálculo. El informe conserva coeficientes, índices, resultado y huella de la fuente.

Se trata de una simulación histórica, no una resolución de procedencia jurídica. Exige confirmación de las normas transitorias, del ámbito territorial y del archivo completo, incluyendo la fecha de aprobación final. En la Comunitat Valenciana requiere identificar el acuerdo aplicable (Acuerdo del Consell de 1/4/2022, DOGV 12/4/2022) y su alcance; no automatiza particularidades autonómicas o locales. Limitado a contratos sin modificaciones ni rectificaciones, certificaciones de un único mes, fórmulas-tipo RD 1359/2011 e índices definitivos. No admite solapamiento con revisiones ordinarias activas en los períodos de cuantía excepcional. No calcula pagos a cuenta, liquidación, repercusión a subcontratistas, desistimientos ni penalidades. Guarda una simulación auxiliar sustituible, sin alterar los movimientos ni totales económicos.

Fuentes: [RDL 3/2022 consolidado](https://www.boe.es/buscar/act.php?id=BOE-A-2022-3290), [Orden HFP/1070/2022](https://www.boe.es/buscar/doc.php?id=BOE-A-2022-18445), [Acuerdo del Consell](https://dogv.gva.es/datos/2022/04/12/pdf/2022_3183.pdf).


### Ampliación 0.19.0 — fórmula específica del pliego

Las acciones de revisión ordinaria con índices oficiales y de revisión diferenciada de unidades nuevas permiten personalizar la fórmula a partir de una fórmula-tipo del catálogo. Se edita el término fijo y las ponderaciones de los códigos oficiales de materiales, con hasta ocho decimales. Se exige que la suma sea exactamente uno, que no existan códigos duplicados y que se identifiquen la fórmula, la cláusula del pliego y su fundamento de aplicabilidad. El catálogo oficial permanece intacto. Los índices se obtienen por código y mes, incluidas las regularizaciones y la comparación de coeficientes por demora.

La fórmula personalizada se guarda con cada revisión y se propone en las siguientes. Se impiden cambios incompatibles con revisiones activas del mismo ámbito (incluidas las sustituciones por otra fórmula-tipo). Las correcciones de transcripción requieren revertir los registros incompatibles. No implica autorización para cambiar una fórmula contractual durante la vigencia del contrato: art. 103 LCSP y art. 8 RD 55/2017. En obras públicas, si existe fórmula-tipo aplicable, se debe respetar; la confirmación documental no constituye un dictamen de legalidad. Solo se automatizan códigos de materiales de la serie oficial implementada; otras series o fórmulas requieren el flujo manual. El simulador excepcional conserva las fórmulas-tipo oficiales en esta versión. El calendario histórico automático de publicación sigue pendiente.

Referencias: [LCSP art. 103](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902) y [RD 55/2017 art. 8](https://www.boe.es/eli/es/rd/2017/02/03/55/con).


### Ampliación 0.20.0 — fórmulas excepcionales y calendario histórico BOE

La simulación excepcional del RDL 3/2022 admite una fórmula específica documentada del pliego o, si no contiene fórmula, del proyecto que sirvió de base para licitar. Se conserva la fórmula de partida y se transforman sus ponderaciones separadamente para los artículos 7 y 8, sin modificar el catálogo RD 1359/2011. El informe indica origen, cláusula o referencia justificativa y las tres fórmulas.

Las acciones de revisión ordinaria de obra original y unidades nuevas permiten indicar una fecha histórica de cálculo. El calendario inicial contiene nueve trimestres de índices generales (enero de 2024 a marzo de 2026) y las fechas efectivas de publicación de sus órdenes: 2024-10-25 (BOE-A-2024-22041), 2025-03-14 (BOE-A-2025-5093), 2025-07-29 (BOE-A-2025-15716), 2025-09-26 (BOE-A-2025-19087), 2025-12-26 (BOE-A-2025-26654), 2026-05-04 (BOE-A-2026-9676), 2026-06-19 (BOE-A-2026-13351), 2026-07-14 (BOE-A-2026-15367) y 2026-09-18 (BOE-A-2026-19466). Para plantas de enero de 2024 a marzo de 2025 se emplea la publicación de 17/04/2026, BOE-A-2026-8464, con los valores de la serie ya incorporada. La selección histórica descarga/importa la orden correspondiente, no utiliza una descarga actual del INE como prueba de disponibilidad pasada. Se guarda la orden, fecha de publicación, valor y SHA-256 por índice, y se verifica su coherencia al recuperar el registro.

**Cobertura limitada:** fecha de cálculo entre 25/10/2024 y 18/09/2026, mes base no anterior a enero de 2024. Fuera de ese intervalo el modo histórico rechaza el cálculo; no presupone publicaciones futuras ni aplica interpolaciones. El modo habitual de índices INE/BOE sigue disponible sin comprobación automática de disponibilidad histórica. No hay búsqueda automática de nuevas órdenes, ni reconstrucción de correcciones históricas fuera del catálogo. La comprobación de las órdenes descargadas y de la fecha de cálculo no constituye certificación administrativa. Se exige fecha de cálculo entre el final del período y la fecha documental del movimiento. 


### Ampliación 0.21.0 — calendario histórico ampliado y actualizable

El calendario incorporado contiene 21 trimestres de índices generales, de enero de 2021 a marzo de 2026. La fecha histórica mínima es el 28/12/2021; la máxima inicial es el 18/09/2026. El mes base debe ser de enero de 2021 o posterior. El índice O (plantas) de enero de 2021 a marzo de 2025 se publicó el 17/04/2026 (BOE-A-2026-8464); no se adelanta su disponibilidad. Se admiten las cabeceras históricas con nombres de meses más largos, como Abril-21.

La acción «actualizar calendario histórico BOE» consulta consecutivamente los sumarios oficiales desde el día siguiente a la última cobertura guardada, hasta un máximo de 31 días completos por consulta. Identifica candidatos por su título, descarga sus órdenes y extrae las claves de materiales generales. Exige confirmación documental antes de guardar la ampliación. Las publicaciones posteriores que afectan a una clave existente se almacenan como eventos separados; la selección por fecha usa el último evento publicado hasta el día de cálculo. Los movimientos guardan una copia de la ampliación utilizada y la huella de cada fuente, de modo que ampliar el calendario no cambia automáticamente sus cálculos anteriores. Los documentos no interpretables, errores de conexión (excepto 404 de sumario no existente) y órdenes ambiguas de un mismo día bloquean la actualización. Si cambia un documento ya incorporado, la comprobación de huella bloquea su uso.

La detección por título y el analizador de tablas completas no garantizan identificar todas las correcciones parciales ni referencias indirectas. La confirmación del ámbito es necesaria; si una orden no puede interpretarse, debe verificarse y utilizarse el flujo manual hasta ampliar el analizador. No se altera una revisión registrada, ni se regulariza automáticamente una corrección de índices base. No se consulta el día en curso. El calendario se guarda por proyecto; no hay servicio de actualización en segundo plano. Los datos se someten al límite de almacenamiento de ajustes del complemento.

API oficial: [sumarios BOE](https://www.boe.es/datosabiertos/api/api.php?lang=es). Órdenes añadidas: BOE-A-2021-21595 (28/12/2021); BOE-A-2022-4118 (15/03/2022), 4957 (29/03/2022), 6427 (19/04/2022), 16158 (04/10/2022); BOE-A-2023-338 (05/01/2023), 7637 (24/03/2023), 20480 (02/10/2023), 21908 (25/10/2023), 25867 (20/12/2023); BOE-A-2024-11353 (04/06/2024), 14495 (15/07/2024).


### Ampliación 0.22.0 — abonos a cuenta, acopios y reintegros

Dos acciones nuevas y un informe PDF/XLSX permiten registrar abonos reconocidos documentalmente por materiales acopiados, instalaciones y equipos, con relación valorada independiente (antes de la primera certificación si procede) o vinculados a una certificación registrada. Se calculan límites conforme al art. 240.2 LCSP y arts. 155–157 RGLCAP:

- Materiales: hasta el 75 % del valor del coste inicial documentado, multiplicado por el coeficiente de adjudicación e incrementado, en su caso, por GG y BI. Si la dirección de obra fija el coste por ausencia de descomposición y coste inicial de proyecto, se comprueba que no supere el 50 % del precio de las unidades correspondientes.
- Instalaciones: menor de la amortización proporcional documentada y el 50 % de los GG pendientes de certificar.
- Equipos: menor de la amortización proporcional documentada y el 20 % del importe a precios contratados de las unidades pendientes que requieran su utilización.

Se limita además por el crédito disponible declarado y se exige garantía constituida suficiente para el total documentado, incluido el IVA consignado. La valoración fiscal de amortizaciones de instalaciones/equipos se introduce desde la memoria explicativa, no se presume una tasa fiscal. Se exige documentar autorización, pliego, petición y posesión, recepción y conservación, plan de devolución y ausencia de solapamiento. Como medida conservadora, se admite un único abono de instalaciones pendiente sobre el fondo común de GG, y una única concesión por lote y garantía identificados. No se asigna automáticamente crédito de anualidades ni se verifican inventarios de materiales.

Los reintegros se vinculan al abono inicial y a la certificación de deducción, respetan saldo base/IVA, orden cronológico, plan documentado y límite de la base e IVA certificados. El informe muestra el importe inicial, garantía, devoluciones y pendiente; seguimiento del contrato muestra el saldo separado de ejecución y revisión. El importe de la garantía no se modifica ni se cancela automáticamente. Se distingue recuperable/no recuperable, pero no se calcula la revisión de precios de acopios ni su regularización (anexo XI RGLCAP). No se generan facturas ni pagos; el IVA se consigna documentalmente, no se determina su devengo fiscal. No se admite todavía reversión documental del abono, cambios del plan estructurados, reutilización de una garantía, reintegros independientes de certificaciones ni pagos a cuenta excepcionales. El registro auxiliar se conserva en ajustes sujetos a su límite de almacenamiento.

Fuentes: [LCSP art. 240](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902#a240), [RGLCAP arts. 155–157](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a155).


### Ampliación 0.23.0 — planes de devolución, garantías y reversiones

Se pueden registrar planes de devolución con vencimientos, base e IVA documentados. Su suma debe conciliar exactamente con el saldo pendiente en la fecha del plan; una modificación crea un nuevo plan sobre ese saldo y conserva el anterior. Los reintegros anticipados respecto al calendario requieren consignar el acuerdo autorizado (art. 155.3 RGLCAP). Se informa del importe vencido pendiente a la última fecha documental disponible, sin impedir registrar un reintegro tardío. Los abonos anteriores sin plan estructurado conservan el funcionamiento original.

El registro de cancelaciones de garantía aplica una cota proporcional conservadora a los reintegros documentados, sin dejar descubierto el saldo del abono (art. 157.2 RGLCAP). No ordena ni tramita cancelaciones ni presume su eficacia: requiere acreditar el documento. Se admiten reversiones de abonos y reintegros por documento posterior sin borrar los registros originales, limitadas al último movimiento económico activo del lote y sin planes/cancelaciones posteriores dependientes. No se revierte automáticamente un plan o cancelación de garantía; estos supuestos requieren rectificación individual. Una reversión del abono no equivale a cancelación de la garantía. Se conserva el historial y la conciliación económica excluye movimientos revertidos. Corrige comparación cronológica de fechas en reintegros de la 0.22.0.

Fuente: [RGLCAP arts. 155–157](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a155). Sigue pendiente la revisión de precios de acopios y operaciones no recuperables y el tratamiento de pagos.


### Ampliación 0.24.0 — revisión ordinaria con abonos revisables

El flujo de revisión ordinaria con índices oficiales detecta los abonos a cuenta no recuperables y sus reintegros. Requiere confirmar documentalmente la clasificación, ausencia de riesgo de deterioro de los materiales, vínculo con las relaciones valoradas y procedencia del criterio de cálculo sobre el líquido. El anexo XI, notas 20 y 21, del RGLCAP distingue los anticipos recuperables no revisables de los materiales e instalaciones/equipos no recuperables susceptibles de revisión. Se adopta, previa confirmación, el criterio de revisión sobre el líquido de certificación y cómputo en el primer 20 % del Informe 6/2016 de la Comisión Consultiva de Contratación Pública de Andalucía (legislación anterior): base de obra sin IVA más abonos revisables menos reintegros revisables. Se excluyen abonos y devoluciones de equipos e instalaciones recuperables del cálculo de revisión, pero no de la conciliación económica general.

La base líquida y el acumulado sustituyen a los importes brutos de ejecución únicamente a efectos del control y cálculo de revisión. El informe conserva por certificación la obra, los abonos, los reintegros, el líquido y la referencia de los movimientos asociados; la obra ejecutada y el contrato inicial permanecen intactos. Se mantienen los requisitos temporales, las fórmulas-tipo o específicas del pliego, los índices oficiales y la regularización por diferencias. Una modificación posterior de abonos/reintegros que afecte al líquido o acumulado de una revisión activa se bloquea hasta revertir las revisiones incompatibles; los reintegros de certificaciones futuras no cambian revisiones anteriores.

Alcance conservador: ámbito único, contrato sin modificaciones ni rectificaciones, certificación mensual íntegramente posterior al plazo mínimo y sin demora. Los abonos revisables independientes (certificación 0), períodos plurimensuales con abonos, casos que requieren distinguir fases temporales, líquidos negativos, unidades nuevas y revisión excepcional con abonos revisables requieren conciliación individual; no se automatizan. No se presume que el criterio de la legislación anterior se aplique a todos los expedientes sujetos a la LCSP vigente. Las revisiones antiguas incompatibles deben revertirse antes de registrar nuevas revisiones con abonos. No se reclasifica automáticamente la naturaleza de los anticipos ni se cancela garantía o factura por efecto de la revisión.

Fuentes: [RGLCAP, anexo XI](https://www.boe.es/buscar/doc.php?id=BOE-A-2001-19995) y [Informe 6/2016, de 30 de junio, Comisión Consultiva de Contratación Pública de Andalucía](https://www.juntadeandalucia.es/sites/default/files/2020-01/Infome-6-2016.pdf).


### Ampliación 0.25.0 — retenciones y deducciones

Registro documental de garantías constituidas mediante retención en el precio (arts. 107 y 108.2 LCSP), otras retenciones contractuales, penalidades ejecutivas (arts. 192–194) y otras minoraciones de pago que no rectifican la base imponible ni el IVA. Para la garantía, se exige previsión del pliego y se comprueba la cuantía autorizada respecto del 5 % del precio inicial sin IVA, ampliable hasta el 10 % con complementaria documentada. No se automatizan nuevos importes de garantía en contratos modificados ni la reposición/reajuste del art. 109. Las penalidades se introducen según el acuerdo, con control del importe autorizado acumulado; no se calculan ni imponen automáticamente. No se deducen sobre garantías en este flujo.

Los importes se vinculan a certificaciones registradas y se concilian con obra, IVA, rectificaciones, revisión y abonos/reintegros vinculados. Se bloquean deducciones que excedan el importe disponible y cambios posteriores que dejen una deducción sin cobertura. Las devoluciones parciales o totales de retención requieren acuerdo documentado, respetan el saldo de origen y pueden figurar separadamente de las certificaciones. Las reversiones conservan el movimiento original y bloquean la anulación de retenciones con devoluciones dependientes. El informe 25 muestra el historial y líquido documental por certificación; el seguimiento económico incluye el saldo conjunto. No se modifica la base imponible ni el IVA de forma automática, no se practica una retención fiscal, no se registran pagos ni se comprueba su ejecución bancaria. No se automatiza la procedencia jurídica de las deducciones. Se conserva el límite de almacenamiento auxiliar.

Fuente: [LCSP arts. 107–109 y 192–194](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902). Si el documento modifica el precio o IVA, utilizar rectificación económica documentada.


### Ampliación 0.26.0 — cálculo de penalidades de demora y reajuste de garantía

Dos acciones auxiliares y el informe 26 calculan importes sin crear deducciones ni constituir garantías. El cálculo de demora (art. 193 LCSP) utiliza 0,60 euros diarios por cada 1.000 euros de precio contractual sin IVA, o la tarifa específica del pliego debidamente justificada (euros por mil o euros diarios). Se introducen plazo vigente, tramo inclusivo, días excluidos justificados y penalidades de demora previas impuestas (no necesariamente cobradas). El cálculo redondea el total del tramo a céntimos y advierte de los múltiplos del 5 % alcanzados, que no son un límite de cuantía ni una resolución automática. Exige confirmar la imputabilidad y el precio efectivo, y bloquea modificaciones o reversiones en el tramo o posteriores: no reconstruye cambios de precio efectivos en períodos históricos ni calcula penalidades por otros incumplimientos del art. 192. Las reglas complejas del pliego requieren cálculo externo. No se impone ni deduce penalidad alguna hasta registrar el acuerdo correspondiente por el flujo de deducciones.

El reajuste (art. 109.3 LCSP) calcula la garantía teórica antes y después de la última modificación, excluyendo revisiones de precios, con porcentaje documentado del 5 % al 10 % (complementaria si procede). Compara el objetivo con las retenciones netas registradas a la fecha de control y el saldo efectivo de garantía externa declarado sin duplicidades. Informa de diferencia a constituir o exceso a conciliar. No ordena devoluciones. El plazo nominal es de quince días naturales desde la notificación; el vencimiento hábil debe acreditarse conforme a la DA 12. No se infiere automáticamente la fecha de notificación ni se reconstruye el calendario administrativo de festivos. No se automatizan la reposición de garantía ejecutada (art. 109.2), reajustes sucesivos históricos ni nuevas retenciones en contratos modificados: el cálculo es auxiliar y su ejecución documental queda separada. Cada acción guarda el último cálculo, comprobado al generar el informe frente al estado contractual y los saldos actuales; si deja de conciliar, requiere recalcular. No se modifican las certificaciones ni los movimientos económicos.

Fuente: [LCSP arts. 107, 109, 193–194 y DA 12](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902).


### Ampliación 0.27.0 — aprobación, facturación y cobros

Cuatro acciones permiten registrar la aprobación documental de una certificación económica archivada, su factura, cobros efectivos parciales o totales y reversiones documentadas. La aprobación conserva base e IVA tras los ajustes y abonos vinculados, deducciones, devoluciones, líquido positivo y SHA-256 de los documentos económicos asociados. Las operaciones posteriores que alteren esa composición se bloquean mientras exista aprobación vigente; para corregir registros se exige reversión en orden de dependencia (cobros, factura, aprobación). La reversión documental no anula una factura real ni devuelve dinero.

Se admite una aprobación y una factura vigentes por certificación. El registro de factura admite fechas históricas de emisión y presentación correcta, y comprueba su total con IVA antes de las deducciones de pago. La factura debe conciliar exactamente con el importe aprobado. Se exige justificante de cada cobro, sin superar el líquido aprobado, y se controla la unicidad de referencias. No se tramitan aprobaciones, facturas electrónicas ni transferencias.

El informe 27 muestra estado de cada certificación, factura, vencimiento, cobrado, pendiente e historial; el seguimiento contractual distingue importes aprobados, facturados y cobros acreditados. El plazo nominal ordinario es de treinta días desde la aprobación (art. 198.4 LCSP); se advierte de presentación correcta posterior al plazo nominal de treinta días desde entrega/prestación. Un vencimiento de control requiere confirmación documental del cómputo y calendario administrativo. La fecha de corte del informe es la última fecha documental registrada. No se presume mora legal ni se calculan intereses o costes de cobro. No se aplica este flujo a la liquidación final, facturación múltiple o rectificativa, cesiones de crédito, abonos o devoluciones independientes, ni pagos que excedan el importe aprobado. Las regularizaciones después del cobro requieren un circuito específico todavía pendiente; no se deben revertir cobros reales para alterar su importe. Los datos se almacenan en los ajustes auxiliares, sujetos a su límite.

Fuente: [LCSP arts. 198.4 y 240](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902).


### Ampliación 0.28.0 — facturas rectificativas y regularización posterior al cobro

Dos acciones nuevas registran facturas rectificativas por diferencias y reembolsos efectivos. El flujo requiere aprobación y factura original vigentes, acuerdo económico y factura rectificativa acreditados, serie/número únicos, referencia de factura rectificada de la misma certificación y diferencias de base e IVA con signo. La rectificación económica y el nuevo trámite se guardan atómicamente mediante una única escritura de ajustes con control de concurrencia. Se conservan los documentos originales, los cobros y las sucesivas instantáneas de líquido; se verifica la conciliación de cada rectificación con su movimiento económico y las fuentes de la aprobación inicial. Admite varias rectificaciones consecutivas, importe corregido positivo o cero y cobros en exceso. Los saldos de cobro pendiente y devolución pendiente se muestran por separado, sin compensar certificaciones distintas. Un reembolso documentado reduce el cobro neto sin eliminar el cobro original. Se bloquean reversiones de trámites en certificaciones con rectificativas y cambios económicos no conciliados; las nuevas diferencias se registran por el flujo atómico.

El registro no emite facturas ni cumple por sí mismo las obligaciones fiscales de facturación. Art. 15 del RD 1619/2012: se reproduce el documento rectificativo ya emitido, en modalidad por diferencias; no se presume la procedencia de la rectificación, no se genera XML Facturae, no se rectifican declaraciones tributarias ni se ordenan pagos. Limitado a una factura original por certificación y rectificaciones económicas documentadas de base/IVA. No admite facturas rectificativas por sustitución, regularizaciones de revisión de precios ya aprobadas mediante este flujo, cambios de deducciones/abonos posaprobación ni compensaciones entre certificaciones. Tras una rectificación no se reutiliza el vencimiento original: requiere conciliación de vencimientos e intereses por documento. El informe de cobros existente incluye el historial de rectificativas y reembolsos. No aumenta el número de informes.

Fuente: [RD 1619/2012, art. 15](https://www.boe.es/eli/es/rd/2012/11/30/1619/con).


### Ampliación 0.29.0 — intereses de demora y costes de cobro

Nueva acción e informe de cálculo auxiliar de intereses comerciales conforme al art. 198.4 LCSP y arts. 5–8 de la Ley 3/2004. Catálogo de doce tipos semestrales oficiales del BOE, de enero de 2021 a diciembre de 2026: 8 % en 2021 y 2022, 10,50 % y 12 % en 2023, 12,50 % y 12,25 % en 2024, 11,15 % y 10,15 % en 2025, 10,15 % y 10,40 % en 2026. Cada tramo conserva la resolución correspondiente. El cálculo usa interés simple sobre el principal exigible documentado, divide por fechas de cobro parcial y cambios de semestre, y ofrece las convenciones Actual/365 y Actual/Actual previa confirmación del criterio aplicable. Se computa desde el día siguiente al vencimiento acreditado hasta el cobro o fecha de corte inclusive, con reducción del saldo al día siguiente del cobro. Se redondea el total a céntimos. No se capitalizan intereses.

Se incorpora la cuantía fija de 40 euros por operación en mora y los costes adicionales acreditados que excedan de aquella cuantía, sin duplicidades. Se descuenta lo ya reconocido documentalmente. El informe conserva las fuentes y permite reproducir los cálculos con los pagos registrados hasta la fecha de corte. No reconoce automáticamente el derecho ni añade importes a las certificaciones, facturas, liquidaciones o cobros. Se exige confirmar imputabilidad, requisitos legales, vencimiento, principal e inclusión del IVA cuando proceda. No calcula intereses de deudas con rectificaciones/reembolsos, ni reconstruye vencimientos legales, ni extrapola tipos fuera de cobertura, ni obtiene automáticamente las resoluciones futuras. Los cálculos guardados son auxiliares, uno por certificación; las rectificaciones posteriores incompatibles requieren nueva conciliación.

Fuentes: [Ley 3/2004](https://www.boe.es/buscar/act.php?id=BOE-A-2004-21830), [LCSP](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902), [Resolución segundo semestre 2026](https://www.boe.es/buscar/doc.php?id=BOE-A-2026-14327).


### Ampliación 0.30.0 — medición general y propuesta de certificación final

Se incorpora la preparación de la medición general y el informe 29 conforme a los arts. 242.4.i y 243 LCSP y 166 RGLCAP. El cálculo reconstruye las cantidades y valoraciones a cuenta a partir de todas las certificaciones archivadas; compara por partida la medición contractual, certificada y final, y concilia el PEM, GG, BI, coeficiente de adjudicación, base e IVA. El saldo es la diferencia entre la valoración a origen final y la suma de las certificaciones originales, no el saldo bancario. Requiere recepción conforme, acta de medición, audiencia y referencia del documento expedido. Comprueba el incremento global del 10 % del precio inicial en el supuesto documentado de exceso de mediciones exclusivamente de unidades previstas; no reconoce automáticamente la procedencia jurídica de ese exceso.

Se muestran los plazos nominales de medición (un mes desde recepción salvo ampliación excepcional prevista en PCAP), expedición (diez días siguientes al término de aquel plazo) y aprobación (tres meses desde recepción; hasta cinco si el valor estimado supera 12 millones de euros, concurren especial complejidad y previsión del pliego). No se automatizan el calendario de días hábiles, los plazos específicos del trámite de audiencia ni otras reglas particulares del expediente. Se guarda una propuesta compacta con cantidades y referencias, comprobada mediante SHA-256 al reconstruir el resultado desde los archivos. Las pruebas incluyen el informe con datos archivados reales del núcleo.

Alcance inicial: obra en ejecución, euros y céntimos, catálogo contractual fijo y coincidente en todas las instantáneas, condiciones económicas invariables, adjudicación conciliada, sin modificaciones ni rectificaciones económicas, sin abonos pendientes y con archivo completo. Se conservan los redondeos por período y se reconstruye el total final a origen. Se informa separadamente de la revisión de precios registrada; queda pendiente la revisión del adicional final mediante la media aritmética de coeficientes (art. 106 RGLCAP) y su regularización. No admite unidades nuevas, ni liquida retenciones o pagos, ni registra la aprobación o factura final. La propuesta no constituye recepción, certificación administrativa aprobada, reconocimiento de deuda ni liquidación. Su almacenamiento sigue sujeto al límite de ajustes del complemento; no se garantiza la capacidad para 5000 partidas si el resto del registro ocupa dicho límite.

Fuentes: [LCSP arts. 242–243](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902#a242), [RGLCAP arts. 106 y 166](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a166).


### Ampliación 0.31.0 — revisión del adicional de la certificación final

La nueva acción «calcular revisión del adicional final» requiere una propuesta vigente y la lista documentada de todos los meses de ejecución con derecho a revisión (art. 106 RGLCAP). Se recupera el último movimiento activo por certificación y mes, incluidas las regularizaciones, y se comprueba que existe una única fórmula con índices base invariantes. Un mes que figure en varias certificaciones cuenta una sola vez; los coeficientes contradictorios se rechazan. La media aritmética no se pondera por el importe certificado y no se redondea antes de calcular la revisión monetaria. La parte revisable del adicional se declara y acredita, con su signo y límite absoluto; no se presume que toda diferencia tenga derecho a revisión. Si falta un mes o no hay revisiones activas, se exige conciliar el expediente antes de calcular.

El informe 29 añade coeficientes por mes, situación provisional o definitiva, movimientos y fuentes documentales, importe de revisión del adicional, IVA, diferencias entre la revisión mensual calculada y la reconocida y estimación total. La estimación de diferencias anteriores exige confirmar el criterio y el tipo de IVA de las condiciones archivadas. No se convierte una diferencia teórica en deuda reconocida ni se registra otro movimiento por el mero cálculo. Cuando se publiquen índices definitivos, se actualizan por el flujo de revisión ordinaria; si cambia la valoración económica o las fuentes, se vuelve a guardar la propuesta cuando proceda y el cálculo auxiliar. Se conserva una huella SHA-256 reproducible y se advierte de cálculos desactualizados. La propuesta y su revisión auxiliar pueden sustituirse; no son un archivo de certificaciones finales aprobadas.

Alcance: contrato fijo sin modificaciones o rectificaciones, una única fórmula y coeficiente común para cada mes, sin abonos revisables ni ámbitos de unidades nuevas. No automatiza meses con coeficientes distintos por demora, certificación final administrativa, factura, cobro ni liquidación. No sustituye una comprobación jurídica individual. Fuente: [RGLCAP, art. 106](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a106).


### Ampliación 0.32.0 — certificación final de contratos modificados

El flujo de medición general admite un catálogo inicial conciliado con la adjudicación y sucesivos catálogos archivados, cada uno vinculado a una modificación documental aprobada entre dos períodos completos. La diferencia de la valoración contractual sin IVA debe coincidir exactamente con el importe del movimiento aprobado. Se conservan las mediciones iniciales, las vigentes y la ejecución a cuenta de cada partida. Se admiten nuevas unidades con precio ya aprobado, variaciones de cantidad a precio constante y supresión de partidas sin ejecución. Las unidades suprimidas quedan visibles con cantidad contractual y final cero. La identidad de la partida se mantiene por subpresupuesto y código. No se modifican las instantáneas de origen.

El informe 29 añade evolución del precio contractual, identificación documental del modificado que incorpora cada unidad, cantidades iniciales y vigentes y diferencia respecto al contrato vigente. El límite global de exceso se calcula sobre el precio inicial, no sobre el actualizado, sin sumar como exceso la modificación ya aprobada. Se exige acreditación documental de la procedencia y de los excesos consumidos anteriormente; no se reconoce automáticamente su legalidad (art. 242.4.i LCSP).

Límites: condiciones de GG, BI, coeficiente e IVA invariables; catálogo inicial completo; un modificado como máximo entre dos archivos, aprobado antes del inicio del período posterior; sin rectificaciones ni reversiones, sin cambios de precio, descripción o unidad de partidas existentes, sin supresiones con ejecución ni reapariciones de códigos. Se bloquean escenarios ambiguos en vez de estimar los importes. La revisión del adicional modificado requiere tratamiento diferenciado por ámbitos y permanece pendiente, igual que la aprobación, facturación y liquidación final. Fuentes: [LCSP arts. 242–243](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902#a242), [RGLCAP art. 166](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a166).


### Ampliación 0.32.1 — revisión diferenciada del adicional final modificado

La acción de revisión final distingue obra original y cada unidad nueva identificada por número de modificación y código único. Calcula un adicional estimado de cada ámbito aplicando las condiciones económicas archivadas a los PEM acumulados final y a cuenta. Su suma puede diferir del adicional global por los redondeos por período y ámbito; el residuo se muestra aparte, sin revisión automática. El expediente debe acreditar el reparto y la base revisable firmada de cada ámbito. No se asigna automáticamente una base a una unidad sin coeficientes registrados.

Se obtiene la media aritmética de los meses procedentes de cada ámbito, con fórmulas e índices base invariantes dentro de él; se toman los últimos movimientos activos por certificación y mes, incluidas las regularizaciones. Las revisiones de obra original posteriores al alta de nuevas unidades requieren reparto documentado. Se bloquean códigos ambiguos, revisiones de unidades ajenas al catálogo, abonos revisables y meses omitidos. Los importes calculados, reconocidos, sus diferencias e IVA se concilian separadamente y se muestra el total estimado en el informe 29. El cálculo mantiene la huella reproducible y no reconoce deuda, no certifica el derecho a revisión y no sustituye el reparto aprobado. La aplicación diferenciada del art. 106 RGLCAP exige confirmación del criterio del expediente. No permite mezclar coeficientes contradictorios de un mes dentro del mismo ámbito.


### Ampliación 0.33.0 — aprobación, factura y cobros de certificación final

Cuatro acciones independientes registran aprobación, factura, cobros parciales y reversión documentada. La aprobación exige propuesta vigente, importe e IVA conciliados y revisión definitiva conciliada o justificación de ausencia de revisión pendiente; no se presume la procedencia de la revisión. Las deducciones finales deben estar documentadas y no contabilizadas anteriormente. Se congela una instantánea del bruto y líquido, con huellas de propuesta, revisión, movimientos, anticipos y deducciones. Las propuestas aprobadas no pueden sustituirse sin revertir sus trámites dependientes. El registro no ejecuta la aprobación administrativa.

La factura debe coincidir con el bruto aprobado y el cobro no puede superar el líquido pendiente. Se registra la fecha de presentación, se distingue presentación tardía y se informa de plazos nominales y vencimiento de control acreditado. Los artículos 198.4 y 243 LCSP sirven de referencia; se exige verificar el calendario y régimen particular, sin calcular intereses automáticamente. Se admiten reversiones con documento acreditado, sin borrar el historial. El informe 30 (PDF y XLSX) conserva la situación histórica y el saldo incluso si cambian las fuentes, en cuyo caso se exige conciliación antes de registrar nuevos trámites.

Límites de esta primera implementación: revisión exclusivamente definitiva o ausencia justificada, saldo no negativo, sin rectificaciones de factura final, reintegros por saldo negativo, revisión provisional aprobada, garantías, mora final ni liquidación. No sustituye una factura electrónica ni genera órdenes de pago. [LCSP, arts. 198 y 243](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902).


### Ampliación 0.34.0 — período de garantía y estado de las obras

La acción de configurar garantía registra la recepción total conforme y el plazo documentado en el PCAP. Para plazos inferiores a doce meses se exige justificar el caso especial. Se informa del vencimiento nominal y de la ventana de quince días anteriores prevista en el art. 243 LCSP. Se contrasta el acta de recepción con la propuesta final cuando exista.

La acción de registrar actuaciones conserva un historial correlativo: incidencia con causa documentada, instrucciones y plazo concedido para deficiencias de ejecución; subsanación o resolución verificada; informe favorable o desfavorable de la dirección facultativa; y reversión documentada de la última actuación vigente. Se distingue la reparación fuera de plazo y el informe inicial tardío. Un informe favorable no puede coexistir con incidencias pendientes y debe ser posterior a las últimas actuaciones relevantes para considerar la obra preparada para liquidar. El informe 31 conserva todas las actuaciones y advierte si la recepción no concilia con la propuesta final.

El registro no modifica certificaciones ni reconoce cantidades por ampliación de garantía. En caso de informe desfavorable por ejecución deficiente, la conservación continúa durante el plazo concedido conforme al art. 243.3. No automatiza el acuerdo de devolución de garantía definitiva, intereses, liquidación ni responsabilidades posteriores por vicios ocultos. Excluye la recepción parcial, ocupación anticipada, contratos sin plazo de garantía y plazos no expresados en meses completos. Fuentes: [LCSP arts. 243–244](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902#a243), [RGLCAP art. 167](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a167).


### Ampliación 0.35.0 — propuesta y aprobación de liquidación ordinaria

La liquidación requiere recepción conciliada, garantía vencida, informe favorable posterior a las últimas actuaciones y todas las certificaciones a cuenta y final aprobadas. Se recupera el líquido vigente de cada aprobación, incluidos ajustes registrados, y se separa el cobro efectivo del importe ya reconocido. Las diferencias adicionales documentadas se introducen con base, IVA y deducción firmados; no se repiten importes previamente reconocidos. El usuario acredita la valoración definitiva de acuerdo con las condiciones del contrato, la ausencia de duplicidades y la procedencia de los ajustes. No se automatiza la revisión de precios del adicional propio de liquidación, ni la valoración de nuevas unidades durante garantía.

Se registra propuesta de dirección facultativa, notificación, conformidad, reparos resueltos o ausencia de contestación y acuerdo de aprobación. Se muestran referencias nominales del art. 169 RGLCAP (un mes para propuesta, diez días para audiencia, dos meses desde su cierre) y del art. 243 LCSP (sesenta días para obligaciones pendientes). Las referencias no sustituyen el calendario administrativo ni la determinación jurídica del vencimiento. El informe 32 conserva la aprobación histórica, el adicional y la valoración definitiva. Si cambian las fuentes de reconocimiento o garantía, advierte de discrepancia; los nuevos cobros de certificaciones ya aprobadas no invalidan la propuesta. El saldo global es informativo, no orden de compensación o pago. No permite sustituir una liquidación aprobada en este flujo. Quedan pendientes sus pagos, reintegros, devolución de garantía y cierre contractual. Fuentes: [RGLCAP art. 169](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a169) y [LCSP art. 243](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902#a243).


### Ampliación 0.36.0 — conciliación y cierre contractual

La acción de cobro de liquidación registra exclusivamente el adicional aprobado, con pagos positivos o reintegros si el saldo es negativo. Admite movimientos parciales y reversión documentada del último movimiento vigente. No permite exceder el saldo ni repetir justificantes. Los cobros de certificaciones anteriores permanecen en sus propios registros.

La devolución o cancelación de garantía definitiva registra el acuerdo y su efectividad, forma e importe acreditados, o ausencia justificada. Se exige liquidación aprobada vigente, garantía de obra vencida y responsabilidades depuradas. Si se constituyó mediante retención en precio, su devolución económica debe estar conciliada previamente para no duplicar importes. Se cubre el supuesto ordinario del art. 111 LCSP; no se automatizan devolución anticipada por supuestos excepcionales, garantías mixtas, cancelaciones parciales ni intereses por retraso.

El cierre exige saldo cero de las certificaciones anteriores y saldo cero del adicional de liquidación por separado, garantía resuelta y expediente completo acreditado. Se conserva instantánea de cierre y su huella. El informe 33 muestra saldos, garantía y movimientos históricos y advierte si las fuentes cambian. No cambia el estado del proyecto ni impide las actuaciones externas al flujo, no transmite facturas ni realiza pagos, no compensa saldos de signo contrario, no extingue responsabilidades por vicios ocultos. Las rectificaciones posteriores del cierre requieren expediente individual. Fuentes: [LCSP arts. 110–111](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902#a111) y [arts. 243–244](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902#a243).
