# Seguimiento fase 7: editor de planilla OLE — 21/12/2026

Continúa el [motor de planilla nativa](seguimiento-motor-planilla-nativa-ole-20261220.md).
Implementación en [candidato-integracion-nativa, commit 1e759fd](https://github.com/jgraciar/ingepresupuestos/commit/1e759fd042cbb5970761428f0760b85822209161).
No se duplican lectores.

- Editor específico con previsualización, fórmulas, ceros explícitos,
  precisión local y guardado transaccional de cambios múltiples; cancelación,
  control de versión y estado editable.
- Acceso desde la hoja general y panel de partida; adaptación de la precisión
  visible y del parcial del árbol, bloqueo de edición convencional y
  cambio a acero, duplicación y formulario ordinario.
- Se impide imprimir/exportar la hoja general normal con planillas
  nativas hasta adaptar el informe. No se habilita el importador general.
- Las 22 pruebas del motor con originales siguen superadas; cuatro pruebas
  del diálogo pasaron en Qt5 offscreen con adaptación local de importaciones.
  PySide6 y Werkzeug faltan en este entorno; no se ejecutó la aplicación
  completa. La autenticación no se invocó. Compilación Python correcta.

[Informe](https://github.com/jgraciar/ingepresupuestos/blob/1e759fd042cbb5970761428f0760b85822209161/docs/editor-planilla-nativa-ole-20261221.md).
Pendientes: aplicación PySide6 completa, traducciones, alta/baja/orden de
filas, activación desde revisiones, informes, exportaciones, copias,
certificaciones y contraste económico independiente. Sin integración en
main ni regresión general.
