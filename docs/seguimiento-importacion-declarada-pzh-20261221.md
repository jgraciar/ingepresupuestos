# Importación PZH con precios declarados, 21-12-2026

Código validado: `1a4376b12696f9b90c84dac91f27dfdfaab209b8` (rama `candidato-integracion-nativa`).
Muestra OB-3 (originales no redistribuidos). Política estricta permanece por defecto. La alternativa declarada exige contraste PZH/BC3 íntegro y confirmación de los grupos archivados.

## Resultado de importación real en SQLite

| Magnitud | Resultado |
| --- | ---: |
| PEM | 842.818,85 EUR |
| Capítulos | 34 |
| Partidas | 350 |
| Descomposiciones de partidas activadas / archivadas | 233 / 116 |
| Partida sin descomposición nativa | 1 |
| Líneas de medición activadas / archivadas | 848 / 407 |
| Planillas activadas | 328 |
| Porcentajes dinámicos activos (subtotal anterior / CI / prefijo D) | 185 / 147 / 58 |
| Relaciones originales conservadas | 1.975 |
| Registros de fases conservados | 504 |

El precio declarado de un descompuesto discrepante (277,00 EUR; 3 unidades, importe 831,00 EUR) no se sustituye por la suma de recursos. Dos cantidades nativas ausentes y un precio nativo ausente permanecen identificados como ausencia, aunque el BC3 los proyecte a cero. No se convierte la fase 97 en certificaciones. GG 13%, BI 6%, IVA 21% quedan archivados sin aplicación por falta de contraste independiente.

Archivos fuente íntegros conservados en la base con sus SHA-256:
- PZH: 6c8140e4e941954c62229c7b1ca46d1c35fcd15d69c9562b3a2919822fd3125e
- BC3: 0de42491c7f143fde598959ca185c50876b0f4c3d96060fcc7f14f486d944d6b

Comprobaciones: coincidencia a céntimos de los 384 importes jerárquicos, reapertura de SQLite, recuperación de ambos archivos, guardado sin cambios de las 848 líneas activas, edición de recurso D con recálculo de porcentaje, detección de alteración del BC3, reversión ante fallo provocado y salida exclusiva sin sobreescritura. Suite PZH acotada: 103 pruebas, 95 superadas, 8 omitidas por falta de los originales exigidos por otras pruebas. Las cuatro nuevas pruebas pasaron. No regresión general ni interfaz Qt. El entorno no tenía Werkzeug; se usó un sustituto que fallaría si se invocase autenticación, que estas pruebas no ejercitan.

## Uso experimental

```bash
PYTHONPATH=. python scripts/importar_pzh_declarado.py ORIGEN.pzh CONTRASTE.bc3
PYTHONPATH=. python scripts/importar_pzh_declarado.py ORIGEN.pzh CONTRASTE.bc3 --salida NUEVA.db --confirmar --aceptar-parciales
```

La ruta de salida no debe existir; el sistema de archivos necesita admitir enlaces duros. Precisión de trabajo 2/2/4. No hay integración gráfica aún. La procedencia incluye los descompuestos y mediciones archivados; no son editables como tales. Próximo paso: contrastar recursos de clase 5/9 y subanálisis sin aplanarlos, identificar campos de planillas con subtotales (355 filas) y comentarios/vacíos (52), y probar las representaciones correspondientes sin cambiar el PEM. No afirmar importación completa de certificaciones ni compatibilidad universal. 
