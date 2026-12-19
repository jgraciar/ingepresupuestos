# Conciliación económica documental de certificaciones IC

Se añade una vista económica de los períodos nativos congelados. Distingue
el porcentaje tributario declarado en cada período de los valores de la
cabecera económica. En una serie DBZ v6 se consulta la configuración de
la revisión correspondiente; en v5 se indica que la configuración del
estado final no demuestra las condiciones de cada período anterior.
No se recalcula ni modifica el historial, ni se afirma aprobación o pago.

Se admite el formato francés contrastado «Décompte avec retenue» en euros.
El lector exige número, fecha, moneda documental, códigos, ítems,
cantidades e importes acumulados de todas las partidas no nulas, impuesto
declarado y consistencia aritmética del pie. La retención del documento
aceptado debe indicar expresamente que la base es el coste directo.
No se fuerza la coincidencia del precio unitario impreso y el nativo:
en el original contrastado los 13 precios impresos son diferentes, mientras
que cantidades e importes coinciden todos. El contraste no autentica firmas.

El propietario puede archivar un PDF íntegro tras cotejarlo con una
certificación congelada. La evidencia es independiente del registro de
ejecución y queda protegida contra modificación o eliminación parcial.
Se conserva el PDF original, sus huellas y el manifiesto de evidencias.
El transporte .db verifica los documentos y los vínculos de nuevo;
un PDF o manifiesto manipulado, una omisión o una asociación incorrecta
invalidan la importación. Documentos adicionales se mantienen como
evidencias independientes, no se suman como pagos.

## Contraste con originales

- Logements 11 et 12.dbz, revisión 3: SHA-256
  5e5423640b8cc756679a8cca00e9e1b279744755b3a8642e5f1f9af7f772aaa3.
- Décompte n.º 02 avec retenue.pdf, del archivo corregido: SHA-256
  f553ffaae6c9af5eea87c2e57088212f38a68875aca6bc66e00f8a38e7837e60.
- Fecha: 30/11/2020. Trece partidas comparadas.

| Campo del PDF | EUR |
|---|---:|
| Coste directo acumulado | 18509,97 |
| GG (16 %) | 2961,60 |
| BI (6 %) | 1110,60 |
| Base imponible (coeficiente 1) | 22582,17 |
| TVA (20 %) | 4516,43 |
| Retención (5 % sobre coste directo) | 925,50 |
| Líquido acumulado | 26173,10 |
| Líquido anterior impreso | 3724,10 |
| Líquido del período | 22449,00 |

El incremento directo original del período es 15855,58. Al aplicar
hipotéticamente el mismo criterio de retención al coste directo anterior
2654,39, resulta 3753,30, 29,20 por encima de los 3724,10 impresos.
El importe anterior impreso se conserva; la diferencia no prueba todavía
qué base o condiciones se utilizaron en aquel documento. No se convierte
en saldo pendiente, retención adicional ni revisión de precios.

Se examinaron los registros DG_DATCERTIF v5 y v6 de las dos obras con
certificaciones. Los valores double en +24 de la cabecera y +17 y +32
de las filas de 46 bytes son 1,0 en todos estos períodos; el manual del
ejercicio describe una modificación a 1,008, pero no se dispone de una
muestra binaria que la recoja. No se asigna a dichos offsets el significado
de coeficiente de adjudicación, actualización o revisión por coincidencia.
La simulación contractual general sigue bloqueada sobre series nativas
no conciliadas contractualmente. Se corrige además el uso de precisión
específica del proyecto en la simulación ordinaria.

## Verificación

242 pruebas unitarias locales, incluidas cuatro nuevas de parser,
restricciones, transporte y contenido de informes. Contraste del PDF real,
archivado de sus bytes, reimportación y lectura de la hoja Excel de economía
con importes exactos. El parser pypdf recupera el documento aunque avisa
de una referencia interna incorrecta del PDF original. El HTML se comprueba
sin renderizado Qt. El diálogo y la vista Qt se han compilado, no ejecutado.
No se ha iniciado la validación general.

Queda pendiente conseguir variantes binarias con coeficientes modificados,
conservar y cotejar documentos de todos los períodos, y ampliar lectores a
otras plantillas de certificación. No se extiende automáticamente esta
fórmula francesa a contratos españoles ni se asigna a los documentos la
condición de pagos efectivos.
