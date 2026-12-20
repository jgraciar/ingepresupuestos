# Editor de mediciones nativas en la interfaz (21/12/2026)

Continúa el [motor de planilla OLE](motor-planilla-nativa-ole-20261220.md).
El editor trabaja sobre una planilla ya activada por la API experimental;
no activa un importador general de obras.

- `views/planilla_nativa_ole_dialog.py` muestra fila, marca, comentario
  o expresión, las cuatro dimensiones y parcial. Conserva explícitamente
  cero, ausencia y el número de decimales. La edición se previsualiza
  con el mismo cálculo Decimal del motor; una expresión errónea se
  rechaza y el resto de filas del grupo se recalcula cuando es válida.
- El guardado aplica todos los cambios en una transacción, comprueba
  la versión, el estado del proyecto y la igualdad con la vista previa.
  Cancelar no altera la base. Se conservan IDs de filas y procedencia.
- La hoja general y el panel de partida abren el mismo editor. La hoja
  muestra la precisión propia, bloquea las filas materializadas y ofrece
  acceso por doble clic o menú de contexto. El panel incluye el botón
  «Medición nativa», bloquea la edición ordinaria y la conversión a acero.
  En el árbol del presupuesto el metrado y parcial usan la precisión
  local; se evita que el clic de metrado borre el detalle original.
  También se adapta el CD de la vista, el recálculo de PU y su aviso.
- Las operaciones ordinarias de insertar, borrar, cortar, pegar y
  guardar una planilla activa se interceptan. Se mantienen los triggers
  del motor como protección adicional. No se permite duplicar ni
  abrir el formulario ordinario de una partida con planilla nativa,
  hasta disponer de una operación que preserve el detalle.
- La impresión y exportación de la hoja general de mediciones normal
  se bloquean si contiene mediciones nativas, en vez de imprimir
  dimensiones y parciales con semántica incorrecta.

## Pruebas

22 pruebas de motor, revisión, lectura y auditoría ejecutadas con los
diez originales (336 grupos, 3.730 filas), superadas tras la ampliación.
Cuatro pruebas adicionales del diálogo: previsualización y guardado
de un lote, rechazo de fórmula inválida y cancelación, modo solo
lectura/cambio de estado y conflicto de versión. Las cuatro pasaron
en Qt5 offscreen (adaptación local de importaciones a PyQt5 porque no
está instalado PySide6); la prueba de destino utiliza PySide6. Las
pruebas locales aíslan solamente las funciones de autenticación de
Werkzeug, que no se invocaron, y usan una base SQLite temporal con
esquema mínimo. No se ejecutó el ProyectoView completo. Los módulos
modificados superan la compilación Python.

```sh
QT_QPA_PLATFORM=offscreen PYTHONPATH=. python -m unittest discover -s tests -p test_editor_planilla_nativa_ole.py -v
OLE_ORIGINALES=/ruta/nativos/instalador-libre PYTHONPATH=. python -m unittest discover -s tests -p test_planilla_nativa_ole.py -v
```

Pendientes: comprobar el panel y la hoja en una aplicación PySide6
completa, completar traducciones nuevas, editor de alta/baja/reordenación
de filas y el flujo de activación desde revisión, adaptar informes y
exportaciones (también los accesos externos a la hoja), copias,
certificaciones y restantes rutas de cálculo. No se habilita
el importador de producción, no se integra en main y no se inicia
regresión general.
