# SPDX-License-Identifier: GPL-3.0-or-later
"""Modalidad estricta de intercambio: conservar precios declarados.

Solo si cada capítulo y la raíz concilian con cantidades y precios a la
precisión indicada. No cambia la modalidad BC3 habitual ni atribuye al
intercambio las ausencias conocidas únicamente en otro formato.
"""
from collections import defaultdict
from dataclasses import dataclass,replace
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import hashlib
from math import prod
from core.contraste_precios_pzh import _conceptos_bc3
from core.contraste_relaciones_pzh import _descomposiciones
from core.relaciones_modernas import RelacionModerna
from core.proyeccion_revision_9_2 import proyectar_jerarquia
from core.descompuestos_revision_9_2 import proyectar_acus
from core.proyeccion_derribo_moderno import red
from core.mediciones_revision_9_2 import Mediciones92,Linea92
from core.proyecto_moderno_9_2 import VistaPrevia92,seleccionar_acus,_validar_importacion,_persistir_proyecto_92
from core.bc3_importer import leer_bc3


@dataclass(frozen=True)
class TextoBC3:
    codigo: bytes
    texto: str
    sha256_texto: str
    contraste: str='sin_contraste'


def _modelo(datos,raiz):
    cs0=_conceptos_bc3(datos);dd=_descomposiciones(datos)
    if any(v is None for v in dd.values()):raise ValueError('Descomposición de intercambio no contrastada.')
    cs={}
    for l in datos.splitlines():
        if not l.startswith(b'~C|'):continue
        f=l.split(b'|');k=f[1].rstrip(b'#')
        if len(f)!=8 or f[6] not in (b'0',b'1',b'2',b'3'):raise ValueError('Naturaleza no contrastada.')
        cl=None if f[1].endswith(b'##') else 4 if f[1].endswith(b'#') else 9 if b'%' in k else {b'0':5,b'1':6,b'2':7,b'3':8}[f[6]]
        u,t,p=cs0[k];cs[k]=SimpleNamespace(codigo=k,clase=cl,precio_0=p,unidad=u,resumen=t)
    if raiz not in cs or cs[raiz].clase is not None:raise ValueError('Raíz de intercambio incorrecta.')
    rr=[]
    for p,ls in dd.items():
        for h,q in ls:
            if p not in cs or h not in cs or h==raiz:raise ValueError('Referencia de intercambio incompleta.')
            i=len(rr);rr.append(RelacionModerna(i,(),p,h,((0,q),),i,0,0))
    j=proyectar_jerarquia(tuple(cs.values()),rr,raiz=raiz,familia=10,revision=0,ampliar_f10=True,capitulo_cero=True)
    fuente=proyectar_acus(tuple(cs.values()),rr,raiz=raiz,familia=10,revision=0,ampliar_f10=True)
    # En BC3 la cantidad porcentual es una tasa de intercambio, no una
    # cantidad nativa de base. No convertirla mediante una regla ajena.
    grupos=tuple(replace(g,lineas=tuple(replace(x,requiere_revision=True) if x.porcentaje else x for x in g.lineas)) for g in fuente)
    activos,auxs,arch=seleccionar_acus(grupos,j.con_descompuesto)
    incluidos=set(activos)|set(auxs)
    compartidos=tuple(sorted({x.codigo for g in grupos if g.codigo in incluidos for x in g.lineas if x.auxiliar and x.codigo in activos}))
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'intercambio.bc3';path.write_bytes(datos);b=leer_bc3(str(path))
    if (b['raiz']!=raiz.decode('cp1252') or b['decimales_medicion']!=2 or b['decimales_linea_medicion']!=2
            or b['rendimientos_vacios_exportador'] or any(b['k'].values()) or b['alias']):
        raise ValueError('Metadatos de intercambio fuera de la modalidad estricta.')
    p=j.presupuesto;fs={(f.padre,f.codigo):f for f in p.filas if not f.titulo}
    if len(fs)!=sum(not f.titulo for f in p.filas) or any(f.cantidad_proyectada!=red(f.cantidad_proyectada,2) for f in p.filas):
        raise ValueError('Partidas o precisión no contrastadas.')
    m={};n=0
    for med in b['mediciones']:
        k=(med['padre'].encode('cp1252'),med['hijo'].encode('cp1252'))
        if k not in fs or k in m or D(str(med['total']))!=fs[k].cantidad_proyectada:
            raise ValueError('Medición de intercambio no conciliada.')
        lineas=[]
        for l in med['lineas']:
            if len(l)!=6 or l[0]:raise ValueError('Fórmula de medición no contrastada.')
            dims=tuple(D(x.replace(',','.')) if x else None for x in l[2:])
            if not any(x is not None for x in dims) or any(x is not None and (not x.is_finite() or x!=red(x,2)) for x in dims):
                raise ValueError('Dimensión de intercambio no contrastada.')
            parcial=red(prod(x for x in dims if x is not None),2)
            lineas.append(Linea92(n,l[1],dims,None,parcial,None,((0,1),)));n+=1
        if lineas and sum((l.parcial for l in lineas),D(0))!=fs[k].cantidad_proyectada:
            raise ValueError('Suma de mediciones no conciliada.')
        m[k]=tuple(lineas)
    ms=Mediciones92(tuple((k,ls) for k,ls in sorted(m.items()) if ls),())
    tx={}
    for l in datos.split(b'~'):
        f=l.strip().split(b'|')
        if f[0]!=b'T':continue
        if len(f)!=4:raise ValueError('Texto de intercambio fuera de alcance.')
        k=f[1].rstrip(b'#')
        if k not in cs or k in tx:raise ValueError('Texto de intercambio sin identidad única.')
        tx[k]=TextoBC3(k,f[2].decode('cp1252'),hashlib.sha256(f[2]).hexdigest())
    textos=tuple(tx[k] for k in sorted(tx))
    tc={x.codigo for x in textos}
    v=VistaPrevia92(datos,hashlib.sha256(datos).hexdigest(),raiz,None,None,p.declarado,None,
        sum(f.titulo for f in p.filas),sum(not f.titulo for f in p.filas),activos,auxs,compartidos,arch,
        len(p.conceptos_fuera_de_raiz),sum(f.cantidad_nativa is None or f.precio_nativo is None for f in p.filas),
        alcance='presupuesto_bc3_precios_declarados_mediciones_textos_acu_parciales',
        incluir_mediciones=True,mediciones_editables=n,textos_concepto=len(textos),textos_presupuesto=sum(f.codigo in tc for f in p.filas),
        formato_origen='BC3',aplicar_pie=False)
    return v,j,grupos,cs,fuente,ms,textos,None,{'regla_porcentual_intercambio_no_convertida':True}


def preparar_proyecto_bc3_conciliado(datos,*,raiz):
    return _modelo(datos,raiz)[0]


def importar_proyecto_bc3_conciliado(conn,v,*,moneda,confirmar=False,aceptar_acu_parciales=False,aceptar_ausencias_proyectadas=False):
    _validar_importacion(v,moneda,confirmar,aceptar_acu_parciales,aceptar_ausencias_proyectadas)
    nuevo,j,grupos,cs,fuente,ms,textos,fases,extra=_modelo(v.original,v.raiz)
    if nuevo!=v:raise ValueError('Vista previa alterada.')
    return _persistir_proyecto_92(conn,v,j,grupos,cs,fuente,ms,textos,fases,moneda=moneda,adicional=extra)
