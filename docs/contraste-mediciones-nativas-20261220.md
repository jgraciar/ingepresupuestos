# Mediciones nativas: segundo contraste de CYPE y Menfis (20/12/2026)

## Arquímedes/CYPE: MEDIC v6 y relaciones IC v17

Muestras locales de los artefactos 17240203396, 17240902989 y 17241122454:
20 estados DBZ y 8 bases directas DBD contienen MEDIC v6. Se han asociado
214 registros de medición (incluye estados repetidos) con sus capítulos y
partidas, y 289 referencias de tablas TBLME v11. Todos los 28 estados concilian.
Los 12 contenedores no leídos directamente aparecen explícitamente en la
evidencia; no se consideran validados por esta ampliación. Incluyen reservas
de índice auditadas por separado en el contraste anterior.

En MEDIC v6: cabecera ffff0600, contador uint32 de puestos; cada puesto
empieza por 0201, dos doubles, indicador y referencia opcional TBLME, cola
uint16 cero. Los cinco puestos iniciales se conservan sin atribuirles
significados generales. La cola de 14 ceros indica ausencia de histórico
certificado; en los demás casos contiene precio, contador de periodos,
filas de cinco bytes (índice uint16 base cero, 010000) y cuatro ceros.
Las cantidades de dichos puestos son acumuladas. No se debe confundir
el segundo puesto, actualizado antes de emitir una certificación, con
una cantidad ya certificada. La relación IC v17 identifica explícitamente
capítulo, concepto y clave MEDIC, verificada con las referencias
secundarias recíprocas. Orden diferente de las relaciones en garagePara
y subcapítulos mezclados con partidas en Maquette REVIT.

Logements 11 et 12, copias corregidas 0-3:
| Periodo | Acumulado | Importe periodo | Partidas con incremento |
|---|---:|---:|---:|
| 1 | 2654.39 | 2654.39 | 4 |
| 2 | 18509.97 | 15855.58 | 9 |
| 3 | 26145.08 | 7635.11 | 8 |

El estado final contiene las 15 partidas asociadas y permite reconstruir
los tres periodos; 270 comparaciones numéricas de cantidad, acumulado y
diferencia frente a las copias anteriores coinciden. El CSV independiente
certificaciones.csv del artefacto 17240203396 confirma fechas e importes.
Es material docente, no certificación administrativa firmada.
Ejemplo GMB010c: cantidad 33.525 al periodo 2 y 67.05 al 3, precio 40.81.
Acumulados redondeados por partida 1368.16 y 2736.31; diferencia 1368.15
(no 1368.16, que resultaría de redondear nuevamente el incremento).
No se presupone que una revisión de precio conserve este comportamiento;
el lector rechaza diferencias con todos los acumulados de DG_DATCERTIF.

## Menfis: mediciones 41000

En diez archivos OLE del artefacto 17241456919:
- 336 entradas indexadas: 292 cantidades equivalentes numéricamente
  a 20000.campo44 (tolerancia 1e-8), 6 diferencias de hasta 0.005
  unidades (redondeo compatible a dos decimales) y 38 bloques comprimidos.
- i41000 es índice directo de offsets uint32 por ID de relación (base 1);
  j41000 contiene pares uint32 (ID de relación, offset) dispersos.
- Marca de 8 bytes 15cd5b07b168de3a, cabecera de flujo 32 bytes; cada bloque
  tiene cabecera 32 bytes con ID de relación, longitud original,
  longitud almacenada y reserva de capacidad. La reserva puede superar
  31 bytes. Se verifica alineación, límites y ausencia de solapamiento.
- En bloques sin compresión, prefijo 010203 y double en offset 24 del
  payload: cantidad total de medición. La relación padre/hijo ya está
  verificada por los índices de conceptos/relaciones. No se atribuye
  todavía significado a todos los componentes de cada línea ni se
  interpreta una cantidad comprimida.
- Cuatro variantes oferta comparten mediciones pero no necesariamente
  precios. La comparación de 336 bloques cuenta versiones de archivos,
  no 336 mediciones independientes.

## Reproducción y alcance

- core/certificacion_medic_v6_cyp.py, core/auditoria_mediciones_menfis.py
- scripts/auditar_certificacion_medic_v6.py
- evidencia-certificacion-medic-v6-20261220.json
- evidencia-mediciones-menfis-20261220.json
- 15 pruebas específicas CYP/Menfis superadas (8 y 7 respectivamente).
- Sin activar importaciones editables ni iniciar regresión general;
  pendiente descompresión Menfis, tablas de líneas TBLME v11 y nuevos
  ejemplos de certificaciones con revisiones de precio, deducciones y
  otras condiciones fiscales. No presupone que una base Jet .men sea OLE.

Implementación candidata: https://github.com/jgraciar/ingepresupuestos/commit/38005c4d588860f3f4fdd5dfa8624aeefc07344e
