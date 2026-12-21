# Interfaz de mediciones y revisiones históricas — 21/12/2026

## Alcance

- Importar BC3 > Crear proyecto > Histórico editable: solicita expresamente la
  conservación conjunta de mediciones y ACU históricos de la variante ANSI
  Presto 8.8/FIEBDC-3/2002 comprobada. No sustituye las políticas ordinarias.
  Un archivo incompatible no se importa mediante una variante menos estricta.
- Los accesos desde la hoja de metrados, el árbol del presupuesto y el panel
  de metrados seleccionan el editor por la tabla persistida: OLE mantiene su
  editor; PZH y BC3 tienen un editor específico con marcas y subtotales.
  Los parciales y subtotales son de solo lectura y no se suman dos veces.
- Se editan comentarios y cuatro dimensiones por identificador estable.
  Ausencia y cero son diferentes. La previsualización no escribe en la BD.
  Guardar comprueba el estado del proyecto, la versión y la igualdad con el
  cálculo persistido. Se limitan las modificaciones al dialecto exportable:
  dos decimales y comentarios CP1252 de hasta 64 bytes sin caracteres reservados.
- Archivo > Exportar revisión BC3 aparece para proyectos con planillas
  históricas o PZH. Según la procedencia utiliza la revisión de ACU y mediciones
  históricas, solo mediciones históricas, o solo mediciones PZH.
  El usuario confirma el alcance; no hay conversión silenciosa ni sobreescritura.
  Las modificaciones ajenas a las permitidas impiden exportar.

## Comprobaciones

39 pruebas dirigidas: 36 aprobadas y 3 omitidas. Incluyen el BC3 y PZH reales
contrastados de Ordizia, la revisión conjunta histórica y la edición PZH a
través del mismo adaptador que usa el diálogo. Se verifican la protección ante
edición SQL ordinaria, rechazo de versión obsoleta y proyecto bloqueado,
comentarios/dimensiones no representables, persistencia de identificadores,
exportación a archivo nuevo y reimportación como otro proyecto, así como la
compatibilidad con las pruebas del motor OLE.

Los archivos Python modificados compilan. El entorno no dispone de PySide6:
la prueba del diálogo Qt se incluye pero se omitió. Otras dos pruebas se
omitieron por falta de sus muestras específicas. El entorno tampoco dispone
de Werkzeug; para estas pruebas sin autenticación se usó exclusivamente un
módulo temporal que falla si se invoca cualquiera de sus funciones de
autenticación; no forma parte del repositorio. No se ejecutó regresión general.

## Pendiente

Validar visualmente y mediante eventos Qt el diálogo, los accesos del proyecto
y los estados de solo lectura; incorporar la aplicación explícita de una
revisión BC3 sobre el proyecto original desde la interfaz (el núcleo y los
comandos ya la admiten). No se habilitan cambios estructurales ni precios
distintos para un mismo código de concepto en la revisión conjunta.

Commit verificado en candidato-integracion-nativa: 2776e9887224c57741c5c90bdfcf91f857437da8.
No se han publicado los originales de las muestras.
