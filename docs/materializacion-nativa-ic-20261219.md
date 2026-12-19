# Materialización transaccional de presupuestos IC (fase 7)

Base: bdefe41e69d5e92b3a15b150f5b46f315ccf214a.

## Precisión por proyecto

`core/precision_proyecto.py` añade una tabla SQLite vinculada a
`proyectos` mediante clave foránea. Guarda de manera independiente
decimales de importes, precio unitario, medición y cantidad ACU por tipo.
Las obras que no tienen fila específica continúan heredando todas las
preferencias globales, incluidas las bases migradas de versiones anteriores.
El contexto de cálculo es local y se restaura incluso ante excepciones;
no cambia la configuración global ni la de otro proyecto.

Se aplica a cálculo de totales, pie de presupuesto, lectura de ACU,
recálculo y propagación a auxiliares, diagnóstico de inconsistencias y
parciales del reparto de insumos. Los importes de los archivos IC
contrastados se mantienen a dos decimales. Se conserva el PU con
tres decimales cuando corresponde. El getter `get_decimales_pu`
expone esa precisión; queda adaptar las vistas y reportes que todavía
obtienen sus decimales globalmente o usan una sola precisión para PU
e importes. No se afirma que toda la interfaz, exportación, el historial
de deshacer ni la duplicación del proyecto estén ya adaptados.
La primitiva de guardado de precisión solo crea la configuración:
cambiar la de un proyecto existente requerirá verificar el efecto
sobre cantidades y ACU previamente guardados.

## Escritor de proyectos

`core/materializacion_nativa_ic.py` ofrece una API interna que
recibe una conexión de la aplicación, una instantánea archivada,
el propietario activo, una precisión explícita y, cuando es necesario,
una elección de escenario. Relee la instantánea, verifica sus huellas
y su auditoría, rechaza los bloqueos y contrasta los cálculos antes
de escribir. No se expone el archivo global por identificador a un
usuario sin control de acceso: ese control deberá formar parte de
la futura acción de importación.

Crea exclusivamente un proyecto nuevo. Guarda:
- Capítulos y partidas ordenados, unidad, textos y mediciones agregadas.
- Precios unitarios, ACU, recursos y sus cantidades, porcentajes
  encadenados y coste candidato cuando forma parte del escenario elegido.
- Subanálisis vinculados, fuera del presupuesto, y grupos de ACU repetidos
  cuando comparten código original.
- Vínculos de procedencia con instantánea, partidas, conceptos, líneas,
  bases y cantidades originales. Se mantiene la instantánea inmutable
  aunque el presupuesto operativo se edite. No se fabrican planillas.
- Porcentajes económicos configurados en líneas inactivas de pie:
  no suma GG, BI o impuestos que no formen parte de la raíz contrastada.

Los nuevos recursos reciben códigos internos libres y el índice
económico oficial queda sin asignar. No se actualizan recursos
preexistentes ni se fusionan códigos nativos solo por tener la misma
descripción. Los recursos nuevos quedan en el catálogo, conforme al
modelo operativo del programa; el borrado del proyecto no los elimina
automáticamente. Los complementos de coste cero se conservan en
la instantánea original, sin emitir consumos ficticios.

El escritor vuelve a leer las líneas persistidas con `get_acu_items`:
comprueba cada parcial y base de porcentaje, cada precio unitario,
cada importe de partida/capítulo, el costo directo y el total,
y las claves foráneas. Cualquier error revierte el proyecto, recursos,
precisiones y procedencia mediante un savepoint; no confirma una
transacción previa del llamador.

Se mantienen bloqueados la categoría OTRO no incorporada aún a
clasificaciones operativas, el precio simple compartido y el caso
de un concepto simultáneamente partida presupuestaria y auxiliar
hasta definir una edición común. Las dos últimas situaciones no
aparecen en el corpus real de esta prueba; se conserva su archivo
nativo sin perder información. Los precios directos no se seleccionan
automáticamente si existe ambigüedad.

## Contraste dirigido de persistencia

Se releyeron registros originales de las 56 instantáneas de los
artefactos ya contrastados. Se archivaron y materializaron los
37 presupuestos aptos en una SQLite temporal inicializada mediante
`database.init_db()`. En una segunda conexión, con preferencias globales
deliberadamente incompatibles (2 decimales en metrados y cantidades
del ACU), se comprobó que la configuración persistida de esos
proyectos (3 en medición y PU, 2 en montos, 4 en cantidades ACU)
prevalece en todas las operaciones probadas.

| Comprobación | Número |
|---|---:|
| Instantáneas leídas | 56 |
| Proyectos operativos creados | 37 |
| Capítulos | 183 |
| Partidas de presupuesto | 280 |
| Auxiliares editables vinculados | 3 |
| Recursos creados | 678 |
| Líneas ACU | 1670 |
| Proyectos exactos tras reapertura | 37 |
| ACU recalculados con el motor real | 184 |
| Proyectos exactos tras recálculo | 37 |
| Proyecciones bloqueadas por OTRO | 4 |
| Instantáneas sin presupuesto conciliado | 15 |

En 23 estados indeterminados se eligió explícitamente directo **solo
en el ensayo**, conservando elección y alternativas en la procedencia.
No se tomó esa decisión por el usuario ni se escribió en su base de
producción. Las pruebas incluyen edición de cantidades, precios
unitarios con subcéntimos, propagación de ACU compartido y auxiliar,
desglose de porcentajes, aislamiento del catálogo, propietario,
fallo simulado con rollback y restauración del contexto.

193 pruebas unitarias dirigidas superadas (9 nuevas). Para ejecutar
el esquema y motor reales en este entorno se sustituyeron únicamente
los dos símbolos de autenticación de una dependencia no instalada
por funciones que fallan si se invocan. No se probó autenticación,
interfaz ni validación general.

Reproducción con las dependencias de la aplicación instaladas:

```sh
PYTHONPATH=. python -m scripts.comprobar_materializacion_nativa_ic \
  --indice nuevas/conceptos/indice.json --artefactos nuevas
```

Siguiente: integrar los decimales en la edición y los informes activos;
implementar la categoría otros con su propio agregado, habilitar
importación con control de acceso a instantáneas, materializar las
planillas y las certificaciones contrastadas, y repetir las pruebas
con las fuentes y revisiones que se incorporen. No se fusionó main.
