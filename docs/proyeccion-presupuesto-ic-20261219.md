# Preparación de presupuestos IC para la edición

## Modelo de destino

`core/proyeccion_presupuesto_nativo_ic.py` transforma una instantánea
auditada de presupuesto en una previsualización, conservando el orden de
relaciones original, las ocurrencias de partida y el código binario de
origen. Los ítems jerárquicos se numeran independientemente; un concepto
repetido no se fusiona ni se pierde. Los capítulos vacíos permanecen.
Las cantidades, los factores, las referencias de medición, los precios
originales, los textos y los componentes económicos quedan relacionados.

Se conservan los análisis unitarios y auxiliares anidados en su propio
grafo; un concepto auxiliar compuesto se proyecta como subanálisis
(SC es la categoría técnica de enlace del modelo de destino, no una
afirmación de que sea un subcontrato). Los tipos MO, MAT y EQ se trasladan
solo cuando existe correspondencia contrastada. Los complementos de coste
nulo conservan su código y tipo sin generar un consumo ficticio.
Las líneas porcentuales conservan la base de origen, el orden y el
rendimiento, convertido a la unidad de porcentaje encadenado de la app.

Las 56 instantáneas originales presentan dos formas de DG_MONEDA:
`01 01 03 00 45 55 52` (EUR, 54 casos) y un registro histórico de
38 bytes que contiene euro/euros, el símbolo y céntimo/céntimos (2 casos).
Solo se reconocen ambas secuencias completas. No se asigna moneda por
defecto a una forma desconocida.

El coste candidato se incorpora a la proyección de la primera estructura
cuando todos los capítulos exigen ese escenario. Si ambas fórmulas
reproducen los importes y ofrecen PU distintos, queda expresamente
marcado el bloqueo; no se aplica automáticamente GG, BI, impuesto ni
retención. La configuración económica y las alternativas quedan
disponibles en la instantánea, sin declararlas aplicadas.

## Contraste de precisión

Corpus: 56 instantáneas originales de componentes indexados y revisiones
comprimidas. 41 contienen presupuestos conciliados; las restantes
15 no se convierten en proyectos (incluyen catálogos y estados sin
jerarquía presupuestaria contrastada).

| Elementos proyectados (ocurrencias por instantánea) | Cantidad |
|---|---:|
| Capítulos, sin contar raíces | 187 |
| Partidas | 312 |
| Análisis de coste unitario, incluidos auxiliares usados | 216 |
| Líneas de análisis | 1847 |
| Recursos y complementos identificados | 1035 |
| Referencias complementarias de coste cero | 346 |

Resultados reproducibles con la regla de redondeo por línea, sin
alterar valores almacenados:

| Decimales medición / ACU | Total igual (modelo decimal) | Proyección sin bloqueos | Motor real: conciliados / diferencia / incompletos |
|---|---:|---:|---:|
| 2 / 4 | 18 de 41 | 8 | 18 / 19 / 4 |
| 3 / 4 | 41 de 41 | 27 | 37 / 0 / 4 |
| 3 / 6 | 41 de 41 | 27 | 37 / 0 / 4 |
| 6 / 6 | 41 de 41 | 27 | 37 / 0 / 4 |

Con la precisión habitual de 2 decimales de medición, 110 cantidades
no son representables y 108 parciales cambian (104 verificados
directamente por el motor; cuatro estados contienen tipos sin equivalencia
que impiden comprobar todos los análisis). Tres decimales bastan en
todo el corpus para reproducir los importes. No se ha modificado la
configuración global del programa.

A tres decimales persisten 29 ocurrencias con PU ambiguo entre escenarios,
3 PU de precisión superior a céntimos y 4 referencias económicas de
tipo sin equivalencia confirmada (14 instantáneas con algún bloqueo).
Es necesario conservar y resolver esas diferencias antes de autorizar
la conversión. Los recuentos de bloqueos se pueden solapar.

`contrastar_motor_edicion` usa las funciones reales
`database.parcial_wysiwyg` y `database._pu_desde_items`, incluyendo
subanálisis y porcentajes, y rechaza cambios de precisión posteriores
a la proyección. No prueba el cálculo de las fichas que requieren
inventar un tipo de insumo. En este entorno se cargó el motor original,
proporcionando únicamente símbolos de autenticación no utilizados
(la dependencia correspondiente no estaba instalada); no se probó la
autenticación ni el arranque completo de la interfaz.

## Acceso y límites

`proyectar_presupuesto_archivado(conn, iid)` relee los registros,
verifica el archivo y la igualdad de la auditoría. La función interna
`proyectar_presupuesto_archivado_en_aplicacion(iid)` toma las precisiones
activas y contrasta el resultado con el motor, sin escribir presupuestos.
La previsualización es de uso interno; no se expone el archivo global
a usuarios por ID sin controles adicionales de autorización.

La proyección no escribe proyectos, biblioteca, recursos globales ni
certificaciones; no habilita la importación. Debe incorporarse una
precisión propia por proyecto y un escritor transaccional con vínculos
de procedencia, comprobación del cálculo tras reapertura y tratamiento
de conceptos reutilizados. La conversión de planillas y certificaciones
se aborda independientemente. Las demás estructuras se mantienen
archivadas sin perder sus bytes.

Pruebas dirigidas: 179 satisfactorias (13 nuevas). Ejecución reproducible
con las fuentes externas disponibles:

```sh
PYTHONPATH=. python -m scripts.comprobar_proyeccion_presupuesto_ic \
  --indice nuevas/conceptos/indice.json --artefactos nuevas --motor
```

El indicador `--motor` requiere las dependencias de la aplicación.
Sin él se contrasta únicamente la proyección decimal. No se ha ejecutado
una validación global del programa ni una publicación.
