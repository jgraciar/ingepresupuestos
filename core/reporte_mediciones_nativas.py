# SPDX-License-Identifier: GPL-3.0-or-later
"""Representación de lectura de la planilla nativa para informes.

El cálculo pertenece exclusivamente al motor nativo. Las expresiones
exportadas son texto, no fórmulas ejecutables de la hoja de cálculo.
"""
from decimal import Decimal
from html import escape

from core.planilla_nativa_ole import leer_planilla_ole

CABECERAS = ('Fila / marca', 'Texto original', 'Expresión activa',
             'A', 'B', 'C', 'D', 'Parcial')
CABECERAS_PZH = ('Fila / marca', 'Comentario', 'Subtotal / observación',
                 'Unidades', 'Longitud', 'Anchura', 'Altura', 'Parcial')
NOTA_PZH = ('Los subtotales son informativos y no se suman otra vez. Una fila sin unidades aporta cero. '
            'Los valores ausentes en origen se mantienen identificados.')
NOTA = ('Las expresiones se muestran como texto. Una celda vacía no equivale '
        'a cero. Los parciales y el total proceden del cálculo nativo.')


def decimal_texto(valor, separador='.'):
    if valor is None:
        return ''
    return format(Decimal(valor), 'f').replace('.', separador)


def datos_planilla(conn, partida_id):
    """Verifica el estado persistido antes de producir cualquier informe."""
    g=None
    historica=False
    if (conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='planillas_nativas_pzh'").fetchone()
        and conn.execute("SELECT 1 FROM planillas_nativas_pzh WHERE partida_id=?",(partida_id,)).fetchone()):
        from core.planilla_nativa_pzh import leer_planilla_pzh
        g=leer_planilla_pzh(conn,partida_id)
    elif (conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='planillas_historicas_bc3'").fetchone()
        and conn.execute("SELECT 1 FROM planillas_historicas_bc3 WHERE partida_id=?",(partida_id,)).fetchone()):
        from core.planilla_historica_bc3 import leer_planilla_historica
        g=leer_planilla_historica(conn,partida_id)
        historica=True
    if g is not None:
        filas=[]
        for o,f in zip(g['origen']['filas'],g['actual']['filas']):
            nota=('Subtotal de bloque (informativo): '+decimal_texto(f['subtotal'])
                  if f['indicador']==2 else '')
            if f['indicador']==2 and o['subtotal_origen'] is None:
                nota+=' (calculado a partir del BC3)' if historica else ' (sin valor guardado en origen)'
            if f['dimensiones'][0] is None and any(x is not None for x in f['dimensiones'][1:]):
                nota+=(' · ' if nota else '')+'Sin unidades: aporta 0'
            filas.append((str(f['identificador'])+(' / subtotal' if f['indicador']==2 else ''),
                bytes.fromhex(f['comentario_hex']).decode('cp1252'),nota,
                *f['dimensiones'],f['parcial']))
        return {'filas':filas,'total':g['actual']['total'],'precision':g['precision'],'version':g['version'],'tipo_planilla':'BC3 histórico' if historica else 'PZH'}
    g = leer_planilla_ole(conn, partida_id)
    filas = []
    for f in g['actual']['filas']:
        marca = chr(f['marca']) if f['marca'] else ''
        filas.append((str(f['fila']) + (' / ' + marca if marca else ''),
                      bytes.fromhex(f['comentario_hex']).decode('cp1252'),
                      bytes.fromhex(f['formula_hex'] or '').decode('cp1252'),
                      *f['dimensiones'], f['parcial_redondeado']))
    return {'filas': filas, 'total': g['actual']['total'],
            'precision': g['precision'], 'version': g['version']}


def texto_excel(celda, texto):
    """No permitir que un comentario o expresión se convierta en fórmula."""
    celda.value = texto
    celda.data_type = 's'


def numero_excel(celda, valor):
    """Preserva el decimal; usa texto si supera la precisión de Excel."""
    if valor is None:
        return
    d = Decimal(valor)
    t = decimal_texto(d)
    f = float(d)
    if (len(d.normalize().as_tuple().digits) > 15 or
            not (Decimal(str(f)) == d) or (d and abs(d) < Decimal('1e-307'))):
        texto_excel(celda, t)
        return
    celda.value = f
    n = max(0, -d.as_tuple().exponent)
    celda.number_format = '0' + ('.' + '0' * n if n else '')


def hoja_nativa(wb, proyecto, partidas, subnombres=None):
    """Añade una hoja independiente de los metrados convencionales."""
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    from math import ceil

    ws = wb.create_sheet('Metrados nativos')
    widths = (13, 36, 34, 15, 15, 15, 15, 17)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.sheet_view.showGridLines = False
    r = 1

    def banda(t, size=11, gris=False):
        nonlocal r
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
        c = ws.cell(r, 1)
        texto_excel(c, t)
        c.font = Font(name='Inter', size=size, bold=not gris,
                      color='475569' if gris else '1F2A38')
        c.alignment = Alignment(wrap_text=True, vertical='center')
        ws.row_dimensions[r].height = max(18, 14 * ceil(len(t) / 115))
        r += 1

    banda('Hoja de mediciones nativas', 15)
    banda(dict(proyecto).get('nombre') or '')
    banda(NOTA + ' Los números que exceden la precisión de Excel se conservan como texto.', 9, True)
    ultimo_sub = None
    for p, g in partidas:
        nom_sub = (subnombres or {}).get(p['id'])
        if nom_sub and nom_sub != ultimo_sub:
            banda(nom_sub, 12)
            ultimo_sub = nom_sub
        banda(f"{p['item'] or ''}   {p['descripcion'] or ''}")
        banda(f"Unidad: {p['unidad'] or '—'} · Precisión de parciales: "
              f"{g['precision']} decimales · Versión: {g['version']}", 9, True)
        cabeceras=CABECERAS_PZH if g.get('tipo_planilla') in ('PZH','BC3 histórico') else CABECERAS
        if g.get('tipo_planilla') in ('PZH','BC3 histórico'):banda(NOTA_PZH,9,True)
        for i, h in enumerate(cabeceras, 1):
            c = ws.cell(r, i, h)
            c.font = Font(name='Inter', size=10, bold=True, color='FFFFFF')
            c.fill = PatternFill('solid', fgColor='475569')
            c.alignment = Alignment(wrap_text=True)
        ws.row_dimensions[r].height = 19
        r += 1
        for fila in g['filas']:
            for i, v in enumerate(fila, 1):
                c = ws.cell(r, i)
                if i <= 3:
                    texto_excel(c, v)
                else:
                    numero_excel(c, v)
                c.font = Font(name='Inter', size=10, color='1F2A38')
                c.alignment = Alignment(horizontal='left' if i <= 3 else 'right',
                                        vertical='top', wrap_text=True)
            ws.row_dimensions[r].height = max(
                16, 14 * max(ceil(len(str(v or '')) / (w-2))
                             for v, w in zip(fila, widths)))
            r += 1
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
        ws.cell(r, 1, 'Total').font = Font(bold=True)
        numero_excel(ws.cell(r, 8), g['total'])
        ws.cell(r, 8).font = Font(bold=True)
        r += 2
    return ws


def tabla_html(g, unidad='', separador='.'):
    """Tabla para el informe HTML; no reevalúa ni redondea por filas."""
    widths = (9, 20, 20, 10, 10, 10, 10, 11)
    pzh=g.get('tipo_planilla') in ('PZH','BC3 histórico')
    cabeceras=CABECERAS_PZH if pzh else CABECERAS
    encabezado = ''.join(f'<th width="{w}%">{h}</th>'
                         for w, h in zip(widths, cabeceras))
    filas = []
    for i, fila in enumerate(g['filas']):
        contenido = ''.join(
            f'<td{"" if j < 3 else " class=\"r\""}>'
            f'{escape(v if j < 3 else decimal_texto(v, separador))}</td>'
            for j, v in enumerate(fila))
        filas.append(f'<tr class="{"alt" if i % 2 else ""}">{contenido}</tr>')
    filas.append(f'<tr><td colspan="7" class="r"><b>Total ({escape(unidad)})</b></td>'
                 f'<td class="r"><b>{escape(decimal_texto(g["total"], separador))}</b></td></tr>')
    return (f'<p style="font-size:8pt">{escape(NOTA_PZH if pzh else NOTA)}</p>'
            f'<table class="data" width="100%" style="font-size:8pt">'
            f'<thead><tr>{encabezado}</tr></thead><tbody>{"".join(filas)}</tbody></table>')
