# Traslado SQLite de mediciones nativas — 21/12/2026

Rama candidata: `candidato-integracion-nativa`. Commit comprobado: `4b0e80bd7a540607fb0722d64fad6d4348ae9096`.

## Cambios

- Exportación e importación selectiva mediante las API existentes de proyecto SQLite. Se copian la planilla activa, sus instantáneas y versiones, y las revisiones completas de los originales a los que apunta, incluido el binario íntegro. Los vínculos a partidas ajenas al proyecto no se copian.
- Las identidades locales de partida, fila y revisión se remapean; se comprueban las filas materializadas, precisión, total, procedencia del binario y versiones. Los estados de revisión de un mismo original se reutilizan solo cuando son exactamente iguales; si difieren se cancela la transacción completa. Se reinstalan los triggers de protección.
- Archivo temporal en el directorio de destino y reemplazo atómico después de comprobar el resultado. Una exportación fallida conserva el fichero anterior. No se permite sobreescribir la base activa.
- La revisión original tiene alcance propio: su copia completa puede incluir grupos no activados en el proyecto seleccionado; no se trasladan las planillas activas de otros proyectos.

## Contraste

18 pruebas específicas correctas, incluidas cuatro nuevas de las API SQLite. Diez originales, 336 planillas y 3730 filas exportadas y reimportadas verificadas; identidades remapeadas, consultas de integridad sin errores, versiones distintas de la revisión y de la planilla conservadas, edición posterior y bloqueo de corrupción. También se probó la reutilización sin duplicar la misma revisión, conflicto, rollback completo, preservación del archivo preexistente y obra convencional. Esquema de prueba reducido con los módulos reales de copia; sin validar el escritorio completo ni ejecutar la regresión general. Sustitutos locales de autenticación y Qt rechazan su uso.

## Pendiente

Validación gráfica del PDF final, conversión ODS real, informes globales con precisión local y exportación BC3 sin degradación. Se mantiene la importación general desactivada y no se modifica main.
