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
en euros. La marca 1 se conserva en el origen y se admite únicamente si
su contribución es necesaria para conciliar el metrado y el detalle BC3.
Su semántica interna sigue sin identificar. Las referencias, fórmulas,
códigos ambiguos y no coincidencias siguen archivados. El redondeo al final
se habilita por separado en modalidad experimental del motor.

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
| Planillas activas por defecto (grupos) | 68 | 179 |
| Líneas de medición activas por defecto | 100 | 524 |
| Líneas de medición archivadas por defecto | 0 | 25 |
| Líneas activas con redondeo final experimental | 100 | 549 |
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

Les Preses conserva 524/549 líneas en 179/182 planillas activas por defecto.
El campo `partidas.metrado_redondeo` permite distinguir la suma de parciales
redondeados (`fila`, valor por defecto de todos los proyectos existentes)
del redondeo único tras sumar los productos brutos (`final`).
Se guarda de forma independiente para cada partida, sin modificar los
decimales globales. La nueva modalidad exige dos opciones explícitas:
`habilitar_redondeo_final=True` al preparar y
`aceptar_redondeo_final=True` al importar. No se ofrece todavía a través de
la interfaz gráfica. Los parciales de las líneas de modo final se conservan
sin redondeo en SQLite, mientras la cantidad total se redondea según la
precisión activa. No se introducen ajustes ficticios.

| Capítulo / partida | Líneas | Cantidad original | Suma de parciales redondeados por fila | Redondeo al final |
|---|---:|---:|---:|---:|
| 04.00.00.0000 / 04.01.00.0003 | 7 | 17,98 | 17,96 | 17,98 |
| 07.00.00.0000 / 08.03.00.0001 | 11 | 209,96 | 209,97 | 209,96 |
| 07.00.00.0000 / 08.03.00.0002 | 7 | 96,67 | 96,68 | 96,67 |

Se importan las 25 líneas restantes en modalidad experimental, obteniendo
549/549 líneas distribuidas en 182/182 planillas. La prueba reabre SQLite,
reguarda las tres planillas de redondeo final mediante
`core.partidas_ops.guardar_planilla` y modifica una dimensión, comprobando
el nuevo total sobre productos brutos. No modifica las partidas de modo
fila. El PEM original permanece 380.181,82 €.

### Marca 1

La línea 526 de la partida 24.00.00.0001 del capítulo 23.00.00.0000 aporta
1,00 al metrado presupuesto de Les Preses; omitirla da cero, y el detalle BC3
confirma la línea. En la auditoría adicional de tres PZH (Les Preses,
706 VIVIENDA 1 y S y ScubiertAbajita), 14 grupos contienen marcas 1 y
todos concilian incluyendo esas líneas. En diez de los grupos, excluir las
marcadas produce una cantidad distinta; en cuatro la marca aparece en
comentarios sin influencia económica. La proyección económica se admite
solo con evidencia de contribución y detalle BC3 completo: no se asigna
significado al indicador ni se deduce que identifique una certificación.
En el mapa de procedencia se conserva la marca original y el identificador.

Ejecución dirigida: 54 pruebas PZH superadas, incluidas las 13 del importador
ampliado. No se lanzó regresión global ni interfaz gráfica. La multiplicación
masiva de metrados omite prudentemente las planillas experimentales.
Los paneles Qt, informes y exportaciones todavía requieren la adaptación
del modo de redondeo final; no se debe habilitar esta opción experimental
en el flujo de producción antes de completarla.

## Pendiente antes de integrar

- Ampliar la proyección de clases 5 sin naturaleza confirmada y auxiliares con
  desglose, sin convertir materiales desconocidos en mano de obra o viceversa.
- Adaptar los dos editores gráficos de mediciones, las salidas de informes y la
  exportación para el modo final y comprobar edición y reapertura de esos
  formatos. La importación y edición del motor ya concilian las 549 líneas.
  Admitir referencias sin alterar las cantidades; no interpretar la función
  interna de una marca solo por su contribución económica.
- Integrar en el selector de importación y comprobar edición posterior,
  informes, comparativos y certificaciones reales. La modalidad nueva
  todavía no está conectada a la interfaz de usuario.
- Curtidores y Navarra necesitan resolver identidades/cantidades ausentes;
  no se fuerzan a este importador. No se ejecuta regresión global ni se
  incorpora a main.
