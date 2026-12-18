# Lectura ampliada de revisiones históricas

La auditoría se ejecuta localmente con `scripts/auditar_lectura_historica.py`
(`modern` o `pzh`). Requiere la raíz explícita en el formato moderno y el
BC3 acompañante para el contraste PZH. El PEM documental se puede proporcionar
con `--pem`; la herramienta falla si no concilia. No crea partidas, recursos,
certificaciones activas ni modifica una base de trabajo.

## Contraste con originales externos

- 10/0: 431 conceptos, 563 relaciones, 44 capítulos y 286 ocurrencias de partida.
  PEM conciliado al céntimo con el documento independiente, 8 líneas de medición
  y 279 textos recuperados; 37 de 64 descompuestos concilian con la regla actual.
- 10/2: 41 conceptos, 34 relaciones, 3 capítulos y 28 partidas. PEM conciliado al
  céntimo, 30 mediciones y 28 textos recuperados; 2 descompuestos discrepantes.
- PZH: 424 identidades físicas, 381 códigos distintos. Frente a la referencia de
  intercambio, 327 precios concilian y 97 ausencias corresponden a ceros
  explícitos; no se rellenan los datos de origen. Se contrastan las 52 relaciones
  afectadas por colisiones. De las 562 relaciones, 444 cantidades coinciden,
  117 ausencias corresponden a ceros y una difiere. En 29 grupos difiere el orden
  de intercambio; no se usa el orden de intercambio como orden nativo. Las 8
  líneas de medición coinciden y la tabla de certificación está ausente.

Las dos revisiones modernas conservan índices adicionales de precio sin
atribuirles significado. Se recuperan las variables nominales del pie sin
aplicarlas automáticamente. Las mediciones sin acumulados se concilian sólo
cuando el grupo completo no contiene otros campos económicos y coincide con
la cantidad presupuestaria declarada; no se inserta un acumulado ficticio.

## Fases y persistencia de revisión

En 10/0 se recuperan 114 fechas y 79 relaciones de fase, 15 de clase 2.
Tres importes de raíz coinciden con el calendario, pero su suma no coincide
con el acumulado declarado por el concepto raíz. En 10/2 hay un calendario
con fechas e importes heredados, pero no hay relaciones de certificación de la
raíz seleccionada. No se asigna el calendario ajeno a esta obra.

El archivo de revisión versión 2 conserva binario, SHA-256, raíz y modelo.
Ambos originales se persistieron en SQLite temporal, se reabrieron y se
recuperaron byte a byte; se verificó la operación idempotente. El archivo
versión 1 mantiene su estructura y comportamiento. No se crean periodos activos.

Pendiente: discrepancias de los descompuestos y precios de intercambio,
certificaciones conciliadas con precios e importes previos, transformación
editable con trazabilidad y regresión multiplataforma. Las nuevas modalidades
son explícitas de auditoría: la ruta de importación existente no se amplía de
forma automática. Los originales/documentos de contraste no se incorporan al
repositorio.
