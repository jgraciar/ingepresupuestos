# Revisión editable de mediciones OLE (20/12/2026)

Ampliación de [la descodificación 41000](contraste-compresion-ole-41000-20261220.md).
No se declara importación general de obra ni se habilita un menú nuevo.
Las cabeceras económicas y las certificaciones no se aplican.

## Modelo de revisión

`core/revision_mediciones_ole.py` conserva el fichero binario íntegro
con SHA-256, la precisión contrastada (2 o 3 según la muestra), la
identidad de cada relación (IDs, código padre/hijo y atributos del
concepto), la cantidad guardada y la cantidad de relación, y una copia
inmutable de las líneas iniciales con marcas, dimensión ausente o cero,
comentario original y expresión. Se almacena por separado el detalle
actual editable. La creación es idempotente por huella y coteja la
procedencia ya almacenada sin pisar modificaciones.

La edición de dimensiones y comentarios mantiene las columnas y marcas
originales; el texto E es la expresión del grupo y se recalcula mediante
el mismo árbol aritmético restringido utilizado por la lectura. Los
parciales y totales se calculan con Decimal y redondeo por fila a la
precisión propia de la revisión. G/P mantienen su contribución cero;
no se les atribuye semántica general. Se conservan las expresiones
iniciales aun cuando el usuario modifica la copia de revisión, y se
rechazan versiones obsoletas, sintaxis no admitida y valores incoherentes.
El savepoint revierte errores sin afectar la transacción del llamante.
La API no permite todavía insertar, eliminar o reordenar filas, cambiar
máscara o marcas ni emitir un archivo binario de vuelta.

## Traslado a planilla activa

Se ofrece una operación voluntaria por relación y partida de destino
seleccionada expresamente. Verifica la descripción, unidad, metrado,
precisión activa, ausencia de planilla o acero, y que no sea un título
o subanálisis. Usa `parcial_fila`, `total_planilla` y `guardar_planilla`
del motor ordinario, comprueba los datos leídos de SQLite y conserva
en una tabla la versión trasladada. No modifica la configuración global
ni reemplaza un detalle previo. No se instancia una variante paramétrica.

No se aplana una fórmula a una cantidad ni se convierte un cero
dimensional neutro a NULL de forma encubierta. Si una sola fila del grupo
es incompatible, permanece íntegro en revisión. La coincidencia del
metrado no prueba la identidad de una ocurrencia: el operador debe
confirmar explícitamente la correspondencia relación-partida.

## Evidencia local

Los diez archivos con 41000 del artefacto 17241456919 se almacenaron
en una base SQLite temporal, se cerró y reabrió. Se recuperó cada
original idéntico y se recalcularon sus 336 grupos y 3.730 filas:

| Resultado | Grupos | Filas |
|---|---:|---:|
| Revisiones persistidas y recalculadas | 336 | 3.730 |
| Trasladables a planilla activa a precisión de origen | 212 | 660 |
| De los anteriores, compatibles con precisión global 2 | 200 | 630 |
| Solo con precisión 3 | 12 | 30 |
| Retenidos por ceros dimensionales neutros (primer impedimento) | 89 | — |
| Retenidos por marcas/fórmulas (primer impedimento) | 35 | — |
| Total retenidos en revisión | 124 | 3.070 |

Se trasladaron los 212 grupos a partidas equivalentes de una base de
prueba con columnas reales de planilla, mediante el motor de edición,
y se verificaron los 660 registros y las 212 trazas de traslado. Las
partidas de prueba son destinos construidos para este ensayo, no una
reconstrucción contractual de las obras. La evidencia JSON anterior
se volvió a generar con los 19 archivos del artefacto y resultó idéntica
byte a byte.

Diecisiete pruebas dirigidas superadas: 5 de revisión (incluida la
reapertura/traslado de originales), 4 de compresión, 5 de lectura de
líneas y 3 de auditoría. El entorno local no tenía Werkzeug; se aisló
exclusivamente su módulo de autenticación con funciones que fallan
si se invocan. No fueron llamadas. El cálculo de planilla, SQLite, el
formateo y el lector de originales fueron los reales; el esquema de
destino del ensayo fue mínimo, no la inicialización de aplicación
completa. La prueba en una instalación con todas las dependencias y
la integración de interfaz quedan pendientes.

Reproducción en entorno con las dependencias habituales:

```sh
OLE_ORIGINALES=/ruta/nativos/instalador-libre PYTHONPATH=. python -m unittest discover -s tests -p test_revision_mediciones_ole.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_compresion_dcl.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_mediciones_ole_41000.py -v
PYTHONPATH=. python -m unittest discover -s tests -p test_auditoria_mediciones_menfis.py -v
```

Pendientes del motor activo: precisión por obra/partida sin modificar
configuración global, factores neutros con ceros explícitos, grupos
de fórmula y marcas editables, correspondencia de jerarquías y
contraste independiente de certificaciones y pie. No se integra en main
ni se ejecuta regresión general.
