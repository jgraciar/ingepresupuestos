# Estado de investigación de formatos nativos V8

Fecha de corte: 2026-12-16.

Se cierra la recopilación intensiva de muestras de esta etapa y se permite continuar con otros formatos. Esto no equivale a declarar el importador completo, ni a publicarlo en la versión estable.

## Capacidades contrastadas

- PZ8/PT8: lectura de conceptos, textos, relaciones, orden, porcentajes y palabras clave; conversión de catálogos y candidato de integración en biblioteca.
- PZH: lectura de mediciones y certificaciones con índices recíprocos, fases, deducciones, dimensiones ausentes, indicadores auxiliares y precios con tres decimales.
- Pruebas específicas de la revisión de cabecera PZH: ejecución 49910523478, Linux y Windows superadas.
- Regresión del candidato V8: ejecución 49897499547 superada.
- Ensayo de ida y vuelta de obra mediante estructuras B/C/R: ejecución 49900051255 superada como ensayo, no como certificación de compatibilidad completa.

## Pendientes que impiden el cierre funcional

1. Integrar la lectura PZH de obra completa, mediciones y fases certificadas en la persistencia e interfaz del candidato actual. Verificar importes y detalle por partida en proyectos independientes, conservando los precios declarados.
2. Distinguir importe del periodo calculado directamente e incremento del acumulado cuando el redondeo produce diferencias. No alterar mediciones para igualar documentos externos. Una muestra histórica presenta discrepancias económicas y de fase que deben registrarse y revisarse.
3. Completar la interpretación de las tablas de mediciones y certificaciones PZ8/PT8 mediante muestras nativas con esas tablas pobladas; el ensayo de escritura B/C/R no demuestra esa compatibilidad.
4. Validar las variantes con fórmulas, precios históricos, revisiones y liquidaciones; mantener bloqueo explícito de datos no interpretados.
5. Ejecutar regresión final Linux/Windows e integración solo cuando se cumplan los criterios de aceptación.

## Continuación de la fase de formatos nativos

Priorizar el formato .prestoobra, del que ya existen muestras; después abordar los demás formatos pendientes, incluido el formato .mp cuya identificación debe verificarse por contenido. Mantener el trabajo experimental separado de la versión estable y no publicar muestras privadas, documentos originales, datos comerciales ni información personal. El cierre de cada formato requiere pruebas de lectura y persistencia reales, no solamente coincidencia de importes o pruebas sintéticas.
