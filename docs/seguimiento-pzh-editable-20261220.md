# Seguimiento de fase 7 — Presto 8 PZH editable (20/12/2026)

PZH corresponde a Presto 8 (compacto desde 8.3), no a Arquímedes.
Para Arquímedes se estudian DBD/DAT/IDX y sus paquetes/copias DBZ; BC3 es intercambio.
Los casos Urroz y Les Preses corresponden a Presto.

Código y documentación guardados en la rama `candidato-integracion-nativa`, commit `ac0a381ab061cc204ba93f6681d39851a6e1c265`. No se incorpora a main ni se ejecuta regresión global.

- Urroz: PEM 327.447,00 €, 9 capítulos y 70 partidas, 45 ACU directos y 100/100 líneas de medición editables. Pie del PDF: total 455.642,50 €. 23 ACU directos pendientes.
- Les Preses: PEM 380.181,82 €, 39 capítulos y 220 partidas, 8 ACU directos, 523/549 líneas en 178/182 planillas editables (antes 89 líneas). Se conservan 92 ACU directos y 26 líneas de medición archivadas sin perder el origen. El pie no se activa (XLSX divergente).
- Las 26 líneas pendientes son 25 de tres grupos de redondeo al final y una de marca 1. No crear ajustes ficticios; el modelo actual suma parciales redondeados y debe representar expresamente el otro modo de acumulación.
- SQLite real: cierre y reapertura, exactitud de PEM y parciales; originales PZH y BC3 conservados con SHA-256. Reguardado de las 178 planillas de Les Preses en prueba de edición, sin alterar sus cantidades, parciales ni PEM. 51 pruebas específicas PZH superadas.
- La modalidad aún no está conectada a la interfaz.

Retomar por la identificación de naturaleza del recurso clase 5 sin desglose (BC3 naturaleza 0), auxiliares anidados y modo de acumulación final, marca 1 y referencias de mediciones. No inventar clasificación. Curtidores/Navarra: seguir conciliando identidades y datos ausentes. Mantener el desarrollo de informes de fase 7 y buscar las obras con certificaciones emitidas realmente. No activar datos archivados sin pruebas.

Referencia: `docs/importacion-editable-pzh-ampliada-20261220.md` del commit indicado.
