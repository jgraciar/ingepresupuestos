# Fase 16 bis — Trabajo multiusuario en red

Estado: planificada. Se incorpora después de la fase 16 (interoperabilidad documental) y antes de la fase 17 (editor visual avanzado de informes). Se conservan las numeraciones y alcance de las fases existentes, incluida la fase 20 ERP. No retrasa las tareas actuales de importación y validación.

## Compatibilidad de partida
El README del proyecto declara compatibilidad multiplataforma, incluido macOS. El usuario confirma que el desarrollador indica que la versión publicada ya es compatible. Por tanto, macOS se trata como compatibilidad existente que debe preservarse y verificarse en las nuevas funcionalidades, no como una migración desde cero. El README consultado distingue la disponibilidad del paquete macOS, todavía indicada como próxima; comprobar los artefactos de distribución y las arquitecturas efectivamente soportadas antes de modificar el empaquetado. No duplicar mecanismos de instalación existentes.

## Objetivo
Editar simultáneamente un presupuesto desde distintos equipos Windows, Linux y macOS en una red local o mediante VPN, sin pérdida de cambios ni inconsistencias económicas. Mantener el modo individual SQLite y sus archivos existentes.

## Desarrollo
- 16B.1 Inventario de acceso a datos y transacciones; separación de persistencia y lógica de negocio. Prototipo de servidor y PostgreSQL; comprobar viabilidad, dependencias, licencias y coste de mantenimiento.
- 16B.2 Servicio de aplicación autenticado (API), migraciones de esquema, importación local a servidor y exportación de copia local verificable. Sin acceso directo de los clientes al archivo SQLite compartido ni exposición pública de la base de datos.
- 16B.3 Usuarios, roles y permisos por proyecto: administración, edición y consulta; permisos específicos para aprobación y cierre de certificaciones. Comprobación de permisos en servidor, TLS cuando proceda y gestión segura de credenciales.
- 16B.4 Concurrencia: versiones de registros, transacciones atómicas, control optimista de conflictos, bloqueo transaccional de operaciones críticas, notificaciones de cambios y actualización de vistas. Nunca sobrescribir silenciosamente una edición ajena. Recalcular importes con las mismas reglas y redondeos del modo local.
- 16B.5 Presupuesto, capítulos, partidas, precios descompuestos, mediciones, bases de precios compartidas, comparativos y certificaciones. Historial con usuario, fecha, operación y revisión; trazabilidad de cierres y reaperturas.
- 16B.6 Gestión de desconexiones, reintentos idempotentes, copias de seguridad y restauración probada. Modo sin conexión colaborativo diferido fuera del alcance inicial.
- 16B.7 Instalación del servidor en red local, configuración de conexión del cliente, documentación, migraciones y validación cruzada Windows/Linux/macOS. Preservar el cliente macOS existente y comprobar Apple Silicon (arm64) e Intel (x86_64), sujeto a las versiones del sistema compatibles con las dependencias; servidor inicialmente en Linux, sin exigir un servidor macOS.

## Criterios de aceptación
1. Tres clientes independientes (Windows, Linux y macOS) editan la misma obra de manera concurrente y conservan cambios en partidas diferentes.
2. Dos clientes que editan la misma partida reciben un conflicto explícito y pueden revisar y resolver las diferencias.
3. Certificar o cerrar un periodo de forma concurrente no duplica importes ni permite modificaciones no autorizadas.
4. Los totales y redondeos de una obra real coinciden entre los modos local y servidor; las exportaciones e informes también son equivalentes.
5. Se verifica el rechazo de operaciones sin permiso, el aislamiento entre obras, la recuperación tras cortes de red y la restauración de copias.
6. Regresión completa del modo SQLite sin servidor y pruebas de integración concurrente con PostgreSQL en CI. Cero omisiones injustificadas.
7. Validar el cliente macOS en las dos arquitecturas previstas, incluidos SQLite local, interfaz Qt, importadores nativos, exportaciones PDF/XLSX, rutas y permisos, red y equivalencia de resultados con Windows/Linux. La fase de distribución verificará el empaquetado macOS existente y solo cubrirá las carencias constatadas, incluida la disponibilidad de .app/.dmg, firma y notarización cuando proceda y se disponga de las credenciales necesarias. La compatibilidad con macOS no se limita al modo multiusuario: se incorpora como requisito transversal de las fases de desarrollo, distribución y validación integral.

No se publica ni se activa por defecto hasta superar los criterios. El editor visual avanzado permanece después de esta fase.
