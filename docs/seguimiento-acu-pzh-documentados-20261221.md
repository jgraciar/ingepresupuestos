# ACU PZH documentales: ampliación 21-12-2026

Código validado: `4450b13fa695a80792a95b2a7c608a19a9e3711b`, rama `candidato-integracion-nativa`. Muestra OB-3 (originales no redistribuidos). El análisis del grafo detectó 35 capítulos con relaciones y 349 partidas con descomposición: **no hay grupos auxiliares anidados en esta obra**.

| Magnitud | Anterior | Ampliación optativa |
| --- | ---: | ---: |
| PEM (EUR) | 842.818,85 | 842.818,85 |
| Descomposiciones editables | 233 | 346 |
| Descomposiciones archivadas | 116 | 3 |
| Porcentajes dinámicos | 390 | 586 |
| Líneas de medición editables | 848 | 848 |

113 grupos adicionales habilitados. 114 relaciones de 62 conceptos hoja nativos clase 5/9 con naturaleza BC3 explícita 0: usar la convención existente del importador BC3 (MAT provisional, no naturaleza deducida). Identificación visible «[BC3 tipo 0 sin clasificar]» en la descripción del recurso y procedencia por relación. Un recurso con unidad % ordinaria se representa como ud (%) conservando precio, cantidad y unidad original en el mapa. Las ausencias comprobadas se mantienen diferenciadas del cero: 16 relaciones con precio ausente proyectado a cero, 4 relaciones con condición de cantidad ausente, 64 relaciones con condición de base porcentual ausente (incluidas las dependientes). En total, 186 relaciones proyectadas con uno o varios motivos.

Tres descompuestos quedan sin activar: dos con recursos clase 11 sin clasificación inequívoca y uno cuyo precio declarado no coincide con la suma. El precio de partida y el original completo permanecen intactos. No se asigna a MO por el texto ni se fuerza una suma discrepante.

## Validación

Importación real en SQLite, reapertura, 384 importes jerárquicos a céntimos, cada parcial activo y procedencia, marca de clasificación provisional, revisión de la unidad ordinaria con %, edición de una cantidad inicialmente ausente y propagación al porcentaje, bloqueo sin consentimiento, bloqueo del grupo cuya naturaleza BC3 deja de corroborar el original, recuperación de ambos archivos. 105 pruebas PZH acotadas: 97 aprobadas, 8 omitidas por originales ausentes. Seis pruebas de la variante declarada aprobadas. Werkzeug ausente en la instalación: sustituto que fallaría si se invocase autenticación; autenticación no ensayada. No regresión general ni Qt.

## Uso

La variante previa permanece por defecto. Vista previa:

```bash
PYTHONPATH=. python scripts/importar_pzh_declarado.py ORIGEN.pzh CONTRASTE.bc3 --acu-documentados
```

Para generar BD nueva añadir `--salida NUEVA.db --confirmar --aceptar-parciales --aceptar-acu-documentados`. Sin confirmación no se interpreta el tipo 0 como material provisional. Los informes pueden agruparlo con materiales y su descripción lo identifica. No se afirma clasificación definitiva ni una compatibilidad universal. Pendiente: 407 líneas de medición archivadas en 22 planillas; validar subtotales como marcadores sin duplicar cantidades y conservar comentarios y vacíos. Certificaciones y pie independiente siguen pendientes.
