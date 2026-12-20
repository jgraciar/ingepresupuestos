# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura acotada de líneas del flujo OLE 41000 sin compresión.

La coincidencia del metrado no autoriza la importación editable. Las marcas,
los ceros originales y los comentarios se conservan; los ceros dimensionales
se usan como factores neutros únicamente en el ensayo de conciliación.
"""
import ast
from decimal import Decimal as D, DecimalException, ROUND_HALF_UP, localcontext
import struct
from core.auditoria_menfis_ole import _valor, LIMITE

_MAX_LINEAS = 100000
_PI = D('3.1415926535897932384626433832795028841971693993751')
_CENT = D('.01')


def _formula(texto):
    """Compila un árbol aritmético restringido, sin eval ni llamadas."""
    if not 1 <= len(texto) <= 256:
        raise ValueError('Longitud de fórmula no contrastada.')
    fuente = texto.decode('ascii').replace('^', '**')
    try:
        nodo = ast.parse(fuente, mode='eval')
    except (SyntaxError, UnicodeError) as exc:
        raise ValueError('Fórmula no contrastada.') from exc
    if sum(1 for _ in ast.walk(nodo)) > 80:
        raise ValueError('Fórmula demasiado compleja.')

    def calcular(n, variables):
        if isinstance(n, ast.Expression):
            return calcular(n.body, variables)
        if isinstance(n, ast.Name) and n.id in variables:
            return variables[n.id]
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            literal = ast.get_source_segment(fuente, n)
            if not literal or len(literal) > 24 or any(c not in '0123456789.' for c in literal):
                raise ValueError('Literal de fórmula no contrastado.')
            v = D(literal)
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
            v = calcular(n.operand, variables)
            v = -v if isinstance(n.op, ast.USub) else v
        elif isinstance(n, ast.BinOp):
            a, b = calcular(n.left, variables), calcular(n.right, variables)
            if isinstance(n.op, ast.Add): v = a + b
            elif isinstance(n.op, ast.Sub): v = a - b
            elif isinstance(n.op, ast.Mult): v = a * b
            elif isinstance(n.op, ast.Div): v = a / b
            elif isinstance(n.op, ast.Pow) and b == b.to_integral_value() and 0 <= b <= 8:
                v = a ** int(b)
            else:
                raise ValueError('Operación de fórmula no contrastada.')
        else:
            raise ValueError('Expresión de fórmula no contrastada.')
        if not v.is_finite() or abs(v) > D('1e30'):
            raise ValueError('Resultado de fórmula fuera de alcance.')
        return v

    # Validación sintáctica completa antes de calcular filas.
    permitidos = (ast.Expression, ast.Name, ast.Load, ast.Constant, ast.UnaryOp,
                  ast.UAdd, ast.USub, ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)
    if any(not isinstance(n, permitidos) or
           (isinstance(n, ast.Name) and n.id not in {'a', 'b', 'c', 'd', 'p'})
           for n in ast.walk(nodo)):
        raise ValueError('Sintaxis de fórmula no contrastada.')
    return lambda dimensiones: calcular(nodo, dict(zip('abcdp', (*dimensiones, _PI))))


def calcular_filas_41000(mascara, entradas, decimales=2):
    """Calcula filas (marca, cuatro Decimal/None, comentario bytes).

    Uso compartido por el lector y la revisión editable. No se asigna
    semántica adicional a G/P ni se alteran los ceros de origen.
    """
    if (mascara not in (1, 3, 7, 11, 15) or type(decimales) is not int
            or not 0 <= decimales <= 6 or not 1 <= len(entradas) <= _MAX_LINEAS):
        raise ValueError('Configuración de líneas no contrastada.')
    filas = []
    formula = formula_texto = None
    formulas = 0
    unidad = D(1).scaleb(-decimales)
    try:
        with localcontext() as ctx:
            ctx.prec = 64
            brutos = []
            for j, (marca, completa, texto) in enumerate(entradas):
                if (len(completa) != 4 or not isinstance(texto, bytes) or b'\0' in texto
                        or len(texto) > LIMITE
                        or any((x is None) != (not mascara & (1 << k))
                               for k, x in enumerate(completa))
                        or any(not isinstance(x,D) or not x.is_finite() or abs(x)>D('1e15')
                               for x in completa if x is not None)):
                    raise ValueError('Dimensiones o comentario incoherentes.')
                dims = [x for x in completa if x is not None]
                if marca in (ord('G'), ord('P')):
                    if any(dims) or (marca == ord('G') and formula is not None):
                        raise ValueError('Marca de línea con dimensiones o fórmula no contrastadas.')
                    if marca == ord('P'):
                        formula = formula_texto = None
                    parcial = D(0)
                elif marca in (0, ord('E')):
                    if marca == ord('E'):
                        if formula is not None or mascara != 15:
                            raise ValueError('Grupo de fórmula no contrastado.')
                        formula = _formula(texto)
                        formula_texto = texto
                        formulas += 1
                    if formula is not None:
                        parcial = formula(completa)
                    else:
                        parcial = dims[0]
                        for valor in dims[1:]:
                            parcial *= valor if valor != 0 else D(1)
                else:
                    raise ValueError('Marca de línea desconocida.')
                brutos.append(parcial)
                filas.append({
                    'fila': j + 1, 'marca': marca,
                    'dimensiones': [str(x) if x is not None else None for x in completa],
                    'comentario_cp1252': texto.decode('cp1252', errors='backslashreplace'),
                    'comentario_hex': texto.hex(),
                    'formula_hex': formula_texto.hex() if formula_texto is not None else None,
                    'parcial_bruto': str(parcial),
                    'parcial_redondeado': str(parcial.quantize(unidad, rounding=ROUND_HALF_UP)),
                })
            if formula is not None:
                raise ValueError('Grupo de fórmula sin cierre contrastado.')
            por_fila = sum((x.quantize(unidad, rounding=ROUND_HALF_UP) for x in brutos), D(0))
            al_final = sum(brutos, D(0)).quantize(unidad, rounding=ROUND_HALF_UP)
    except (DecimalException, UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError('Cálculo de líneas no contrastado.') from exc
    return filas, formulas, por_fila, al_final


def leer_lineas_41000(v):
    """Devuelve detalle y conciliación a dos decimales para una variante verificada.

    La cabecera contiene máscara de columnas, contador de filas, 16 bytes
    aún no interpretados (cero en esta variante) y el total binario. Siguen
    una marca por fila, columnas de doubles y comentarios terminados en NUL.
    """
    if not isinstance(v, bytes) or not 33 <= len(v) <= LIMITE or v[:3] != b'\x01\x02\x03':
        raise ValueError('Cabecera de líneas no contrastada.')
    mascara = v[3]
    if mascara not in (1, 3, 7, 11, 15) or v[8:24] != bytes(16):
        raise ValueError('Variante de líneas no contrastada.')
    n = struct.unpack_from('<I', v, 4)[0]
    columnas = [k for k in range(4) if mascara & (1 << k)]
    inicio = 32 + n
    fin = inicio + 8 * n * len(columnas)
    if not 1 <= n <= _MAX_LINEAS or fin + n > len(v):
        raise ValueError('Número de líneas o dimensiones incoherente.')
    marcas = v[32:inicio]
    textos = v[fin:].split(b'\0', n)
    if len(textos) != n + 1 or textos[-1]:
        raise ValueError('Comentarios de líneas incoherentes.')
    cantidad = _valor(v, 24)
    valores = [[_valor(v, inicio + 8 * (i * n + j)) for j in range(n)]
               for i in range(len(columnas))]
    entradas = []
    for marca, texto, dims in zip(marcas, textos, zip(*valores)):
        completa = [None] * 4
        for k, valor in zip(columnas, dims):
            completa[k] = valor
        entradas.append((marca, completa, texto))
    filas, formulas, por_fila, al_final = calcular_filas_41000(mascara, entradas)
    objetivo = cantidad.quantize(_CENT, rounding=ROUND_HALF_UP)

    estado = ('ambos' if por_fila == al_final == objetivo else
              'fila' if por_fila == objetivo else 'final' if al_final == objetivo else
              'diferente')
    return {'estado': estado, 'mascara': mascara, 'cantidad_total': str(cantidad),
            'lineas': n, 'grupos_formula': formulas, 'suma_por_fila': str(por_fila),
            'suma_al_final': str(al_final), 'filas': filas,
            'importacion_autorizada': False}
