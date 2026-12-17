# Validación externa pendiente

La ejecución 50072341552 de cierre de integración nativa obtuvo 2442 pruebas superadas en la regresión principal y 4 pruebas PDF adicionales superadas por separado, 51 subpruebas y ningún fallo. Quedan cinco omisiones correspondientes a la base SQLite de referencia privada del desarrollador original.

Se conservan sin modificación los cinco casos de `tests/test_delphin_selector.py`, que requieren la muestra específica indicada por `INGEPRES_DELPHIN_SAMPLE`. No se sustituye dicha muestra por datos sintéticos ni por bases de otro formato. Si se facilita el original, ejecutar los cinco casos y registrar el resultado. Si no está disponible, el contraste queda a cargo del desarrollador original y se documentará como exclusión justificada, sin contabilizarlo como superado ni bloquear el resto del trabajo. No se incluyen archivos privados en el repositorio.

Las cuatro comprobaciones de PDF se ejecutan en el entorno específico con fuentes aisladas e intérprete virtual: no son omisiones funcionales. Las comprobaciones de referencias públicas y fuentes oficiales también se ejecutaron satisfactoriamente.
