# Seguimiento fase 7: mediciones OLE 41000 — 20/12/2026

Continuidad del desarrollo de lectores en la rama `candidato-integracion-nativa`,
commit [1f86125](https://github.com/jgraciar/ingepresupuestos/commit/1f86125c1b65490fbeb32f287239c0355ef6f8c8).
No se duplican lectores en comparativos.

Se ha descargado el artefacto 17241456919 y examinado los 19 archivos originales:
10 con flujo 41000, nueve fuera de esta variante. Los 336 bloques incluyen
298 sin compresión y 38 comprimidos. Se han leído las 1.432 filas de los
298 bloques y reconocido la disposición por columnas, comentarios CP1252,
marcas G/P/E y tres grupos de fórmulas del único bloque que las contiene
en esta muestra. Los 298 bloques concilian con el total propio a dos
decimales; 283 tanto por fila como al final, 15 solo por fila.
El bloque de fórmulas reproduce 4.215,88, igual a la relación nativa.

[Informe](https://github.com/jgraciar/ingepresupuestos/blob/1f86125c1b65490fbeb32f287239c0355ef6f8c8/docs/contraste-lineas-ole-41000-20261220.md)
y [evidencia reproducible](https://github.com/jgraciar/ingepresupuestos/blob/1f86125c1b65490fbeb32f287239c0355ef6f8c8/docs/evidencia-lineas-ole-41000-20261220.json).
Ocho pruebas dirigidas locales superadas. No se ha añadido dependencia
ni ejecutado código externo. No se acredita contraste BC3/PDF en este
lote ni se habilita el importador editable. Pendientes: descodificar los
38 bloques comprimidos, comprobar la semántica general de las marcas y
fórmulas, obtener certificaciones y contrastar GG/BI/IVA con documentos
emitidos. Sin regresión global ni integración en main.
