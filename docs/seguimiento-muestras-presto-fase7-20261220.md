# Seguimiento fase 7 — 20/12/2026

El desarrollo de lectores españoles del candidato de integración nativa se ha continuado en [43ae026bb4485adee379a9588dfb68be2f5e1878](https://github.com/jgraciar/ingepresupuestos/commit/43ae026bb4485adee379a9588dfb68be2f5e1878), no en main. No duplicar lectores de las dos ramas.

- [Informe de contraste](https://github.com/jgraciar/ingepresupuestos/blob/43ae026bb4485adee379a9588dfb68be2f5e1878/docs/contraste-muestras-presto-20261220.md).
- [Evidencia estructurada de once originales](https://github.com/jgraciar/ingepresupuestos/blob/43ae026bb4485adee379a9588dfb68be2f5e1878/docs/evidencia-muestras-presto-20261220.json).

Resultados del 20/12: corregido texto UTF-16LE de variables del hospital CSAPG (Presto 22.03, familia 12/revisión 9), GG 13%, BI 6%, IVA 21%, PEM 852.967,69 €, total 1.228.188,18 € conciliado con BC3/PDF. Nuevo lector de auditoría PZH 8.0 para los campos 95–98 del bloque de configuración; Urroz 9/6/21, campo 98 sin semántica confirmada, total documental 455.642,50 €. Curtidores contiene 2 registros de fase 1, uno numérico, 12,14 € provisionales con el precio actual; no se acredita un certificado emitido. Doce pruebas dirigidas locales superadas. Ningún presupuesto o certificado se declara importado en modo editable por esta ampliación.

Siguiente: interpretar campo 13 de relaciones de Les Preses (74 apariciones), 8/21 de Curtidores y campo 5 de medición; contrastar semántica de campo 98 de PZH; resolver diferencia XLSX/BC3 Les Preses (5,31 €); localizar certificado asociado a Curtidores; incorporar las variables verificadas a la ruta de importación sin inferir ausencias o tipos de IVA. Continuar el contraste de nuevos originales. La regresión general permanece aplazada y las ejecuciones integradas fallidas siguen pendientes de resolución; main intacta.
