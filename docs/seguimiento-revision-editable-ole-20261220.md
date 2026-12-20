# Seguimiento fase 7: revisión editable de mediciones OLE — 20/12/2026

Continuidad del [seguimiento de compresión](seguimiento-compresion-ole-41000-20261220.md).
Implementación en [candidato-integracion-nativa, commit 815d620](https://github.com/jgraciar/ingepresupuestos/commit/815d620fbef751535607676babac5f22edfdd292).
No se duplican lectores.

Se ha implementado persistencia SQLite de 336 grupos y 3.730 filas de
diez originales, con fuente y estado inicial inmutables, revisión editable,
precisión por archivo, recálculo de fórmulas, control de versión y traslado
voluntario a una partida inequívocamente seleccionada. No se altera
la configuración de decimales global.

- 336/336 grupos recuperados tras cerrar/reabrir la base de revisión.
- 212 grupos y 660 filas trasladados a partidas de prueba equivalentes,
  con su precisión de origen, mediante las operaciones reales de planilla.
  A precisión 2 resultan 200 grupos y 630 filas; a precisión de origen
  3 se añaden 12 grupos y 30 filas.
- 124 grupos y 3.070 filas retenidos íntegros por ceros neutros (89 grupos)
  o marcas/fórmulas (35 grupos), primer impedimento observado.
- 17 pruebas dirigidas locales superadas. Se aisló únicamente la
  autenticación no utilizada por faltar Werkzeug; esquema de destino
  mínimo, no aplicación inicializada. La evidencia JSON previa se
  reprodujo byte a byte.

[Detalles y reproducción](https://github.com/jgraciar/ingepresupuestos/blob/815d620fbef751535607676babac5f22edfdd292/docs/revision-editable-mediciones-ole-20261220.md).
Pendientes: integrar la revisión en UI, ampliar el motor de planilla para
precisión propia, ceros neutros y expresiones, y contrastar certificaciones
y campos económicos con documentos independientes. No se activa
importación general ni se modifica main; no se ejecuta regresión global.
