# Seguimiento fase 7: motor de planilla OLE — 20/12/2026

Continuidad de la [revisión editable](seguimiento-revision-editable-ole-20261220.md).
Implementación en [candidato-integracion-nativa, commit 2a182bf](https://github.com/jgraciar/ingepresupuestos/commit/2a182bf923e9e2425a3dbe2c5ce0dd85edf1f5e9).
No se duplican lectores.

- El motor específico admite precisión por partida, ceros neutros,
  expresiones por grupo y marcas originales. Conserva la procedencia,
  recalcula con Decimal y materializa las filas del modelo de obra.
- 336/336 grupos (3.730 filas) activados en partidas equivalentes de
  ensayo; recuperados los 124 grupos y 3.070 filas antes retenidos.
- 336 modificaciones efectivas con identidades de fila conservadas y
  segunda reapertura verificada. La configuración global permaneció en
  dos decimales. Se contrastó el cálculo de las 336 partidas editadas
  con un PU de ensayo; el presupuesto y reparto de insumos usan la
  precisión propia, sin aplicar tasas del original.
- 22 pruebas dirigidas locales superadas. Protección contra edición
  ordinaria incompatible, conflicto de versión, rollback y cascada.
  El entorno no tenía Werkzeug; se aisló la autenticación no utilizada,
  y se empleó esquema SQLite mínimo, no aplicación completa.

[Informe y reproducción](https://github.com/jgraciar/ingepresupuestos/blob/2a182bf923e9e2425a3dbe2c5ce0dd85edf1f5e9/docs/motor-planilla-nativa-ole-20261220.md).
El 100 % corresponde solo a las mediciones de esta muestra. Antes de
activar en aplicación deben adaptarse la interfaz, el resto de rutas de
cálculo y presentación, copias, exportaciones y certificaciones. Sigue
pendiente el contraste contractual independiente y la importación
general de obra. No se modifica main ni se ejecuta regresión general.
