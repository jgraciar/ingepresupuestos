# Importación autónoma de BC3 histórico — 21/12/2026

Código validado: `a3ef2cf5adc0210fa40a6d48f45c147f72ec31fd` en `candidato-integracion-nativa`.

## Alcance
Modalidad explícita `guardar_presupuesto_bc3(ruta, politica_precios='declarados', mediciones_historicas=True)`. Solo se acepta el dialecto ANSI de Presto 8.8/FIEBDC-3/2002 contrastado, con dos decimales, marcas ordinarias y tipo 1. El modo general no cambia. No necesita un archivo PZH, ni transporta estados o identificadores internos exclusivos del PZH: los IDs de las filas son los del orden BC3.

Cada grupo M se contrasta con su relación D única, factor uno, cantidad y ruta jerárquica. Ausencia de unidades aporta cero; la fila marcada contabiliza su parcial y cierra su bloque, sin sumar el subtotal otra vez. Los comentarios, las cuatro dimensiones y la distinción entre ausencia y cero se conservan. Se rechazan variantes, registros o rutas no conciliados; las fuentes se archivan con la huella SHA-256 en la tabla de precios declarados.

Las planillas se materializan en SQLite y quedan protegidas frente al guardado ordinario de filas, cambios directos de metrado y alteración de marcas. La API versionada conserva los IDs, actualiza el subtotal y recalcula el PEM; los informes presentan las marcas y subtotales calculados. La exportación ordinaria y el traslado selectivo se bloquean por ahora, para evitar pérdida de metadatos.

## Evidencia
Muestra OB-3 (no se publican originales): tanto su BC3 original como la revisión generada en la etapa anterior se han importado sin cargar el PZH. Resultado:
- 350 planillas, 1.255 líneas, 47 marcas de subtotal.
- PEM original 842.818,85 €.
- Modificación de una unidad: cantidad de grupo 35 → 36, subtotal 11 → 12 y PEM 842.854,83 €, coincidentes con la importación PZH contrastada y su revisión BC3.
- La revisión se importa como proyecto independiente y conserva las 350 planillas, las 1.255 líneas y las 47 marcas, con PEM 842.854,83 €.
- Los precios declarados concilian. El motor general activa 309 ACU y archiva 41, por lo que todavía no equivale a la proyección económica PZH ampliada. Los análisis archivados y los bytes originales se preservan.

## Uso
Desde el directorio del programa:
- `PYTHONPATH=. python scripts/planillas_bc3_historicas.py BASE.db importar ARCHIVO.bc3 --confirmar`
- `PYTHONPATH=. python scripts/planillas_bc3_historicas.py BASE.db leer ID_PARTIDA`
- `PYTHONPATH=. python scripts/planillas_bc3_historicas.py BASE.db editar ID_PARTIDA CAMBIOS.json --version N --confirmar`

Base SQLite ya inicializada; precisión de presupuesto/mediciones 2. El archivo JSON contiene una lista de cambios por identificador de fila, con comentario y/o dimensiones. No se admiten altas, bajas o cambios de marca.

## Pruebas
135 pruebas dirigidas BC3/PZH/OLE: 125 superadas, 10 omitidas por falta de sus muestras originales. Tres nuevas pruebas (sintética, rechazos, obra real) y extensión de la prueba de revisión PZH para importar el archivo BC3 revisado como proyecto independiente. Se verifican origen, versiones, materialización, bloqueos, informes, CLI de importación y lectura, reapertura e integridad SQLite. En el entorno local no estaba Werkzeug; sustitución que falla si se invoca autenticación (no ejercitada). No se ejecutó regresión general ni se validó interfaz Qt.

Pendiente: exportación de las modificaciones desde un proyecto histórico autónomo, adaptación al motor de precios descompuestos históricamente conciliados y edición Qt.
