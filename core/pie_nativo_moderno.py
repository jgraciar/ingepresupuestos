# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura de variables económicas nominales; no sustituye ausencias."""
from dataclasses import dataclass
from decimal import Decimal as D
import math
import re
import struct
from core.indice_conceptos_moderno import leer_indice_conceptos

_NAMES={b'PorGastosGenerales': 'gg',b'PorBenIndustrial':'bi',
        b'PorIVAEjecuci\xf3n':'iva_ejecucion',b'PorIVA':'iva_general'}

@dataclass(frozen=True)
class PieNativo:
    gg: D | None
    bi: D | None
    iva_ejecucion: D | None
    iva_general: D | None


def _tablas(b):
    p=struct.unpack_from('<I',b,4)[0];fin=struct.unpack_from('<Q',b,p+3)[0];ts={}
    while p<fin:
        if p+23>fin:raise ValueError('Directorio truncado.')
        t,k,s,e,n=struct.unpack_from('<HBQQI',b,p)
        if not (1<=k<=8 and p+23+8*k<=fin<=s<=s+e<=len(b)) or t in ts:raise ValueError('Directorio incoherente.')
        ix=struct.unpack_from('<'+'Q'*k,b,p+23);p+=23+8*k;ts[t]=(k,s,e,n,ix)
    return ts


def _registros(b,tabla,familia):
    k,s,e,n,ix=tabla; h=8 if familia==10 else 16; w=72 if familia==10 else 8
    if not (k==(1 if familia==10 else 2) and 0<n<=1000000 and 0<ix[0]<e and all(y-x==n*w for x,y in zip(ix,ix[1:]+(e,)))):raise ValueError('Índice de variables incoherente.')
    indices=[set(struct.unpack_from('<Q',b,s+x+j*w+w-8)[0] for j in range(n)) for x in ix]
    offsets=sorted(indices[0])
    if len(offsets)!=n or offsets[0]!=0 or offsets[-1]>=ix[0] or any(x!=indices[0] for x in indices):raise ValueError('Punteros incoherentes.')
    for i,(a,z) in enumerate(zip(offsets,offsets[1:]+[ix[0]])):
        if z-a<=h:raise ValueError('Registro truncado.')
        l=struct.unpack_from('<I',b,s+a)[0]
        if l+h!=z-a or struct.unpack_from('<I',b,s+a+(4 if familia==10 else 8))[0]!=i or b[s+z-1]!=0:raise ValueError('Registro incoherente.')
        yield b[s+a+h:s+z]


def _texto(r,p,pref):
    if not r.startswith(pref,p):raise ValueError('Campo de texto no reconocido.')
    p+=len(pref);z=r.find(b'\0',p)
    if z<0:raise ValueError('Texto truncado.')
    return r[p:z],z+1


def _descripcion_variable_f12(r, p):
    """Campo 3: descripción de un byte (tipo 1) o UTF-16LE (tipo 0)."""
    if r.startswith(b'\x03\x01', p):
        return _texto(r, p, b'\x03\x01')[1]
    if not r.startswith(b'\x03\x00', p):
        raise ValueError('Codificación de descripción no contrastada.')
    inicio = p + 2
    # El NUL UTF-16 se busca por unidades de código, no por bytes.
    for z in range(inicio, len(r) - 1, 2):
        if r[z:z+2] == b'\0\0':
            try:
                r[inicio:z].decode('utf-16-le', errors='strict')
            except UnicodeError as e:
                raise ValueError('Descripción UTF-16 inválida.') from e
            return z + 2
    raise ValueError('Descripción UTF-16 truncada.')


def leer_pie_nativo(datos, *, ampliar_f10=False):
    i=leer_indice_conceptos(datos);fam=i.familia
    if ampliar_f10 and (fam,i.revision) not in ((10,0),(10,2)):
        raise ValueError('Variante histórica ampliada no contrastada.')
    if (fam,i.revision) not in ((10,2),(12,0),(12,9),(12,10),(12,11)) and not ampliar_f10:
        raise ValueError('Variante no contrastada.')
    ts=_tablas(datos); encontrados={}
    def guardar(nombre,v):
        if nombre in encontrados:raise ValueError('Variable económica duplicada.')
        if v is not None and (not v.is_finite() or not 0<=v<=100):raise ValueError('Porcentaje fuera de rango.')
        encontrados[nombre]=v
    if fam==10:
        for r in _registros(datos,ts[31],fam):
            nombre,p=_texto(r,0,b'\x01')
            if nombre not in _NAMES:continue
            v=None
            if r[p]==2:
                s,p=_texto(r,p,b'\x02')
                if ampliar_f10:s=s.rstrip(b' ')
                if not re.fullmatch(rb'[0-9]+(?:[.,][0-9]+)?',s):raise ValueError('Porcentaje textual inválido.')
                v=D(s.decode('ascii').replace(',','.'))
            _,p=_texto(r,p,b'\x03')
            if r[p:]!=b'\x04\x05\x05\x08\x06\x01\x00':raise ValueError('Tipo de variable no contrastado.')
            guardar(_NAMES[nombre],v)
    else:
        defs={}
        for r in _registros(datos,ts[24],fam):
            clave,p=_texto(r,0,b'\x01\x01')
            if not r.startswith(b'\x02\x01',p):continue
            nombre,p=_texto(r,p,b'\x02\x01')
            if nombre not in _NAMES:continue
            p=_descripcion_variable_f12(r,p)
            if r[p:]!=b'\x04\x05\x05\x01\x17\x0a\x00\x00' or clave in defs or nombre in defs.values():raise ValueError('Definición económica ambigua.')
            defs[clave]=nombre
        for r in _registros(datos,ts[30],fam):
            clave,p=_texto(r,0,b'\x01\x01')
            if clave not in defs:continue
            if r[p:p+5]!=b'\x02\x01\x05\x05\x08' or len(r)!=p+15 or r[p+5]!=0:raise ValueError('Valor económico no contrastado.')
            x=struct.unpack_from('<d',r,p+6)[0]
            if not math.isfinite(x):raise ValueError('Porcentaje inválido.')
            guardar(_NAMES[defs[clave]],D(str(x)))
    return PieNativo(*(encontrados.get(k) for k in ('gg','bi','iva_ejecucion','iva_general')))


@dataclass(frozen=True)
class ImportesPieNativo:
    pem: D
    gg: D
    bi: D
    subtotal: D
    iva: D
    total: D


def calcular_pie_nativo(pem, pie):
    """Proyección española del pie ordinario, sin inferir datos ausentes.

    Exige coincidencia de los dos tipos de IVA cuando ambos existen.
    No generaliza esta fórmula a descuentos, impuestos de certificación
    ni otros regímenes fiscales.
    """
    from decimal import localcontext, ROUND_HALF_UP
    if not isinstance(pem,D) or not pem.is_finite() or pem<0:
        raise ValueError('PEM no representable.')
    if any(v is None or not isinstance(v,D) or not v.is_finite() or not 0<=v<=100
           for v in (pie.gg,pie.bi,pie.iva_ejecucion)):
        raise ValueError('Porcentaje económico ausente o inválido.')
    if pie.iva_general is not None and pie.iva_general!=pie.iva_ejecucion:
        raise ValueError('Tipos de IVA diferentes: régimen no contrastado.')
    with localcontext() as ctx:
        ctx.prec=64
        def r2(v):return v.quantize(D('.01'),rounding=ROUND_HALF_UP)
        if pem!=r2(pem):raise ValueError('Precisión del PEM no contrastada.')
        gg=r2(pem*pie.gg/100); bi=r2(pem*pie.bi/100)
        sub=pem+gg+bi; iva=r2(sub*pie.iva_ejecucion/100)
        return ImportesPieNativo(pem,gg,bi,sub,iva,sub+iva)


def configurar_pie_nativo(conn, proyecto, pem, pie, *, confirmar=False):
    """Configura un pie nuevo en una transacción, nunca sobrescribe uno."""
    from core import database as db
    if confirmar is not True:raise ValueError('Confirme la aplicación del pie económico.')
    if db.get_decimales_ppto()!=2:raise ValueError('Precisión del pie no contrastada.')
    esperado=calcular_pie_nativo(pem,pie)
    conn.execute('SAVEPOINT configurar_pie_nativo')
    try:
        if conn.execute('SELECT 1 FROM pie_rubros WHERE proyecto_id=?',(proyecto,)).fetchone():
            raise ValueError('El proyecto ya tiene pie económico.')
        if D(str(db._rn(db.calcular_totales(proyecto,conn=conn)[1]['cd'],2)))!=pem:
            raise ValueError('PEM del proyecto diferente.')
        conn.execute('UPDATE proyectos SET gf_pct=?,utilidad_pct=?,igv_pct=? WHERE id=?',
                     (float(pie.gg),float(pie.bi),float(pie.iva_ejecucion),proyecto))
        for orden,(codigo,nombre,pct,tipo) in enumerate((
            ('GG','Gastos generales',pie.gg,'pct_cd'),
            ('UTIL','Beneficio industrial',pie.bi,'pct_cd'),
            ('SUB','Presupuesto de ejecución por contrata sin IVA',D(0),'subtotal'),
            ('IGV','IVA',pie.iva_ejecucion,'pct_sub'))):
            conn.execute("""INSERT INTO pie_rubros (proyecto_id,codigo,nombre,pct,activo,orden,tipo,mostrar_pct)
                VALUES (?,?,?,?,1,?,?,?)""",(proyecto,codigo,nombre,float(pct),orden,tipo,int(tipo!='subtotal')))
        comprobar_pie_nativo(db.calcular_totales(proyecto,conn=conn)[1],esperado)
        conn.execute('RELEASE configurar_pie_nativo')
        return esperado
    except BaseException:
        conn.execute('ROLLBACK TO configurar_pie_nativo')
        conn.execute('RELEASE configurar_pie_nativo')
        raise


def comprobar_pie_nativo(tot, esperado):
    from decimal import ROUND_HALF_UP
    reales=tuple(D(str(tot[k])).quantize(D('.01'),rounding=ROUND_HALF_UP)
                 for k in ('cd','gf','utilidad','subtotal','igv','total'))
    if reales!=(esperado.pem,esperado.gg,esperado.bi,esperado.subtotal,esperado.iva,esperado.total):
        raise ValueError('El motor de destino no conserva el pie económico.')

