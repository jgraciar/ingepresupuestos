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

La auditoría inicial no autorizaba transformar los datos. La modalidad
editable posterior se describe a continuación y conserva el alcance de revisión.
Los originales/documentos de contraste no se incorporan al repositorio.

## Importación conciliada y editable

La entrada «Importar obra conciliada» ofrece tres modalidades explícitas:
binario 10/0 y 10/2, PZH con BC3 acompañante y BC3 con precios declarados.
Se exige revisión previa y confirmación; no cambia el importador BC3 habitual.
La precisión de destino es de dos decimales para presupuesto y mediciones
y tres para las cantidades de ACU. No se toca la configuración global.

| Muestra | PEM | Capítulos | Partidas | Textos | Mediciones | ACU activos (incl. auxiliares) | ACU archivados |
|---|---:|---:|---:|---:|---:|---:|---:|
| 10/0 | 4744415.45 | 44 | 286 | 279 | 8 | 37 | 27 |
| 10/2 | 598197.48 | 3 | 28 | 28 | 30 | 0 | 2 |
| PZH con contraste | 4744415.45 | 44 | 286 | 279 | 8 | 37 | 27 |
| BC3 estricto | 4744415.45 | 44 | 286 | 279 | 8 | 37 | 27 |

Se verifican todos los importes de partida y capítulo en SQLite, no
solamente el PEM. Los 27 grupos discrepantes de la primera obra (25 con
campos ausentes y 2 con descomposición presente pero PU incompatible)
y los dos de la segunda conservan su precio declarado editable. El mapa
de origen incluye cada línea, las ausencias y la diferencia provisional.
No se crean recursos de ajuste. Los capítulos de intercambio con cantidad
cero se mantienen sólo cuando precio y cálculo del capítulo son cero.

En PZH las 424 identidades se resuelven sin sustituir el precio o el orden
nativo. Los 279 textos RTF tienen índice físico verificado y correspondencia
única con el texto de intercambio; las ocho mediciones se contrastan por
dimensión, comentario y cantidad. Se archivan el original, el intercambio
y sus huellas, la resolución de códigos y los campos de relaciones.

## Acumulado histórico conciliado

En 10/0, el producto de las 32 cantidades de ejecución (índice 1) por el
precio presupuestado (índice 0 redondeado a dos decimales), redondeando cada
importe, suma 206614.92 y coincide con raíz y ocho capítulos/subcapítulos.
Los precios de índice 1 se conservan sin atribuirles naturaleza de precio
histórico. El calendario de fases no concilia con este acumulado y no se
transforma en períodos activos. La otra obra no tiene un acumulado conciliado.

El saldo se incorpora únicamente después de confirmar fecha de corte y
último número de certificación; se impide activarlo con períodos ya creados.
Se ensayó la reapertura del saldo y la creación de una certificación posterior
en una base aislada: el importe anterior y a origen coincidieron al céntimo.
Las variables nominales del pie quedan archivadas sin aplicarse por defecto;
su aplicación requiere elección expresa y concordancia de los tipos fiscales.

## Prueba reproducible

`python scripts/validar_importacion_historica.py ARCHIVO RAIZ PEM`
comprueba persistencia, rollback, modificación de precio, recuperación exacta
del binario e integración del saldo. Para PZH se añade `--contraste BC3` y para
intercambio autónomo, `--intercambio`. Las muestras y sus documentos
independientes no se publican. Las cuatro pruebas privadas se superaron;
la certificación detallada seguirá sin reconstruirse cuando el calendario
no identifica los importes por período o el archivo omite campos necesarios.
