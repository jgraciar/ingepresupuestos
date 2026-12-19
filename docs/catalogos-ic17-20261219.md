# Fase 7: lectura de los catálogos IC v17

## Separación de presupuestos y catálogos

Se reinterpretaron los 15 estados de catálogo de los artefactos
17240902989 y 17241122454. El lector de presupuesto moderno no
podía leerlos porque la cabecera de concepto tiene distinta
estructura. En lugar de intentar interpretar un único precio
como tres magnitudes de presupuesto, se aplica una lectura propia:

- Cabeceras de tipo 3 y 7: 36 bytes tras los textos de concepto,
  contador de relaciones en la posición 32. El precio de capítulo
  es cero; se admiten capítulos de catálogo vacíos.
- Cabeceras de tipo 2: 44 bytes tras los textos de concepto,
  contador en la posición 40.
- Precio unitario nativo: doble en la posición 5 tras los textos.
  El resto de los campos de los conceptos simples se conserva,
  sin atribuirles significado no demostrado.
- Relaciones: 39 bytes después del código hijo de longitud
  explícita. Tipos 0x21, 0x22, 0x23, 0x29, 0x2b y 0x40 en capítulos;
  tipo 0x40 seguido de 24 bytes nulos en las muestras. En
  descompuestos se contrastan tipos 0, 1 y 2 y un primer candidato
  de rendimiento en la posición 4 de la relación. Se preserva
  el segundo valor y no se interpreta como una medición.
- Se conserva el código, tipo, identificadores, indicadores,
  unidad, resumen, descripción, precio, relaciones y registro
  original de cada concepto. El catálogo no contiene relaciones
  MEDIC/MEDCER de obra. No se asigna automáticamente un importe
  al capítulo ni se aplican los porcentajes de presupuesto.

Los catálogos pueden compartir recursos entre capítulos y
descompuestos. Se admite esa reutilización por identidad del código,
no se duplican conceptos, y se rechazan ciclos, referencias a
hijos inexistentes, duplicados dentro de un padre y conceptos
fuera de la jerarquía. La auditoría selecciona esta ruta si el
contraste presupuestario no es aplicable y la estructura de catálogo
completa se reconoce; distingue explícitamente `no_aplica_catalogo`.

## Contraste económico y cobertura

En la página 12 del PDF `SUPPORT_COURS.pdf` del artefacto
17240902989 se muestran los cinco precios del catálogo de
unidades de obra y sus rendimientos. SHA-256 del PDF:
`477751310b17d18e10e7643d3991fa490ac339f7905f88b96693ffc1e2f1ca6c`.
Los precios que el lector recupera de DBD y DBZ son:

| Concepto | Precio nativo | Suma de rendimientos × precios de hijos, a céntimos |
|---|---:|---:|
| 00111 | 141,39 | 141,39 |
| 00112 | 126,89 | 126,89 |
| 001211 | 43,26 | 43,26 |
| 001212 | 227,42 | 227,42 |
| 001221 | 1271,62 | 1271,62 |

La partida de mano de obra del catálogo corregido también coincide:
69,60. En total, las 12 ocurrencias de descompuestos de los 15
estados coinciden tanto si se redondean los importes por línea
como si se redondea únicamente la suma. No se puede discriminar
entre ambas políticas de redondeo usando estos casos.

Los 15 estados de catálogo contienen 41 711 ocurrencias de conceptos
y 41 968 relaciones; no son todos conceptos diferentes (se incluyen
revisiones y copias). El catálogo de mayor tamaño contiene
20 735 conceptos y 20 854 relaciones en cada una de sus dos
instantáneas completas. No quedan conceptos sin conexión con la
raíz en ninguno de los 15 estados.

| Tipo nativo | Ocurrencias |
|---|---:|
| Raíz (7) | 15 |
| Capítulo (3) | 53 |
| Descompuesto (2) | 12 |
| Tipo 16 | 48 |
| Tipo 48 | 185 |
| Tipo 0 | 41308 |
| Tipo 64 | 90 |

Los tipos 0 y 64 se preservan sin mapear automáticamente a
materiales, maquinaria o porcentajes. Cinco ocurrencias de
conceptos tipo 48 tienen precisión unitaria superior a céntimos;
se conserva el decimal original. No se ha comprobado la
asignación a todas las clases de recurso de la aplicación ni
la interpretación universal de las relaciones de catálogo con
primer valor no nulo.

## Resultado integrado

Se volvió a ejecutar la auditoría coordinada completa sobre los
56 estados desindexados de los tres artefactos (no 56 obras):

- 41 estados de presupuesto: 228 capítulos, 312 partidas,
  todos los importes de capítulo conciliados.
- 15 estados de catálogo leídos: 41 711 ocurrencias de conceptos,
  41 968 relaciones, 12 descompuestos conciliados.
- 123 pruebas dirigidas superadas, ocho nuevas desde el lector
  histórico mixto.

La recuperación de conceptos y la conciliación económica son
resultados de la lectura; no son una confirmación de persistencia
ni una validación general de la aplicación. Todavía deben
contrastarse los descompuestos de los presupuestos, las clases
de recurso, los indicadores de aplicación efectiva de GG/BI e
impuesto, y el flujo de preparación/importación con conservación
de registros fuente. No se ejecutó validación general ni se
fusionó con main.
