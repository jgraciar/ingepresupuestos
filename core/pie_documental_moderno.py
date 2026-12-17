# SPDX-License-Identifier: GPL-3.0-or-later
"""Pie económico documentado; no interpreta porcentajes de la cabecera nativa.

El alcance es el presupuesto antes de impuestos. La evidencia es una extracción
textual de un documento independiente, no una inferencia a partir del PEM.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import re

_IMPORTE = r'([0-9]+(?:\.[0-9]{3})*,[0-9]{2})'
_PCT = r'([0-9]+(?:,[0-9]+)?)'


def _decimal(s):
    return D(s.replace('.', '').replace(',', '.'))


def _r2(v):
    return v.quantize(D('.01'), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class PieDocumentado:
    sha256_pdf: str
    fuente: str
    pagina_detalle: int
    pagina_portada: int
    pem: D
    gg_pct: D
    gg: D
    bi_pct: D
    bi: D
    total_sin_impuestos: D
    total_portada: D
    diferencia_portada: D


def leer_pie_documentado(evidencia, *, pagina_detalle, pagina_portada, pem_esperado):
    """Reconoce un resumen detallado contrastable y su portada por separado.

    Rechaza datos ausentes, ambiguos o económicamente incompatibles. No asigna
    un tipo de IVA ni divide el porcentaje agregado de la portada por conjetura.
    """
    h = evidencia.get('sha256', '')
    fuente = evidencia.get('url', '')
    if not re.fullmatch(r'[0-9a-f]{64}', h) or not fuente.startswith('https://'):
        raise ValueError('Procedencia documental no válida.')
    def lineas(p):
        return set(l.strip() for x in evidencia['hallazgos'] if x['pagina']==p for l in x['lineas'])
    def unico(p, patron):
        encontrados={m.groups() for l in lineas(p) if (m:=re.fullmatch(patron,l,re.I))}
        if len(encontrados)!=1:
            raise ValueError('Campo documental ausente o ambiguo: '+patron)
        return tuple(_decimal(s) for s in encontrados.pop())
    pem,=unico(pagina_detalle,r'PRESUPUESTO DE EJECUCI[ÓO]N MATERIAL\s+'+_IMPORTE)
    gg_pct,gg=unico(pagina_detalle,_PCT+r'\s*%\s+Gastos generales\s*\.+\s*'+_IMPORTE)
    bi_pct,bi=unico(pagina_detalle,_PCT+r'\s*%\s+Beneficio industrial\s*\.+\s*'+_IMPORTE)
    suma,=unico(pagina_detalle,r'Suma\s*\.+\s*'+_IMPORTE)
    total,=unico(pagina_detalle,r'PRESUPUESTO GENERAL\s+'+_IMPORTE)
    pem_portada,=unico(pagina_portada,r'PRESUPUESTO DE EJECUCI[ÓO]N MATERIAL:\s*'+_IMPORTE)
    pct_portada,importe_portada=unico(pagina_portada,r'GASTOS GENERALES Y B\.I\.\s*\('+_PCT+r'%\):\s*'+_IMPORTE)
    total_portada,=unico(pagina_portada,r'TOTAL PRESUPUESTO CONTRATA:\s*'+_IMPORTE)
    with localcontext() as ctx:
        ctx.prec=64
        if (pem!=pem_esperado or pem!=pem_portada or pem<0 or not 0<=gg_pct<=100 or not 0<=bi_pct<=100
                or gg!=_r2(pem*gg_pct/100) or bi!=_r2(pem*bi_pct/100)
                or suma!=gg+bi or total!=pem+suma or pct_portada!=gg_pct+bi_pct
                or importe_portada!=_r2(pem*pct_portada/100) or total_portada!=pem+importe_portada):
            raise ValueError('Pie documental no conciliado.')
    return PieDocumentado(h,fuente,pagina_detalle,pagina_portada,pem,gg_pct,gg,bi_pct,bi,total,total_portada,total_portada-total)


def guardar_pie_documentado(conn, proyecto_id, pie, *, confirmar=False):
    """Configura exclusivamente los dos porcentajes documentados, sin IVA.

    No sobrescribe un pie existente. Verifica los importes con el motor real y
    revierte toda la operación si se pierde la equivalencia.
    """
    from core import database as db
    if confirmar is not True: raise ValueError('Confirme el pie documental sin impuestos.')
    conn.execute('SAVEPOINT pie_documental_moderno')
    try:
        if db.get_decimales_ppto()!=2:
            raise ValueError('Precisión del presupuesto no contrastada.')
        if conn.execute('SELECT 1 FROM pie_rubros WHERE proyecto_id=?',(proyecto_id,)).fetchone():
            raise ValueError('El proyecto ya tiene pie económico.')
        _,tot=db.calcular_totales(proyecto_id,conn=conn)
        if _r2(D(str(tot['cd'])))!=pie.pem:raise ValueError('PEM de destino diferente.')
        for orden,(codigo,nombre,pct) in enumerate((('GG','Gastos generales',pie.gg_pct),('UTIL','Beneficio industrial',pie.bi_pct))):
            conn.execute('''INSERT INTO pie_rubros (proyecto_id,codigo,nombre,pct,activo,orden,tipo,mostrar_pct)
                VALUES (?,?,?,?,1,?,'pct_cd',1)''',(proyecto_id,codigo,nombre,float(pct),orden))
        _,tot=db.calcular_totales(proyecto_id,conn=conn)
        if tuple(_r2(D(str(tot[k]))) for k in ('cd','gf','utilidad','total'))!=(pie.pem,pie.gg,pie.bi,pie.total_sin_impuestos):
            raise ValueError('El motor de destino no reproduce el pie documental.')
        conn.execute('RELEASE pie_documental_moderno')
        return tot
    except BaseException:
        conn.execute('ROLLBACK TO pie_documental_moderno')
        conn.execute('RELEASE pie_documental_moderno')
        raise
