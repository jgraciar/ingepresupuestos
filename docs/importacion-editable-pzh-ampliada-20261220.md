# Presto 8 (PZH): presupuesto editable y conservación del original (20/12/2026)

## Identidad de formato

PZH es el formato compacto de **Presto 8**, introducido a partir de 8.3.
PZ8 es el formato clásico de Presto de esa generación. No es un formato
de Arquímedes. En Arquímedes (CYPE), DBD, DAT e IDX constituyen la base
de datos; DBZ es su copia de seguridad. BC3 es el formato de intercambio.

Fuentes de identificación:
- Manual de Presto 8.8, sección 2.1, pp. 53–54 de la numeración impresa:
  https://sociedad-jvergara.weebly.com/uploads/7/4/4/0/7440816/manual_de_presto_8_8-myp.pdf
- CYPE, recuperación de copias de seguridad de Arquímedes:
  https://info.cype.com/es/producto/comunicacion-y-solucion-de-problemas/

Los casos Urroz y Les Preses corresponden a Presto, no a Arquímedes.

## Alcance

Se añade una modalidad separada, voluntaria, en `core/proyecto_pzh_ampliado.py`.
No cambia el importador estricto ni activa automáticamente la modalidad en la interfaz.
Se exige el PZH original y su BC3 correspondiente; la vista previa se recalcula antes
de escribir. La precisión activa exigida es 2 decimales monetarios, 2 de medición
y 4 de cantidad de ACU por tipo. No modifica la configuración global.

La identidad se comprueba por código completo disponible, unicidad, unidad y resumen;
los precios se comparan a céntimos. La jerarquía se toma del orden nativo y se
concilian todos los capítulos y la raíz. El factor 13 y la cantidad original se
conservan separadamente en el mapa de procedencia, pero la cantidad efectiva del
insumo activo es su producto (no hay todavía un campo editable independiente para
ese factor). No se le atribuye la semántica de desperdicio.
Las bases porcentuales se ordenan con el BC3 corroborado y los porcentajes activos
usan `%prev` solo si sus parciales y el PU coinciden. No se clasifica por
intuición un concepto de clase 5 sin desglose: el BC3 indica naturaleza 0.

Los grupos de medición activos concilian a dos decimales, coinciden con
el detalle BC3 (comentarios, dimensiones, orden, ausencia de fórmula y total)
y son reproducibles por la operación de edición `core.partidas_ops.parcial_fila`.
Se admiten comentarios sin dimensiones (contribución cero al metrado; las
dimensiones quedan NULL), y la ausencia del campo de estado exclusivamente
cuando el grupo completo concilia. No se convierte dicha ausencia en valor 1.
Las dimensiones con más de dos decimales son admisibles si se conservan en
el formato de celda de la aplicación (hasta diez decimales) y tras el parseo
en euros. Las marcas, referencias, fórmulas, códigos ambiguos, no coincidencias
y grupos que requieren otro redondeo siguen archivados.

El pie queda archivado por defecto. Su activación exige los importes de contraste
GG, BI, IVA y total aportados explícitamente; el campo 98 continúa sin semántica
confirmada. No se convierte ninguna certificación en activa. La importación
con grupos archivados exige confirmación específica. La transacción comprueba
cada subtotal, los parciales de cada ACU activo, la planilla persistida, el PEM,
los dos BLOB y el mapa; una discrepancia revierte el proyecto completo.

## Prueba con originales

Se han usado las muestras descargadas de los artefactos, con SQLite inicializado
por `core.database.init_db`, importación, commit, cierre y nueva conexión. No son
datos construidos a partir del BC3.

| Resultado | Travesía de Urroz | Les Preses |
|---|---:|---:|
| PEM PZH/BC3/SQLite (€) | 327.447,00 | 380.181,82 |
| Capítulos (sin raíz) | 9 | 39 |
| Ocurrencias de partida | 70 | 220 |
| Relaciones originales conservadas | 467 | 742 |
| ACU de partida activos | 45 | 8 |
| Líneas de dichos ACU | 260 | 43 |
| ACU directos de partida archivados | 23 | 92 |
| Planillas activas (grupos) | 68 | 178 |
| Líneas de medición activas | 100 | 523 |
| Líneas de medición archivadas | 0 | 26 |
| Certificaciones activas | 0 | 0 |

Urroz: se aplicó el pie contrastado con el PDF del 06/06/2025 (GG 29.470,23 €;
BI 19.646,82 €; IVA 79.078,45 €; total 455.642,50 €), idéntico tras reabrir
la base. Les Preses: el resumen XLSX difiere 5,31 € respecto al original,
por lo que se mantuvo el propio PEM de PZH/BC3 y el pie no se activó.

Ambos originales y BC3 se recuperaron byte por byte y con SHA-256 idénticas.
Las certificaciones estaban ausentes en ambas muestras. Los documentos y
binarios de terceros no se agregan al repositorio.

Pruebas: `PZH_ORIGINALES=/ruta/a/originales python -m unittest discover -s tests -p test_proyecto_pzh_ampliado.py -v`.
Se verifican, además, el rechazo de identidad alterada, archivo de medición
cuyo comentario BC3 no concilia, confirmaciones, rechazo de precisión y pie
incorrectos, vista previa alterada y rollback por discrepancia de PU.
Sin originales se omiten las pruebas dependientes de muestras; la ejecución
local con los originales se ha realizado.

### Diferencia entre redondeo por fila y al final

Tras la ampliación, Les Preses conserva 523/549 líneas en 178/182 planillas
activas (antes 89 líneas en 46 planillas). Se volvieron a guardar todas
las 178 planillas mediante la operación normal `guardar_planilla` en una
prueba transaccional; las dimensiones, comentarios, parciales y totales
coinciden y el PEM permanece 380.181,82 €. Las 26 líneas no activadas
se distribuyen así:

| Capítulo / partida | Líneas | Cantidad original | Suma de parciales a 2 decimales |
|---|---:|---:|---:|
| 04.00.00.0000 / 04.01.00.0003 | 7 | 17,98 | 17,96 |
| 07.00.00.0000 / 08.03.00.0001 | 11 | 209,96 | 209,97 |
| 07.00.00.0000 / 08.03.00.0002 | 7 | 96,67 | 96,68 |
| 23.00.00.0000 / 24.00.00.0001 | 1 | 1,00 | 1,00 (marca 1 no interpretada) |

Los tres primeros grupos concilian redondeando tras sumar los productos
brutos. El resto del presupuesto usa el modelo de suma de parciales redondeados.
No insertar líneas ficticias de ajuste: hace falta representar el modo de
acumulación de cada partida en el editor, los informes y la exportación.
Se mantienen las cantidades presupuestarias originales y se guardan las
26 líneas originales en el mapa de procedencia.

Ejecución dirigida: 51 pruebas PZH superadas, incluidas las 10 del importador
ampliado. No se lanzó regresión global ni interfaz gráfica.

## Pendiente antes de integrar

- Ampliar la proyección de clases 5 sin naturaleza confirmada y auxiliares con
  desglose, sin convertir materiales desconocidos en mano de obra o viceversa.
- Representar las tres planillas de redondeo al final y la marca 1; admitir
  referencias con una semántica y edición que no altere cantidades.
  Los comentarios sin dimensiones ya se representan.
- Integrar en el selector de importación y comprobar edición posterior,
  informes, comparativos y certificaciones reales. La modalidad nueva
  todavía no está conectada a la interfaz de usuario.
- Curtidores y Navarra necesitan resolver identidades/cantidades ausentes;
  no se fuerzan a este importador. No se ejecuta regresión global ni se
  incorpora a main.
