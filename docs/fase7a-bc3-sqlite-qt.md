# Fase 7A.5 — puente SQLite y Qt (candidato)

Continuación del núcleo de escritura y relectura BC3 (0381ea5), sin mezclar el desarrollo de formatos propietarios. Se recupera y adapta el módulo de presupuesto de exportacion-bc3 a la base integrada actual, junto con la tarjeta de exportación Qt, selección de proyectos por usuario, comprobación de autorización, traducciones en inglés y portugués y pruebas de ciclo completo.

- Exportación económica de partidas, capítulos y subpresupuestos, ACU, auxiliares, texto y mediciones ordinarias. Conversión equivalente de factores adicionales o acero únicamente tras autorización, sin prometer que se reconstruye la planilla original.
- Conservación de cabeceras de procedencia de partidas/capítulos al reimportar archivos propios. Los códigos de recursos no persistidos en el origen se generan de forma inequívoca; su procedencia original no está garantizada.
- K conserva tasas nominales y el PEM. La reimportación mantiene el pie inactivo deliberadamente; no equivale a conservar la activación del pie en SQLite. Pies efectivos no equivalentes al simple GG/BI/IVA con líneas activas se rechazan.
- Proteger base SQLite activa y sus archivos auxiliares, exigir extensión BC3, ejecutar en transacción de lectura y escritura atómica en el destino. Rechazar metrado o rendimiento que exceda precisión activa, desperdicio que perdería cantidad neta y descomposición que no concilie; no mover los decimales globales. La precisión automática por proyecto sigue pendiente; no se ha incorporado la migración masiva del candidato propietario.
- No se exportan historiales de certificaciones, estados de contrato, archivos adjuntos ni todos los metadatos de SQLite. La interfaz lo advierte antes de exportar.
- Pruebas: ciclo SQLite→BC3→SQLite→BC3 (también porcentajes), rechazo de pérdidas, protección de archivo, permisos y flujo Qt. Compilación sintáctica local correcta; validación funcional pendiente de CI Linux/Windows/macOS. Las pruebas deben ejecutarse sin omisiones. No declarar cierre ni fusionar con main.

Siguiente: resolver cualquier fallo del ciclo, continuar con precisión y procedencia por proyecto con migraciones y copias, y contrastar exportación real. Integrar selectivamente en flujo principal solo con regresión y contraste aprobados de ambos candidatos.
