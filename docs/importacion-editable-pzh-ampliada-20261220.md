# PZH ampliado: presupuesto editable y conservación del original (20/12/2026)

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

Los grupos de medición activos concilian a dos decimales, contienen solo líneas
simples completas y coinciden con el detalle BC3, sus comentarios, dimensiones
y total. Las líneas de grupos que contienen marcas, referencias, comentarios
sin dimensiones, estado no confirmado o precisión incompatible se conservan
íntegras pero no se convierten en planillas activas.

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
| Planillas activas (grupos) | 68 | 46 |
| Líneas de medición activas | 100 | 89 |
| Líneas de medición archivadas | 0 | 460 |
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

## Pendiente antes de integrar

- Ampliar la proyección de clases 5 sin naturaleza confirmada y auxiliares con
  desglose, sin convertir materiales desconocidos en mano de obra o viceversa.
- Conservar y editar planillas con comentarios sin dimensiones, referencias,
  marcas y redondeo final conforme a las reglas ya identificadas.
- Integrar en el selector de importación y comprobar edición posterior,
  informes, comparativos y certificaciones reales. La modalidad nueva
  todavía no está conectada a la interfaz de usuario.
- Curtidores y Navarra necesitan resolver identidades/cantidades ausentes;
  no se fuerzan a este importador. No se ejecuta regresión global ni se
  incorpora a main.
