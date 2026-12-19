# Incorporación de las certificaciones nativas IC al control de ejecución

## Alcance

La incorporación es expresa, por el propietario de una obra en estado de ejecución,
sin partes diarios ni certificaciones previas. La serie histórica debe estar
íntegramente vinculada al archivo nativo y a las partidas de la obra, con precisión
de importes de dos decimales. No se fabrican fechas de inicio ni datos de aprobación,
pago, gastos generales, beneficio industrial o IVA.

Cada periodo conserva su fecha final documental y queda cerrado e inmutable;
el cierre técnico no equivale a aprobación contractual ni a pago. Los importes
incrementales nativos se guardan en representación decimal independiente de
cantidad por precio. Las siete diferencias de redondeo encontradas en las muestras
se mantienen exactamente. La ejecución posterior puede continuar mediante periodos
nuevos, sin recalcular el historial por cambios de precios del presupuesto.

El documento por periodo incluye las referencias originales y una huella SHA-256;
una huella adicional del conjunto protege frente a la omisión de la serie.
Se impide modificar o borrar parcialmente los periodos congelados y se verifica su
correspondencia con el archivo original durante la exportación e importación .db.
La eliminación expresa de la obra completa sigue siendo posible.

Control de Obra identifica los periodos nativos y distingue cantidades sin dato.
Los informes Excel y HTML de certificación conservan los importes originales.
La aplicación de condiciones económicas nuevas a estos periodos se bloquea
hasta disponer de conciliación documental, en vez de atribuirles condiciones no
acreditadas.

## Comprobaciones

- Dos series reales: DR1_exemple.dbd (5 periodos) y Logements 11 et 12.dbz,
  revisión 3 (3 periodos).
- Cinco estados de origen, cuatro con certificaciones incorporadas y cinco
  estados conciliados tras traslado; 11 periodos operativos, incluidas revisiones
  repetidas, ocho periodos distintos y 101 líneas vinculadas distintas.
- Siete diferencias de redondeo conservadas.
- 230 pruebas unitarias superadas en la suite local disponible; se verificaron
  el Excel generado y el contenido HTML.

Queda pendiente la ejecución visual de la interfaz Qt, el renderizado PDF/ODS y
la comprobación cruzada de los restantes consumidores de ejecución (indicadores,
curvas, cronogramas y otros informes). No se inicia aún la validación general
ni se atribuye a estos historiales la condición de certificaciones legalmente
aprobadas o pagadas.
