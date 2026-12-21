# Planillas nativas PZH con subtotales — 21-12-2026

Código validado: `dd5f5be585558708d835cb40ca5b07bc63092d03`, rama `candidato-integracion-nativa`. Muestra OB-3 (originales no redistribuidos). Activación optativa de planillas con campos que el editor ordinario no representa. No se modifica la vía anterior por defecto.

| Magnitud | Anterior | Ampliación |
| --- | ---: | ---: |
| PEM (EUR) | 842.818,85 | 842.818,85 |
| Descompuestos editables | 346 | 346 |
| Descompuestos archivados | 3 | 3 |
| Líneas de medición editables | 848 | 1.255 |
| Líneas archivadas | 407 | 0 |
| Planillas ordinarias / nativas protegidas | 328 / 0 | 328 / 22 |
| Subtotales de bloque preservados | 0 | 47 |

45 subtotales guardados y dos ausentes corroborados a cero. La marca 2 cierra el bloque después de incluir la propia fila; no aporta una segunda cantidad. Una fila con dimensiones y sin unidades aporta cero. Tres filas completamente vacías y un comentario con espacios externos se conservan. Se conserva el dato auxiliar original incluso cuando presenta ruido binario. No se deduce una fórmula de dependencia entre filas por coincidencia de valores; una dimensión que coincide con un subtotal anterior continúa siendo un número literal.

Edición especializada de dimensiones y comentarios con versión, IDs estables, recálculo decimal a dos decimales y verificación del binario y materialización. Los subtotales son informativos, no parciales adicionales. Se bloquean escrituras ordinarias que destruirían las marcas, así como el traslado selectivo SQLite y la exportación BC3 de las planillas nuevas, hasta implementar su correspondencia. Mantener la BD íntegra. Informes nativos de lectura HTML/XLSX distinguen subtotales y ausencias.

## Pruebas

Reapertura de la BD, 384 importes jerárquicos a céntimos, 1.255 filas activas, guardado de las 407 filas nuevas en 22 planillas sin alterar dato, versión o identidad de origen (la versión de edición avanza), modificación de fila marcada sin duplicar subtotal, detección de versión obsoleta, bloqueo de guardado ordinario, rollback de fallo provocado, precisión local, reapertura después de editar, recuperación binaria de ambos originales, CLI con confirmación, HTML y XLSX en memoria, prueba de rechazo de BC3 y traslado selectivo. Suite PZH: 109 ejecutadas, 101 aprobadas, 8 omitidas por falta de muestras. Pruebas específicas adicionales OLE y BC3: 7 aprobadas, 2 omitidas. Werkzeug ausente, sustituto que fallaría si se invocase autenticación; autenticación no ensayada. No regresión general ni Qt.

## Uso

```bash
PYTHONPATH=. python scripts/importar_pzh_declarado.py ORIGEN.pzh CONTRASTE.bc3 --acu-documentados --planillas-pzh
```

Para crear una base nueva añadir `--salida NUEVA.db --confirmar --aceptar-parciales --aceptar-acu-documentados --aceptar-planillas-pzh`.

```bash
PYTHONPATH=. python scripts/editar_planilla_pzh.py NUEVA.db PARTIDA_ID
PYTHONPATH=. python scripts/editar_planilla_pzh.py NUEVA.db PARTIDA_ID --ediciones EDICIONES.json --version N --confirmar
```

La primera orden muestra IDs y versión; el JSON admite una lista de objetos con identificador y dimensiones (cuatro valores, null si ausente) y/o comentario. No cambia la marca ni el original. Pendientes: traslado selectivo y exportación BC3 validada, integración gráfica, 3 descompuestos no equivalentes o sin clasificación inequívoca, certificaciones y pie documental. No interpretar la cobertura de esta muestra como compatibilidad universal.
