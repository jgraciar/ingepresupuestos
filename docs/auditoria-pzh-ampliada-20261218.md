# Auditoría ampliada PZH de Navarra — 18 de diciembre de 2026

Continuación de contraste-nuevas-muestras-20261218.md (1bffed169).
Los tres originales se conservaron localmente, sin publicarlos. Sus SHA-256
coinciden con el informe anterior. Reproducción del resumen:
`PYTHONPATH=. python scripts/auditar_pzh_ampliado.py archivo1.pzh archivo2.pzh archivo3.pzh --decimales 2`.

## Variantes estructurales

- En las mediciones de presupuesto, el byte inicial del registro puede ser
  0 o 1. Se recupera en una envoltura de auditoría distinta del modelo
  anterior, con los mismos controles de longitud, identificadores y doble
  índice. La marca 1 no excluye económicamente una línea: 5 líneas en
  seguridad y salud y 12 en vivienda, repartidas en 13 grupos distintos,
  concilian al sumar todas las dimensiones. En nueve de esos grupos las
  líneas marcadas aportan cantidad; en cuatro solo aportan comentarios.
  No se atribuye función de interfaz, selección o certificación a la marca.
- La vivienda tiene 99 relaciones. Solo la relación C011/INST-VIV-FONT
  añade el sufijo terminal 1d0100. El modo auditoría conserva los tres
  bytes opacos; la cantidad 1 procede del campo 14, no del sufijo.
- Cubierta contiene dos conceptos con los campos 42 y 43, cada uno de
  ocho bytes. Se confirma la secuencia del par y se preserva opaca, sin
  convertirla en precio. Los 118 conceptos carecen de campo 9 de precio;
  los 68 de seguridad y salud también. No se asigna precio cero.
- Los lectores estrenados son de auditoría explícita. Los objetos que
  utilizan los importadores existentes no cambian de representación,
  y la ruta estricta sigue rechazando las nuevas variantes.

## Cuantificación y contraste interno

| Muestra | Conceptos | Precios presentes | Relaciones | Mediciones | Grupos conciliados a 2 decimales | Incidencias |
|---|---:|---:|---:|---:|---:|---:|
| Cubierta | 118 | 0 | 141 | 64 | 43/44 | 1 |
| Seguridad y salud | 68 | 0 | 47 | 22 | 20/20 | 0 |
| Vivienda | 181 | 180 | 99 | 225 | 80/80 | 0 |
| Total | 367 | 180 | 287 | 311 | 143/144 | 1 |

Los grupos se contrastan por pareja padre-hijo única, sin inventar
cantidades de líneas sin dimensiones. El cálculo es la suma de parciales
redondeados con ROUND_HALF_UP a dos decimales. En vivienda, dos grupos
con una deducción de -3,125 concilian a 170,27 y 150,67, mientras que
redondear solo al final daría 170,28 y 150,68. En cubierta, la relación
02/E02SZ070 declara 181,44; cinco líneas suman 162,72. Diferencia 18,72.
No se modifica la cantidad de relación ni se genera una línea ficticia.

La jerarquía indexada de las tres muestras no tiene colisiones, ciclos,
relaciones repetidas ni códigos desconocidos. La vivienda tiene 81
conceptos sin relaciones; ello no acredita su función como catálogo.

## Capítulos e importes de vivienda

Se contrastó la hipótesis de precio del hijo redondeado a dos decimales
y parcial monetario redondeado individualmente. De los 17 grupos clase
4, 14 concilian, dos discrepan y uno está incompleto:

| Grupo | Precio declarado (a céntimos) | Suma de parciales conocidos | Diferencia recalculado - declarado |
|---|---:|---:|---:|
| Raíz 079FEFA | 91347,62 | 91104,08 | -243,54 |
| C011 | 3321,86 | 3565,79 | +243,93 |
| C016 | 63,84 | 63,84 | No cerrado: relación sin cantidad ni precio |

No se autoriza presupuesto editable sin resolver las discrepancias.
Recalcular aritméticamente el capítulo discrepante no resuelve por sí
solo el importe de la raíz. Falta documento independiente de contraste.

## Registros de certificación

La cubierta tiene una línea de fase 1, con cantidad 2,34 y precio
ausente. La vivienda tiene diez registros de fase 3; dos contienen
dimensiones numéricas y dos campos auxiliares coinciden con 5 y 3.
No se cuentan los campos auxiliares una segunda vez.

| Partida | Cantidad de fase 3 | Precio de concepto actual | Importe provisional |
|---|---:|---:|---:|
| E19XEC0433 | 5 | 489,69476567863137 | 2448,47 |
| E19XEC050 | 3 | 279,82558038778933 | 839,48 |
| Total | | | 3287,95 |

La aritmética utiliza los precios declarados sin redondearlos previamente
por ser la hipótesis de certificación existente del lector, y redondea
el importe de cada pareja a céntimos. No acredita los precios históricos,
la emisión, el pago, el pie contractual ni periodos anteriores sin
registros. No se importa la certificación como activa.

## Evidencia y límites

Cinco pruebas nuevas propias superadas; 32 pruebas PZH previas
superadas localmente (37 en total). Ensayo del script sobre los tres
originales, con coincidencia de las cantidades, recuentos y excepciones
anteriores. No se ejecutó regresión general por instrucción de posponerla
hasta terminar el análisis de muestras. Main intacta. Próximo punto:
contraste de presupuesto, mediciones y precios de la obra moderna 12/11,
y comparación con documentos independientes de las certificaciones.
