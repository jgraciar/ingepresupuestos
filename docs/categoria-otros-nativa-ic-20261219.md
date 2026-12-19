# Naturaleza Otros y ampliación de la materialización (fase 7)

Esta ampliación sucede a `docs/materializacion-nativa-ic-20261219.md`.
El bloqueo de cuatro presupuestos por recursos Otros queda resuelto
en la escritura interna y el motor de cálculo. La regla contrastada
es exclusivamente concepto simple de tipo nativo 0 en relación 2;
el mismo tipo de concepto en una relación no identificada sigue
bloqueado. No se convierte en material ni en subcontrato.

Se añade OTRO al motor, con subtotal separado, orden de grupo y
precisión propia por proyecto y global. Las bases SQLite anteriores
heredan inicialmente los decimales de materiales. Los porcentajes
encadenados incluyen sus importes; los porcentajes sobre materiales
no los incluyen. El prefijo interno 05 no supone ningún índice
oficial ni se asigna automáticamente un índice económico. No se
supone que esta naturaleza admita merma.

## Contraste sobre originales

Relectura de las 56 instantáneas de los artefactos de la fase 7:

| Magnitud | Resultado |
|---|---:|
| Presupuestos materializados | 41 |
| Capítulos | 187 |
| Partidas | 312 |
| Auxiliares | 3 |
| Recursos | 928 |
| Líneas ACU | 2026 |
| Presupuestos exactos al reabrir | 41/41 |
| Presupuestos exactos después de recalcular | 41/41 |
| ACU recalculados | 216 |
| ACU con Otros y subtotal comprobado | 4 |
| Instantáneas sin presupuesto conciliado | 15 |

En 25 estados indeterminados se seleccionó directo expresamente
para el ensayo. Ninguna selección automática se habilita en
producción. Se mantienen los tres decimales de medición y PU,
dos de montos y cuatro de cantidades ACU para este conjunto.

207 pruebas unittest superadas en la copia de trabajo; el módulo
pytest externo de subpartidas no pudo ejecutarse al no disponer
de pytest. No es una validación general de la aplicación. La
autenticación no se probó (dependencia de autenticación no
instalada; se sustituyeron únicamente dos funciones por funciones
que fallan si se invocan).

Pendiente: extender Otros y la precisión del proyecto a las vistas,
a los informes/exportadores y a las rutas de intercambio. No se
expone todavía el escritor interno al usuario. También quedan
pendientes planillas, certificaciones y los formatos nativos no
contrastados. No se integra en main.
