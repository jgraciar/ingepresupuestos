# Seguimiento fase 7: compresión y precisión de los flujos OLE — 20/12/2026

Continuidad del [seguimiento anterior](seguimiento-lineas-ole-41000-20261220.md).
El desarrollo se conserva en candidato-integracion-nativa,
[commit eedc6e2](https://github.com/jgraciar/ingepresupuestos/commit/eedc6e2be552f17c127603c6bda8f322f49f340d).
No se duplican lectores.

- 38 de 38 bloques comprimidos descodificados con lector propio DCL;
  336 de 336 bloques con detalle completo, 3.730 filas.
- Recuperados los 17 flujos de configuración de los contenedores OLE.
  Dos ajustes de precisión candidatos (offsets 968/988) permiten conciliar
  las 336 relaciones con los detalles mediante redondeo por fila a dos
  o tres decimales, según archivo. Se preservan cantidades originales.
- En los 17 flujos se identifican tres fracciones constantes, 0,13, 0,06 y
  0,16 (offsets 1016, 1024 y 1048). Son candidatos GG, BI e IVA histórico,
  respectivamente, coherentes con el manual histórico, sin acreditación
  documental independiente por obra. No se aplican.
- Doce pruebas dirigidas locales superadas. No se añade dependencia,
  no se activa la importación editable ni se ejecuta regresión general.

[Informe del contraste](https://github.com/jgraciar/ingepresupuestos/blob/eedc6e2be552f17c127603c6bda8f322f49f340d/docs/contraste-compresion-ole-41000-20261220.md)
y [evidencia reproducible](https://github.com/jgraciar/ingepresupuestos/blob/eedc6e2be552f17c127603c6bda8f322f49f340d/docs/evidencia-compresion-ole-41000-20261220.json).

Siguiente: persistencia editable del detalle y fórmulas, revisión de otras
variantes, certificaciones registradas y contraste de GG/BI/IVA con
documentos independientes. El lote analizado no acredita por sí mismo
la lectura general del formato ni el importe de certificaciones.
Sin integración en main.
