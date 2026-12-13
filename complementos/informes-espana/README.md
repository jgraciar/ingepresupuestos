# Informes de España

Complemento experimental de IngePresupuestos. Seleccionar el tema en Reportes y activar el complemento para obtener los dieciséis informes propios (PDF y XLSX). Es compatible con la ampliación de temas de la PR #78; no sustituye al complemento `pais-espana` ni modifica los precios, impuestos, cantidades o totales del proyecto.

## Referencias normativas

- [Ley 9/2017 de Contratos del Sector Público](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902), artículos 233.1.d (presupuesto, precios unitarios y descompuestos, estado de mediciones) y 240 (certificaciones y abonos a cuenta).
- [Real Decreto 1098/2001](https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995), artículos 130 (costes directos e indirectos de las unidades de obra) y 131 (presupuesto de ejecución material y presupuesto base de licitación).
- [Real Decreto 314/2006, Código Técnico de la Edificación](https://www.boe.es/buscar/act.php?id=BOE-A-2006-5515), parte I, anejo I (contenido del proyecto de edificación).

Los cuadros de materiales, mano de obra, maquinaria y herramientas, y subcontratas y servicios son informes auxiliares clasificados conforme a las naturalezas internas del programa; no se afirma que la normativa exija esos cuatro documentos separados. El ámbito de cada norma depende del proyecto y contrato.

La relación de recursos incluye las cuatro naturalezas. El cuadro de materiales solo incluye MAT. Se conserva «Cantidad» en recursos y «Medición» en el presupuesto PDF. En certificaciones se utiliza «Importe» para evitar calificar como certificado el saldo pendiente. «Material» se usa para el rótulo del almacén, no para el informe general. Los rótulos por informe distinguen «Medición» (presupuesto), «Rendimiento» (descompuestos) y «Cantidad» (recursos) en Excel y PDF. La configuración requiere el núcleo de esta rama de desarrollo.

## Cuadros de precios y justificación

- Cuadro de precios auxiliares: solo auxiliares utilizados, incluidos los anidados.
- Cuadro de precios descompuestos: rendimientos, precios e importes registrados.
- Cuadro de precios n.º 1: descripción y precio unitario en cifra y letra.
- Cuadro de precios n.º 2: desglose por naturaleza, con auxiliares abiertos. Es una base documental; los criterios de valoración de obras incompletas dependen del pliego.
- Anejo de justificación de precios: cuadros de recursos, auxiliares y descompuestos.

Las diferencias no desglosadas se muestran explícitamente, sin identificarlas automáticamente como costes indirectos. No se reparten gastos generales, beneficio industrial ni IVA en los precios unitarios. Si faltan datos sobre el origen de los precios o el cálculo de costes indirectos, debe completarlos el autor del proyecto. Los documentos no acreditan por sí mismos el cumplimiento normativo.

## Mediciones y presupuesto

- Estado de mediciones: detalle de las cantidades sin importes económicos; incluye áreas y pesos lineales de armaduras cuando existen.
- Mediciones y presupuesto: conserva las mediciones, precios e importes registrados; añade resumen por capítulos y resumen económico.
- Presupuesto por capítulos: reproduce las partidas, títulos y subtotales del proyecto.
- Resumen del presupuesto: capítulos y pie económico, sin sumar dos veces los títulos subordinados.

La acción «Informes de España: criterios del presupuesto» permite confirmar si la suma de partidas incluye los costes indirectos de ejecución aplicables y si se trata de una licitación pública. El modelo general del artículo 131 distingue gastos generales (13–17 %, según el régimen aplicable), beneficio industrial (6 %) e IVA sobre el subtotal. Se comprueba el desglose registrado y se muestran advertencias si difiere; no se fijan ni se cambian automáticamente las tasas. Se reserva PBL para el modelo confirmado y coherente con estas comprobaciones básicas (artículo 100 de la Ley 9/2017). No sustituye a la revisión del proyecto, el pliego o el régimen fiscal aplicable.

## Ejecución de obra

La API 4 permite leer las certificaciones del proyecto autorizado. Se selecciona un período desde «Informes de España: seleccionar certificación»; si no se elige uno, se usa el último. Los documentos reproducen los importes del núcleo (incluidos los precios unitarios congelados al cierre) y no recalculan períodos anteriores con precios actuales.

- Certificación parcial: medición, precio e importe del período.
- Certificación a origen: medición acumulada, importes anterior, actual y acumulado, y saldo respecto al presupuesto.
- Propuesta de liquidación de obra: relación de ejecución y cuenta de liquidación basada en datos contractuales y contables aportados y contrastados por el usuario.

Los dos primeros informes son relaciones valoradas a precios de las partidas. Los gastos generales, beneficio industrial, IVA, revisión de precios, abonos a cuenta, retenciones y otros ajustes que correspondan deben incorporarse conforme al contrato; no se presuponen a partir de la configuración actual del presupuesto. La certificación cerrada en el programa no acredita aprobación, firma ni pago. Si existen períodos abiertos se advierte expresamente.

La liquidación no se calcula restando obra ejecutada de obra presupuestada. Solo se muestra saldo de liquidación cuando todos los períodos están cerrados y se han confirmado la referencia documental, el total final reconocido, los abonos realizados y otros créditos y deducciones en la misma base fiscal. Sigue siendo una propuesta, no una resolución de aprobación. Referencias: artículos 240 y 243 de la Ley 9/2017 y artículos 147 a 150, 166 y 169 del Real Decreto 1098/2001, según su ámbito.

## Documentación contractual adicional

Las acciones «Justificación de precios», «Unidades incompletas» e «Importes de certificación» permiten incorporar documentación real del proyecto. No se inventan fuentes de precios ni porcentajes de costes indirectos: se registra su procedencia y el coeficiente calculado a partir de los costes de referencia, de acuerdo con el artículo 130 del RD 1098/2001. El cuadro n.º 2 permite documentar una valoración por partida de la parte ejecutada conforme al pliego, sin cambiar el precio completo.

El desglose económico de certificaciones sigue el modelo general del artículo 148 del RD 1098/2001: porcentajes de estructura, coeficiente de adjudicación, ajustes antes de IVA, IVA y deducciones posteriores. Los porcentajes y ajustes se introducen y confirman por período cerrado, no se heredan del presupuesto vigente. La certificación a origen suma los importes de los períodos documentados, únicamente cuando todos los períodos correspondientes tienen datos válidos. No es un modelo oficial del anexo XI ni acredita la aprobación o el pago. Los regímenes con bases fiscales distintas necesitan tratamiento específico.

Las huellas de partidas y certificaciones invalidan valoraciones documentadas cuando cambian los datos de referencia. La propuesta de liquidación conserva referencias de recepción y garantía y exige volver a contrastar los importes si cambia la ejecución. El saldo es una propuesta contable, no una resolución de liquidación.

## Licencia

GPL-3.0-or-later. No contiene bases de precios ni datos de terceros.
