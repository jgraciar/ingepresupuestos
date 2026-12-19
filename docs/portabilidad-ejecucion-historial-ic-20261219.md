# Portabilidad de ejecución e historial original IC — 19/12/2026

## Corrección del intercambio SQLite

La copia selectiva anterior trasladaba las instantáneas de certificación
de los complementos pero omitía el control de ejecución del núcleo.
La nueva primitiva compartida por exportación e importación copia:

- Valorizaciones y detalles, incluidos período, estado, notas,
  cantidades, origen manual/diario y PU congelado.
- Partes diarios, planillas de medición por día y consumos de recursos.
- Requerimientos, sus líneas, ingresos de almacén y ajustes de curva S.
- Recursos referenciados únicamente en ejecución; no se fusionan con
  recursos ajenos por coincidencia de código o descripción.
- Instantáneas de certificaciones de los complementos: se verifica
  el SHA-256 del JSON exacto antes de guardar o aceptar la copia.
  Los ajustes de los complementos siguen viajando en la fila de proyecto.

No se ejecutan las acciones de cierre o sincronización durante la copia.
Se reasignan las referencias por mapas de identificadores, se comprueba
cada fila escrita y se rechazan referencias que no correspondan a la
obra. Un período cerrado que tenga cantidad distinta de cero y carezca
del PU congelado se rechaza; no se fabrica un precio histórico a partir
del PU vigente. Las tablas de ejecución ausentes por antigüedad no se
rellenan ficticiamente.

Las valorizaciones consultan ahora la precisión específica de su obra
para los parciales y el redondeo de importes. Sin configuración explícita
se conserva el cálculo anterior; una obra histórica que herede ajustes
globales puede cambiar de presentación/cálculo al abrirla en otra
instalación con preferencias distintas.

## Consulta histórica de procedencia IC

`core/historial_nativo_ic.py` consulta las tablas de medición y sus
puentes de origen mediante la instantánea archivada, verificando los
registros, fuentes y auditoría. La correspondencia con una partida
operativa exige su referencia de medición y código nativo; no se
empareja por cantidad ni descripción. Si después se suprime esa
partida o hay ambigüedad, se mantiene el dato archivado sin asignación.

En v5 se proyectan los períodos históricos existentes. En v6 se exige
el DBZ completo para recuperar el PU de cada revisión, y una consulta
a una revisión intermedia no muestra períodos posteriores. Si solo se
archivó un estado de v6 se indica que falta la serie y se conserva el
resumen declarado; no se reconstruyen PU anteriores a partir del final.
No se fabrican nuevos registros de valorización, no se presume
aprobación o pago y no se añade GG/BI/IVA a las cifras de origen.
La consulta es una API interna; queda pendiente conectarla a una vista
de usuario y decidir la representación editable de importes históricos.

## Contraste con originales

Se archivó el triplete DR1_exemple (2006) y la serie DBZ completa de
Logements 11 et 12 (2020). Se materializaron y trasladaron a otra base
los cinco estados seleccionados (una instantánea histórica y las
cuatro revisiones de la moderna). Son dos obras, no cinco obras.

| Resultado | Número |
| --- | ---: |
| Estados consultados y conciliados después de trasladarlos | 5/5 |
| Puestos de tablas de medición vinculados, contando revisiones | 166 |
| Períodos distintos, sin contar de nuevo los de revisiones intermedias | 8 |
| Líneas de certificación vinculadas, períodos distintos | 101 |
| Diferencias de redondeo conservadas | 7 |
| Valorizaciones operativas inventadas | 0 |

La diferencia de acumulados de cada línea no siempre coincide con
redondear cantidad incremental por PU actual. Esas siete diferencias
se han conservado, no se han ajustado cantidades ni precios para
forzar una coincidencia. El modelo de valorizaciones actual deriva
sus importes por diferencia de cantidades y PU; antes de ofrecer
importación editable de certificaciones nativas se necesita registrar
el importe histórico congelado de la línea y su procedencia.

Además se repitió el contraste de portabilidad de 41 presupuestos:
41 exportados, reimportados y recalculados sin discrepancias,
216 ACU recalculados. Las otras 15 instantáneas no eran presupuestos
conciliados.

224 pruebas unittest locales superadas, siete nuevas. El entorno no
tiene PySide6, Werkzeug ni pytest; se probaron el esquema y el motor
SQLite reales, no la autenticación ni la interfaz. No se ejecutó
validación general ni se fusionó con main.

Reproducir con dependencias instaladas:

    PYTHONPATH=. python -m scripts.comprobar_historial_nativo_ic --indice nuevas/conceptos/indice.json --artefactos nuevas

    PYTHONPATH=. python -m scripts.comprobar_portabilidad_nativa_ic --indice nuevas/conceptos/indice.json --artefactos nuevas
