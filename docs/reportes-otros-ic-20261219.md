# Presentación y reportes de la naturaleza Otros (fase 7)

Base: 141d48531dfe9f14db13b3228bc3da4fc6d86dcf.

El ámbito de precisión de cada proyecto se aplica al generador de
documentos junto al de la moneda, y se restaura al terminar. Las
vistas de presupuesto, ACU, insumos, resumen y entradas principales
de medición utilizan un contexto equivalente; la huella de repintado
incluye PU y Otros. Los catálogos y el selector incorporan el tipo.
Se puede conservar un recurso sin índice asignado al editarlo o
duplicarlo: el prefijo del código interno no demuestra un índice.

En Excel y en los cuerpos HTML de informes se añaden los grupos,
subtotales y leyendas Otros. Los campos principales de precio
unitario, cantidad e importe emplean sus precisiones respectivas.
Las rutas antiguas de ACU que volvían a multiplicar precio y
cantidad leen ahora los parciales del motor, incluidas las bases
porcentuales encadenadas. El resumen de Word/PDF distingue Otros
de los materiales y en el gráfico de distribución.

La agrupación económica por índice conserva Otros sin índice como
no asignado (centinela 00); bloquea generar automáticamente una
fórmula con ese supuesto. La fórmula antigua de tres componentes
tampoco reclasifica Otros como material. No se asigna un índice ni
se valida una fórmula legal por inferencia.

## Pruebas dirigidas

- Cuatro presupuestos IC reales con Otros: 4 libros XLSX de
  presupuesto, 4 de ACU y 4 de insumos generados y reabiertos.
- Los cuatro parciales Otros de ACU y sus subtotales consolidados
  coinciden con el motor, y el total de cada libro de presupuesto
  coincide con el original. Las cantidades y PU tienen tres
  decimales y los parciales dos donde corresponde.
- 212 pruebas unittest ejecutadas y superadas (5 nuevas).
- Se comprobó el contenido HTML de presupuesto, ACU e insumos con
  una muestra controlada que incluye cantidades de tres decimales
  y Otros. Para ese HTML se sustituyó únicamente la medición
  tipográfica; no se renderizó un PDF. Los libros XLSX se generaron
  con openpyxl sin sustituir el cálculo ni su escritura.

En este entorno no están instalados PySide6, pytest ni Werkzeug:
se sustituyeron los símbolos de importación de Qt/autenticación
por funciones que fallan si se usan. No se probó la GUI, el trazado
del gráfico, el Word visual ni la autenticación; tampoco la suite
externa de pytest. La compilación de los módulos cambiados sí se
comprobó. No se trata de la validación general.

Reproducción con dependencias instaladas:

```sh
PYTHONPATH=. python -m scripts.comprobar_reportes_otros_ic \
  --indice nuevas/conceptos/indice.json --artefactos nuevas
```

Quedan: comprobar presentación visual en Qt/Word, el resto de
rutas de exportación e intercambio (BC3 y copia/importación .db,
incluida precisión y procedencia), completar la precisión en
delegados y diálogos secundarios, y materializar planillas y
certificaciones. El escritor nativo sigue sin exposición pública.
No se integra en main.
