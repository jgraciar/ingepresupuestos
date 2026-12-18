# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura conservadora de tablas MEN 41000, comprimidas o no.

Se conservan los ceros originales, las columnas ausentes, los indicadores y
los comentarios. El cálculo es independiente y no altera los datos leídos.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext, DecimalException
import ast
import math
import struct
from core.contenedor_cfb import CFBInvalido
from core.lectura_men import BloqueMEN, LecturaMEN, contenido_men


@dataclass(frozen=True)
class LineaMedicionMEN:
    indicador: int
    dimensiones: tuple[D | None, ...]
    comentario: bytes


@dataclass(frozen=True)
class MedicionMEN:
    relacion: int
    mascara: int
    cantidad_declarada: D
    lineas: tuple[LineaMedicionMEN, ...]
    cabecera: bytes


def exigir(c, mensaje):
    if not c:
        raise CFBInvalido(mensaje)


def numero(b, off):
    n = struct.unpack_from('<d', b, off)[0]
    exigir(math.isfinite(n) and abs(n) <= 10**15, 'Magnitud de medición MEN inválida.')
    return D(str(n))


def leer_medicion_men(bloque: BloqueMEN):
    return _leer_medicion(bloque.id, contenido_men(bloque))


def _leer_medicion(id_, b):
    exigir(len(b) >= 32 and b[:3] == b'\x01\x02\x03'
            and b[8:24] == bytes(16), 'Cabecera de medición MEN no contrastada.')
    m = b[3]
    exigir(1 <= m <= 15 and m & 1, 'Máscara de columnas MEN no contrastada.')
    n = int.from_bytes(b[4:8], 'little')
    cols = [i for i in range(4) if m & (1 << i)]
    fin = 32 + n + 8*n*len(cols)
    exigir(0 < n <= 100000 and fin+n <= len(b), 'Tabla de medición MEN truncada.')
    indicadores = b[32:32+n]
    exigir(all(x in (0, 69, 71, 80) for x in indicadores),
            'Indicador de línea MEN desconocido.')
    textos = b[fin:].split(b'\0')
    exigir(len(textos) == n+1 and textos[-1] == b'', 'Comentarios MEN incoherentes.')
    resultado = []
    for i, flag in enumerate(indicadores):
        v = [None]*4
        for j, c in enumerate(cols):
            v[c] = numero(b, 32+n+8*(j*n+i))
        resultado.append(LineaMedicionMEN(flag, tuple(v), textos[i]))
    return MedicionMEN(id_, m, numero(b, 24), tuple(resultado), b[:32])


def _centimos(v):
    return v.quantize(D('.01'), rounding=ROUND_HALF_UP)


# Lenguaje de fórmulas observado: a,b,c,d, p (pi), +,-,*,/,^ y paréntesis.
# Nunca eval(), exec(), llamadas, atributos ni acceso a objetos externos.
def _formula(texto, valores):
    exigir(len(texto) <= 256, 'Fórmula MEN demasiado larga.')
    try:
        s = texto.decode('ascii').replace('^', '**')
        t = ast.parse(s, mode='eval')
    except (UnicodeError, SyntaxError, ValueError, RecursionError) as exc:
        raise CFBInvalido('Fórmula MEN no contrastada.') from exc
    exigir(sum(1 for _ in ast.walk(t)) <= 100, 'Fórmula MEN demasiado compleja.')
    entorno = dict(zip('abcd', valores))
    entorno['p'] = D('3.1415926535897932384626433832795028841971693993751')

    def calcular(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            try:
                x = D(ast.get_source_segment(s, n))
            except (TypeError, ValueError, DecimalException) as exc:
                raise CFBInvalido('Literal MEN inválido.') from exc
        elif isinstance(n, ast.Name) and n.id in entorno and entorno[n.id] is not None:
            x = entorno[n.id]
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
            x = calcular(n.operand)
            if isinstance(n.op, ast.USub): x = -x
        elif isinstance(n, ast.BinOp):
            a, b = calcular(n.left), calcular(n.right)
            if isinstance(n.op, ast.Add): x = a+b
            elif isinstance(n.op, ast.Sub): x = a-b
            elif isinstance(n.op, ast.Mult): x = a*b
            elif isinstance(n.op, ast.Div): x = a/b
            elif isinstance(n.op, ast.Pow):
                exigir(b == b.to_integral_value() and abs(b) <= 12,
                        'Exponente MEN no contrastado.')
                x = a**int(b)
            else: raise CFBInvalido('Operador MEN no contrastado.')
        else: raise CFBInvalido('Expresión MEN no contrastada.')
        exigir(x.is_finite() and abs(x) <= D(10)**24, 'Resultado de fórmula MEN inválido.')
        return x

    try:
        return calcular(t.body)
    except DecimalException as exc:
        raise CFBInvalido('Operación de fórmula MEN inválida.') from exc


def calcular_medicion_men(medicion):
    """Suma parciales redondeados; conserva la fórmula activa hasta subtotal.

    Los ceros no computan como factores en una línea ordinaria, pero siguen
    siendo cero cuando se referencian explícitamente en una fórmula.
    """
    activos = None
    parciales = []
    with localcontext() as ctx:
        ctx.prec = 60
        for linea in medicion.lineas:
            flag, v, txt = linea.indicador, linea.dimensiones, linea.comentario
            if flag in (71, 80):
                exigir(not any(x for x in v if x is not None),
                        'Línea de grupo/subtotal MEN con magnitudes no contrastadas.')
                # El subtotal no se suma de nuevo. El comienzo del grupo
                # restaura la operación ordinaria.
                parciales.append(None)
                activos = None
                continue
            if flag == 69:
                exigir(bool(txt), 'Línea de fórmula MEN sin expresión.')
                activos = txt
            if flag == 0 and not any(x for x in v if x is not None):
                parciales.append(D(0))
                continue
            if activos is None:
                parcial = D(1)
                for x in v:
                    if x is not None and x != 0:
                        parcial *= x
            else:
                parcial = _formula(activos, v)
            exigir(abs(parcial) <= D(10)**24, 'Parcial MEN fuera de alcance.')
            parcial = _centimos(parcial)
            parciales.append(parcial)
        total = sum((x for x in parciales if x is not None), D(0))
    return total, tuple(parciales)


def auditar_mediciones_men(lectura: LecturaMEN):
    relaciones = {r.id:r for r in lectura.relaciones}
    salida = []
    for b in lectura.bloques_medicion:
        if b.comprimido:
            try:
                datos = contenido_men(b)
            except CFBInvalido as exc:
                salida.append({'relacion': b.id, 'estado': 'comprimida_pendiente',
                               'motivo': str(exc), 'cantidad_relacion': relaciones[b.id].cantidad})
                continue
        else:
            datos = contenido_men(b)
        try:
            m = _leer_medicion(b.id, datos)
            total, parciales = calcular_medicion_men(m)
            rel = relaciones[b.id].cantidad
            d1 = total-_centimos(m.cantidad_declarada)
            d2 = _centimos(m.cantidad_declarada)-_centimos(rel)
            salida.append({'relacion': b.id, 'estado': 'conciliada' if d1 == d2 == 0 else 'diferencia',
                           'medicion': m, 'cantidad_relacion': rel, 'cantidad_calculada': total,
                           'diferencia_calculo': d1, 'diferencia_relacion': d2, 'parciales': parciales})
        except CFBInvalido as exc:
            salida.append({'relacion': b.id, 'estado': 'variante_pendiente', 'motivo': str(exc),
                           'cantidad_relacion': relaciones[b.id].cantidad})
    return tuple(salida)
