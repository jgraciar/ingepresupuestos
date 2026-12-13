# Informes de España

Complemento experimental de IngePresupuestos. Seleccionar el tema en Reportes y activar el complemento para obtener los nueve informes propios (PDF y XLSX). Es compatible con la ampliación de temas de la PR #78; no sustituye al complemento `pais-espana` ni modifica los precios, impuestos, cantidades o totales del proyecto.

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

## Licencia

GPL-3.0-or-later. No contiene bases de precios ni datos de terceros.
