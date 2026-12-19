# Curva S y seguimiento de certificaciones IC

El modelo de Curva S usa la precisión específica del presupuesto y los
incrementos congelados de la ejecución. Se ordenan por fecha documental y se
agrupan por semana, mes rodante o mes calendario; un importe negativo
(rectificación) se conserva y el horizonte se prolonga hasta el último corte.
Los importes agrupados son diferencias de acumulados de esos incrementos, no
de los porcentajes ni de cantidades multiplicadas por un precio vigente.

Los puntos reales IC se sitúan en sus fechas acreditadas, sin punto cero
inventado. Si falta fecha de inicio real, el eje se ancla al primer corte (no
se toma la fecha de precios ni el plazo por defecto como prueba de inicio).
Si no hay cronograma fechado no se calcula una desviación derivada ficticia.
Cuando sí existe, la distribución respeta el orden de subpresupuestos, las
dependencias, los domingos y los festivos del calendario de la obra, con el
desplazamiento temporal respecto al origen común. El denominador de avance
es el presupuesto vigente; si es cero, el monto permanece visible sin
porcentaje real calculable.

En obras con serie IC, el avance real se deriva únicamente de las
certificaciones, incluidas las nuevas; se inhiben los overrides reales
manuales anteriores y se impide introducir otros. Se mantiene la edición
de programación, reprogramación y etiquetas. Los gráficos admiten
porcentajes negativos y superiores a 100 y los informes incorporan las
fechas de corte y la nota de procedencia. La API de lectura ofrece fecha
de origen del eje, procedencia, cortes, importe nativo y bloqueo de real.

## Contraste dirigido

- Dos series originales y cuatro estados con certificaciones, trasladados
  entre dos bases de datos.
- 12 curvas (4 estados por 3 bases temporales); 33 cortes conciliados,
  contando las revisiones repetidas (8 certificaciones únicas).
- 238 pruebas unitarias de la suite local disponible más 10 pruebas
  funcionales previas específicas de Curva S ejecutadas directamente.
- Pruebas nuevas: precisión, calendario y desplazamiento, rectificaciones,
  extensión del plazo, overrides, presupuesto cero, contenido HTML y DOCX.
- El ODS de una certificación se generó mediante LibreOffice y se inspeccionó
  su XML: importe del período 0,50, acumulado 1,01, procedencia IC.
- DOCX generado y reabierto con las fechas y montos correctos, aislando
  el gráfico y el ajuste tipográfico Qt. El HTML se comprobó sin el PNG Qt.

No se ha comprobado el renderizado de PDF ni la interfaz gráfica Qt.
La prueba del ODS es de certificación individual (no existe un exportador ODS
de la curva en esta intervención). No se inicia la validación general.
