# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección económica de planillas nativas a líneas M ordinarias FIEBDC.

La especificación 2024 no documenta una correspondencia para las marcas
nativas ni para su estado de fórmula de grupo. No se inventan registros de
extensión ni se escriben fórmulas ejecutables. El estado nativo editable se
conserva mediante la exportación SQLite, no mediante este formato.
"""
from decimal import Decimal as D, localcontext

PREFIJO = 'IP-NATIVA-1 '
RESERVADOS = frozenset('%|~\\#;[]=')


def _texto(v):
    # Escapa la sintaxis de registros/subcampos, así como sus controles y
    # la sintaxis visible de la anotación. No elimina caracteres del texto.
    return ''.join(f'%{ord(c):02X}' if c in RESERVADOS or ord(c)<32 or ord(c)==127
                   else c for c in v)


def _decimal(v):
    return 'ausente' if v is None else format(D(v), 'f')


def _dim_representable(v):
    return len(v.as_tuple().digits) <= 28 and max(0,-v.normalize().as_tuple().exponent)<=6


def lineas_equivalentes(g):
    """Una línea BC3 por cada fila original, con parcial y anotación exactos.

    Conserva las cuatro dimensiones como números cuando su producto es
    exactamente el parcial, no hay fórmula ni factores de cero neutro. En
    los demás casos se escribe la cantidad equivalente en UNIDADES y se
    anotan textualmente los factores, la marca y la expresión originales.
    """
    resultado = []
    total = D(g['actual']['total'])
    precision = g['precision']
    with localcontext() as ctx:
        ctx.prec = 64
        suma = D(0)
        for f in g['actual']['filas']:
            dims = tuple(D(v) if v is not None else None for v in f['dimensiones'])
            parcial = D(f['parcial_redondeado'])
            expresion = bytes.fromhex(f['formula_hex'] or '').decode('cp1252')
            texto = bytes.fromhex(f['comentario_hex']).decode('cp1252')
            producto = D(1)
            for x in dims:
                if x is not None:
                    producto *= x
            directa = (not f['marca'] and not expresion and dims[0] is not None
                       and not any(x == 0 for x in dims[1:] if x is not None)
                       and all(_dim_representable(x) for x in dims if x is not None)
                       and producto == parcial)
            salida = dims if directa else (parcial,None,None,None)
            modo = 'factores' if directa else 'cantidad equivalente'
            marca = chr(f['marca']) if f['marca'] else 'sin marca'
            comentario = (f'{PREFIJO}fila={f["fila"]}; marca={marca}; modo={modo}; '
                          f'precisión={precision}; A={_decimal(dims[0])}; B={_decimal(dims[1])}; '
                          f'C={_decimal(dims[2])}; D={_decimal(dims[3])}; '
                          f'expresión=[{_texto(expresion)}]; texto=[{_texto(texto)}]')
            resultado.append((comentario,*salida,parcial))
            suma += parcial
        if suma != total:
            raise ValueError('Los parciales no concilian con la cantidad nativa.')
    return tuple(resultado)
