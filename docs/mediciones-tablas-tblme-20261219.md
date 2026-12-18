# Fase 7: tablas de medición nativas TBLME y referencias MEDCER

## Muestras

Se examinó el contenido binario original de los artefactos 17240902989,
17244025091 y 17241122454. El corpus comprende 56 estados de bases
(tripletes completos y revisiones DBZ; incluye duplicados y estados de
una misma obra). Se rechazó el triplete que carece de IDX.

| Variante de TBLME | Registros distintos (SHA-256 del primario) |
|---|---:|
| v4 | 1 |
| v5 | 37 |
| v11 | 69 |
| Total | 107 |

Los 107 registros distintos contienen 857 filas. Incluyendo las revisiones
y duplicados: 487 tablas y 4278 filas. Toda tabla del corpus se ha leído
hasta su último byte. El recuento no equivale a ese número de obras
independientes.

## Estructura observada

Firma ffff, u16 versión, u16 indicador, u32 número de pares de
cabecera; cada par es cadena con longitud u16 seguida de double.
A continuación u32 número de filas y preámbulo 010000 al inicio de
sección (excepto una tabla de una referencia). Tipos de fila
observados: 0, 1, 2, 3, 4, 5, 6, 9 y 10. Los tipos y máscaras se
preservan como datos originales. Las dimensiones ocupan los puestos
marcados en los cuatro bits bajos de la máscara; las ausentes no se
convierten en cero. Tras los doubles aparecen identificadores u32.
Se conservan ambos textos, referencias binarias, extensiones y
metadatos. En v5 la terminación de fila ordinaria es ff; en v11,
ff00. Los enlaces a filas compartidas de tipo 6 tienen estructura
propia (no tienen dicho terminador).

Se han identificado y contrastado estas operaciones: producto de
dimensiones presentes, deducciones con signo negativo, suma de
parciales redondeados, enlaces a otras tablas, una línea RFLMED v11
compartida, coeficiente final de una sola dimensión y fórmulas
aritméticas simples. Las fórmulas no se ejecutan como código:
se analizan con AST restringido, sin llamadas, atributos ni acceso
a objetos. Una operación no corroborada produce un estado pendiente.
Se limitan tamaño, profundidad, longitud, número de filas y
referencias, y se rechazan ciclos, magnitudes no finitas,
interpretaciones ambiguas o datos finales no consumidos.

Los registros secundarios observados tienen dos listas delimitadas
por ffffffff00 con recuento u32 y claves de longitud u8. Se conservan
las dos listas sin inferir su dirección y se comprueba que las claves
se encuentran en la misma base: 20 registros secundarios recuperados
(9 contenidos diferentes). La configuración MEDIC_*_CFG no es una
medición y queda identificada sin interpretar.

## Conciliación

A partir de MEDIC v6 y MEDCER v3/v4/v6, se resuelve cada puesto con
referencia a una tabla. No se asigna a una certificación una medición
de otro puesto. Se contrasta el cálculo por fila redondeada a tres
decimales, precisión respaldada por la coincidencia en estas bases;
no se afirma que todas las obras usen esa precisión. El auditor
exige que la precisión se indique explícitamente.

| Registro que referencia la tabla | Conciliadas | Pendientes |
|---|---:|---:|
| MEDIC v6 | 308 | 1 |
| MEDCER v3/v4/v6 | 172 | 0 |
| Total de puestos con tabla | 480 | 1 |

Contando una vez cada pareja de hash de tabla primaria y cantidad
nativa, se obtienen 103 conciliaciones y una pendiente (104 pares).
No hay diferencias en las cantidades que se han podido recalcular.

En las tablas históricas enlazadas, se verifica 724,722 como resultado
de medición (cantidad, no valor monetario) del registro de línea
compartida, 5,750 y 70,282 en las otras dos tablas y finalmente
(724,722 + 5,750 + 70,282) x 1,2 = 960,905 redondeado a tres
decimales. Se contrastan coeficientes posteriores a la suma sin
duplicar los subtotales.

Excepción única: base corregida de mediciones del ejercicio de
garaje, MEDIC_00000005, puesto 3 (índice desde cero), tabla
TBLME_00000015, valor nativo 73,404. Se recuperaron sus nueve
filas; contiene expresión B+(0.52/3), una deducción y una fila
de subtotal tipo 2, máscara 0008, cuarto valor 2. El significado de
esa dimensión en el subtotal y su intervención exacta en el cálculo
todavía no se han corroborado. Se conserva el registro y se devuelve
pendiente, en lugar de alterar el dato nativo o asumir una fórmula
solamente para lograr la conciliación.

## Pruebas y próximos pasos

68 pruebas específicas superadas (59 anteriores y 9 nuevas).
No se ha ejecutado validación general ni habilitado la persistencia
automática. Queda comprobar la excepción de subtotal, las
configuraciones MEDIC y la vinculación a las unidades de obra y al
modelo importable. El módulo permite contrastar los registros de
cada revisión DBZ por separado mediante su mapa binario desindexado.
