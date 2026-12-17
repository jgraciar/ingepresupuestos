#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste independiente de la jerarquía nativa, sin importar ACU."""
import hashlib
import json
import sys
from pathlib import Path
from decimal import Decimal as D
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.proyeccion_revision_9_2 import proyectar_revision_9_2
from core.pie_nativo_moderno import leer_pie_nativo,calcular_pie_nativo
from core.descompuestos_revision_9_2 import leer_acus_revision_9_2,contrastar_bc3
from collections import Counter

def leer_bc3(datos):
    precios={}; grupos={}
    for l in datos.split(b'~'):
        f=l.strip().split(b'|')
        if f[0]==b'C':
            k=f[1].split(b'\\',1)[0].rstrip(b'#')
            if k in precios:raise ValueError('Concepto BC3 duplicado.')
            precios[k]=D((f[4] or b'0').decode('ascii'))
        if f[0]==b'D':
            k=f[1].rstrip(b'#');v=f[2].rstrip(b'\\').split(b'\\')
            if len(v)%3 or k in grupos:raise ValueError('Grupo BC3 no contrastado.')
            grupos[k]=[(h.rstrip(b'#'),D((a or b'1').decode('ascii'))*D((q or b'0').decode('ascii')))
                       for h,a,q in zip(v[::3],v[1::3],v[2::3])]
    return precios,grupos

def validar(datos,bc3,raiz,esperado):
    j=proyectar_revision_9_2(datos,raiz=raiz)
    p=j.presupuesto; precios,grupos=leer_bc3(bc3)
    por_padre={}
    for f in p.filas:
        por_padre.setdefault(f.padre,[]).append((f.codigo,f.cantidad_proyectada))
        assert precios[f.codigo]==f.precio_proyectado,(f.codigo,'precio')
    for k,ls in por_padre.items():
        assert grupos[k]==ls,(k,'orden o cantidad')
    assert precios[raiz]==p.declarado
    n=(sum(f.titulo for f in p.filas),sum(not f.titulo for f in p.filas),
       sum(f.cantidad_nativa is None or f.precio_nativo is None for f in p.filas),len(por_padre))
    assert n==esperado,n
    pie=leer_pie_nativo(datos)
    imp=calcular_pie_nativo(p.declarado,pie)
    acus=leer_acus_revision_9_2(datos,raiz=raiz)
    contrastar_bc3(acus,precios,grupos)
    registros={f[1].split(b'\\\\',1)[0].rstrip(b'#'):f for l in bc3.split(b'~') if (f:=l.strip().split(b'|'))[0]==b'C'}
    ordinarios9=[x for g in acus for x in g.lineas if x.clase==9 and not x.porcentaje]
    assert len(ordinarios9)==(75 if j.familia==10 else 0)
    assert all(registros[x.codigo][6]==b'0' and registros[x.codigo][2]==(x.unidad or b'') for x in ordinarios9)
    assert all(registros[x.codigo][2]==b'' for g in acus for x in g.lineas if not x.porcentaje and not x.unidad)
    estados=Counter(g.estado for g in acus)
    lineas=[x for g in acus for x in g.lineas]
    diferencias=sum(x.diferencia_redondeo for x in lineas)
    anidados=sum(any(x.auxiliar for x in g.lineas) for g in acus)
    assert (len(acus),len(lineas),diferencias,anidados)==((548,2756,80,6) if j.familia==12 else (251,1048,7,25))
    assert [g.codigo for g in acus if g.estado=='discrepancia']==([] if j.familia==12 else [b'JURCAB'])
    return {'grupos_acu':len(acus),'lineas_acu':len(lineas),'estados_acu':dict(estados),
        'diferencias_redondeo_pct':diferencias,'grupos_anidados':anidados,'familia':j.familia,'revision':j.revision,'capitulos':n[0],'partidas':n[1],
        'relaciones_con_ausencias':n[2],'grupos':n[3],'pem':str(p.declarado),
        'total_pie':str(imp.total),'gg':str(pie.gg),'bi':str(pie.bi),
        'iva':str(pie.iva_ejecucion),'descompuestos_pendientes':len(j.con_descompuesto),
        'estado':'jerarquia_pie_y_acu_contrastados_no_importacion_general'}

if __name__=='__main__':
    args=sys.argv
    d=Path(args[1]).read_bytes(); b=Path(args[2]).read_bytes()
    assert hashlib.sha256(d).hexdigest()==args[4]
    assert hashlib.sha256(b).hexdigest()==args[5]
    print(json.dumps(validar(d,b,args[3].encode('ascii'),tuple(map(int,args[6:10])))))
