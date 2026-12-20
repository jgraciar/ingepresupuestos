# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura estructural de Menfis OLE, sin activar el importador.

No confundir este contenedor con los .men en formato Jet/Access. Los
registros libres no son conceptos ni relaciones vigentes.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import hashlib
import io
import math
import struct

CFB=b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
JET=b'\x00\x01\x00\x00Standard Jet DB\x00'
LIMITE=256*1024*1024
REQUERIDOS=('30000','i30000','c30000','20000','c20000')


@dataclass(frozen=True)
class ConceptoMenfis:
    id: int
    codigo: bytes
    unidad: bytes
    resumen: bytes
    clase: int
    campo124: D
    campo132: D
    campo140: D


@dataclass(frozen=True)
class RelacionMenfis:
    id: int
    padre: int
    hijo: int
    codigo_hijo: bytes
    campo44: D
    variante_parametrica: bool


def _texto(b):
    return b.split(b'\0',1)[0]


def _valor(b,p):
    v=struct.unpack_from('<d',b,p)[0]
    if not math.isfinite(v) or abs(v)>1e15:
        raise ValueError('Número Menfis no contrastado.')
    return D(str(v))


def _cabecera(b,n,w):
    if len(b)!=4*n:
        raise ValueError('Cabecera Menfis truncada.')
    v=struct.unpack('<'+'I'*n,b)
    if v[1]!=w:
        raise ValueError('Ancho de registros Menfis no contrastado.')
    return v


def _tabla(b,w,n,cabeza):
    if len(b)%w or len(b)>LIMITE or not 0<=n<=len(b)//w<=1000000:
        raise ValueError('Tamaño de tabla Menfis incoherente.')
    registros={k+1:b[o:o+w] for k,o in enumerate(range(0,len(b),w))}
    activos={k for k,v in registros.items() if struct.unpack_from('<I',v)[0]}
    libres=set();p=cabeza
    while p:
        if p not in registros or p in activos or p in libres:
            raise ValueError('Lista de registros libres Menfis incoherente.')
        libres.add(p)
        p=struct.unpack_from('<I',registros[p],4)[0]
    if len(activos)!=n or libres!=registros.keys()-activos:
        raise ValueError('Número de registros libres/activos Menfis incoherente.')
    return {k:registros[k] for k in sorted(activos)},len(libres)


def leer_tablas_menfis(flujos):
    """Decodifica flujos identificados previamente, sin depender de OLE."""
    if any(k not in flujos for k in REQUERIDOS):
        raise ValueError('Flujos de Menfis incompletos.')
    c=_cabecera(flujos['c30000'],5,148); r=_cabecera(flujos['c20000'],4,100)
    if c[2]!=16 or c[4] or r[3]:
        raise ValueError('Variante Menfis no contrastada.')
    cs,lc=_tabla(flujos['30000'],148,c[0],c[3])
    rs,lr=_tabla(flujos['20000'],100,r[0],r[2])
    ix=flujos['i30000'];ids=set();codigos=set();conceptos={}
    if len(ix)!=20*c[0]:
        raise ValueError('Índice de conceptos Menfis de longitud incoherente.')
    for p in range(0,len(ix),20):
        k=struct.unpack_from('<I',ix,p)[0]
        code=_texto(ix[p+4:p+20])
        if k not in cs or k in ids or not code or code in codigos or _texto(cs[k][4:20])!=code:
            raise ValueError('Índice de conceptos Menfis incoherente.')
        v=cs[k];ids.add(k);codigos.add(code)
        conceptos[k]=ConceptoMenfis(k,code,_texto(v[20:25]),_texto(v[25:71]),
                                    v[71],_valor(v,124),_valor(v,132),_valor(v,140))
    rel=[]
    for k,v in rs.items():
        _,padre,hijo=struct.unpack_from('<Iii',v)
        code=_texto(v[12:28])
        if padre not in conceptos or not hijo or abs(hijo) not in conceptos:
            raise ValueError('Referencia Menfis inexistente.')
        base=conceptos[abs(hijo)].codigo
        # Identificador negativo enlaza el concepto de base acabado en '$'.
        # El código de la variante sigue distinto y no se instancia.
        if (hijo>0 and code!=base) or (hijo<0 and
                (not base.endswith(b'$') or not code.startswith(base[:-1]) or code==base)):
            raise ValueError('Código e identidad de relación Menfis incoherentes.')
        rel.append(RelacionMenfis(k,padre,hijo,code,_valor(v,44),hijo<0))
    return {'conceptos':tuple(conceptos.values()),'relaciones':tuple(rel),
            'conceptos_libres':lc,'relaciones_libres':lr,'importacion_autorizada':False}


def auditar_tablas_menfis(flujos):
    a=leer_tablas_menfis(flujos)
    cs={c.id:c for c in a['conceptos']};por_padre=defaultdict(list)
    for r in a['relaciones']:por_padre[r.padre].append(r)
    conteo=Counter();desv=[];raices=[]
    with localcontext() as ctx:
        ctx.prec=64
        red=lambda x:x.quantize(D('.01'),rounding=ROUND_HALF_UP)
        for k,r in sorted(por_padre.items()):
            c=cs[k]
            if not c.codigo.endswith(b'#'):
                continue
            if any(x.variante_parametrica for x in r):
                conteo['capitulo_con_variante_no_instanciada']+=1
                continue
            total=sum((red(x.campo44*cs[x.hijo].campo124) for x in r),D(0))
            coincide=red(c.campo124)==total
            conteo['capitulo_'+('coincide' if coincide else 'difiere')]+=1
            if not coincide:
                desv.append({'codigo':c.codigo.decode('cp1252',errors='backslashreplace'),
                             'declarado':str(c.campo124),'suma':str(total)})
            if c.codigo==b'##':
                raices.append({'codigo':'##','importe_declarado':str(c.campo124),
                               'suma':str(total),'coincide':coincide})
    return {'conceptos':len(cs),'relaciones':len(a['relaciones']),
            'conceptos_libres':a['conceptos_libres'],'relaciones_libres':a['relaciones_libres'],
            'variantes_parametricas':sum(r.variante_parametrica for r in a['relaciones']),
            'clases':dict(Counter(c.clase for c in cs.values())),
            'contraste_capitulos':dict(conteo),'discrepancias':desv,
            'raices':raices,'importacion_autorizada':False}


def auditar_menfis(datos):
    if not isinstance(datos,bytes) or not 512<=len(datos)<=LIMITE:
        raise ValueError('Tamaño Menfis fuera de alcance.')
    h=hashlib.sha256(datos).hexdigest()
    if datos.startswith(JET):
        return {'sha256':h,'formato':'Jet/Access','estado':'sin lector contrastado',
                'importacion_autorizada':False}
    if not datos.startswith(CFB):
        raise ValueError('Contenedor Menfis desconocido.')
    # xlrd ya es dependencia del proyecto. Se utiliza únicamente su lector
    # de documentos compuestos, sin ejecutar el programa propietario.
    from xlrd.compdoc import CompDoc
    c=CompDoc(datos,logfile=io.StringIO())
    entradas=[c.dirlist[k] for k in c.dirlist[0].children if c.dirlist[k].etype==2]
    nombres={e.name:e.tot_size for e in entradas}
    if len(nombres)!=len(entradas) or any(k not in nombres for k in REQUERIDOS):
        raise ValueError('Flujos de un contenedor Menfis no corroborados.')
    flujos={k:c.get_named_stream(k) for k in REQUERIDOS}
    if any(v is None or len(v)!=nombres[k] for k,v in flujos.items()):
        raise ValueError('Longitud de flujo Menfis incoherente.')
    return {'sha256':h,'formato':'OLE','flujos_raiz':nombres,**auditar_tablas_menfis(flujos)}
