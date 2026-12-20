# Seguimiento de fase 7 — Presto 8 PZH editable (20/12/2026)

PZH corresponde a Presto 8 (compacto desde 8.3), no a Arquímedes.
Para Arquímedes se estudian DBD/DAT/IDX y sus paquetes/copias DBZ; BC3 es intercambio.
Los casos Urroz y Les Preses corresponden a Presto.

Código y documentación guardados en la rama `candidato-integracion-nativa`, commit `78d0585447821182517e837fcba69250b527f729`. No se incorpora a main ni se ejecuta regresión global.

- Urroz: PEM 327.447,00 €, 9 capítulos y 70 partidas, 45 ACU directos y 100/100 líneas de medición editables. Pie del PDF: total 455.642,50 €. 23 ACU directos pendientes.
- Les Preses: PEM 380.181,82 €, 39 capítulos y 220 partidas, 8 ACU directos, 524/549 líneas en 179/182 planillas editables por defecto. Con la opción experimental explícita de redondeo al final se importan 549/549 líneas en 182/182 planillas. Se conservan 92 ACU directos sin activar; pie no aplicado (XLSX divergente).
- Las tres planillas pendientes de redondeo final concilian 17,98, 209,96 y 96,67. Persiste política por partida (fila/final), sin cambiar configuración global. Prueba real de reapertura, reguardado y modificación de dimensión. El modo final no se habilita en producción hasta adaptar ambos paneles Qt, informes y exportaciones.
- Marca 1: se corroboró la contribución en 14 grupos de tres PZH, 10 distinguen incluir/excluir; Les Preses tiene además detalle BC3 concordante. Se conserva marca 1 en la procedencia; no se atribuye significado interno.
- 54 pruebas específicas PZH superadas, sin regresión global. Se verifica integridad de PZH/BC3 y PEM.

Retomar por la identificación de naturaleza del recurso clase 5 sin desglose (BC3 naturaleza 0), auxiliares anidados y adaptación de ambos editores gráficos/reportes/exportación al modo final. No inventar clasificación. Curtidores/Navarra: seguir conciliando identidades y datos ausentes. Mantener el desarrollo de informes de fase 7 y buscar las obras con certificaciones emitidas realmente. No activar datos archivados sin pruebas.

Referencia: `docs/importacion-editable-pzh-ampliada-20261220.md` del commit indicado.
