# COIIC004: inventario de contrastes históricos (21/12/2026)

Antes de retirar de la Biblioteca copias generadas en fases anteriores, se verificaron los tres BC3. Se conserva el BC3 original, los dos grupos distintos de DAT, sus IDX, DBD, PT8/PZ8 y MP; también los originales únicos de certificaciones. Los archivos generados por IngePresupuestos no son originales ni sustituyen a los originales.

| Archivo | Bytes | SHA-256 | C | D | T | Códigos C únicos | Códigos comunes con original | Precio con texto idéntico |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| COIIC004.BC3 | 28144624 | `72e5fc48a16c9cced97472a682c392c3ab2998602903629f629de4bec3a389f4` | 103586 | 9036 | 145875 | 103586 | 103586 | 103586 |
| COIIC004_v8_contraste.bc3 | 21883484 | `2e316af38d8e98d20a6f37b16bd276026c0bb49656c335ada529496a5e65b172` | 103595 | 8503 | 98200 | 103595 | 103586 | 92333 |
| COIIC004_cyp_contraste.bc3 | 22254605 | `b0f202ae229a2586520b84e8390c5addc051f4373ef0b79ca7ceaa0064c2a54a` | 103591 | 8507 | 103151 | 103591 | 103500 | 95199 |

Se dividió por inicio de registro `~` y se tomó el primer código del campo C y el primer valor textual del campo precio. No es una conciliación numérica de precios, pues no normaliza formato decimal ni precios múltiples. El contraste v8 no carece de ningún código original y añade 9; el CYPE carece de 86 códigos originales y añade 91. Ninguno se presenta como importación completa. No se repitieron las importaciones; son resultados históricos. Si se necesitan de nuevo, regenerar a partir de los originales y comprobar diferencias frente a este inventario.

Las auditorías intermedias de Ansoáin y Landaben tienen fuentes idénticas byte a byte a las versiones finales guardadas; se mantienen las versiones finales. El antiguo candidato de informes tiene revisión pública `8867a556995604640d58bc0bfdd969d546d7e657` en el repositorio y su complemento ZIP es idéntico al de `aportaciones-ingepresupuestos.zip`. Se mantienen esas referencias. 

La limpieza afecta a copias y resultados históricos, no a Git, ni al código del importador. Los archivos retirados se mueven a la papelera, no se purgan.
