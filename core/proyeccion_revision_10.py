# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección de presupuesto simple familia 12/revisión 10.

Los índices adicionales y las ausencias se conservan en el original; no se
les atribuye significado de certificación. No autoriza la importación general.
"""
from collections import defaultdict
from decimal import Decimal as D, localcontext
from core.indice_conceptos_moderno import leer_indice_conceptos
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas
from core.proyeccion_presupuesto_simple_moderno import FilaSimple, PresupuestoSimple, _r2
from core.detalle_presupuesto_simple_moderno import LineaSimple
from core.formulas_mediciones_modernas import leer_formulas_mediciones, reglas_parcial
from core.orden_mediciones_modernas import ordenar_mediciones


def proyectar(conceptos, relaciones, datos, *, raiz):
    cs={c.codigo:c for c in conceptos}
    if len(cs)!=len(conceptos) or raiz not in cs or cs[raiz].clase is not None or cs[raiz].precio_0 is None:
        raise ValueError('Raíz no contrastada.')
    grupos=defaultdict(list)
    for r in relaciones: grupos[r.padre].append(r)
    usados={raiz}; capitulos={raiz}; filas=[]
    def recorrer(padre,ruta):
        rs=grupos[padre]
        if not rs or len(ruta)>=6 or len({r.hijo for r in rs})!=len(rs):
            raise ValueError('Grupo vacío, profundo o repetido.')
        ordinales=[dict(r.campos_adicionales).get(3) for r in rs]
        if all(o is None for o in ordinales):
            rs=sorted(rs,key=lambda r:r.posicion);orden='fisico_sin_ordinal'
        elif all(isinstance(o,bytes) and len(o)==4 and int.from_bytes(o,'little')>0 for o in ordinales) and len(set(ordinales))==len(rs):
            rs=sorted(rs,key=lambda r:int.from_bytes(dict(r.campos_adicionales)[3],'little'));orden='ordinal'
        else: raise ValueError('Orden ambiguo.')
        total=D(0)
        for i,r in enumerate(rs,1):
            if not r.referencia_completa or r.hijo not in cs:
                raise ValueError('Referencia ausente.')
            c=cs[r.hijo]; usados.add(r.hijo); sub=ruta+(i,)
            v=dict(r.valores_5); q=v.get(0); p=c.precio_0
            if p is None or abs(p-_r2(p))>D('1e-10'):
                raise ValueError('Precio no representable.')
            if c.clase==4:
                if r.hijo in capitulos or q not in (None,D(1)) or set(v)-{0,1,2,3} or any(x!=1 for x in v.values()) or datos[r.fin_interpretado:r.fin_registro]!=b'\0':
                    raise ValueError('Capítulo no contrastado.')
                capitulos.add(r.hijo);pos=len(filas);filas.append(None)
                importe=recorrer(r.hijo,sub)
                if importe!=_r2(p):raise ValueError('Capítulo no conciliado.')
                filas[pos]=FilaSimple(sub,r.hijo,padre,True,q,p,D(1),_r2(p),importe,orden)
            elif c.clase==5 and not grupos.get(r.hijo):
                if set(v)-{0,1} or (1 in v and (q is None or v[1]!=1)):
                    raise ValueError('Índice adicional no contrastado.')
                if q is None and datos[r.fin_interpretado:r.fin_registro]!=b'\0':
                    raise ValueError('Ausencia no contrastada.')
                cq=_r2(q) if q is not None else D(0)
                if q is not None and abs(q-cq)>D('1e-10'):raise ValueError('Precisión no representable.')
                importe=_r2(cq*_r2(p))
                filas.append(FilaSimple(sub,r.hijo,padre,False,q,p,cq,_r2(p),importe,orden))
            else: raise ValueError('Clase no representable.')
            total+=importe
        return total
    with localcontext() as ctx:
        ctx.prec=64; total=recorrer(raiz,())
        declarado=_r2(cs[raiz].precio_0)
        if total!=declarado:raise ValueError('Raíz no conciliada.')
    return PresupuestoSimple(raiz,declarado,total,tuple(filas),tuple(sorted(cs.keys()-usados)))


def proyectar_mediciones(presupuesto,registros):
    fs={(f.padre,f.codigo):f for f in presupuesto.filas if not f.titulo}
    if len(fs)!=sum(not f.titulo for f in presupuesto.filas):raise ValueError('Identidad de partida ambigua.')
    ss={s.registro.medicion.identificador:s for s in registros}
    if len(ss)!=len(registros):raise ValueError('Identificador de medición duplicado.')
    resultado={}
    for g in ordenar_mediciones([s.registro.medicion for s in registros]):
        k=(g.padre,g.hijo)
        if k not in fs or g.criterio=='ambiguo':raise ValueError('Medición sin partida u orden ambiguo.')
        ls=[]; subtotales=[]
        for m in g.registros:
            s=ss[m.identificador];r=s.registro
            if not m.referencia_completa or s.expresion is not None or s.fin_interpretado!=m.fin_registro or r.indicadores!=((0,1),) or any(i!=0 for i,v in (*r.subtotales,*r.acumulados)):
                raise ValueError('Medición no contrastada.')
            dims=m.dimensiones
            if len(dims)!=4 or any(v is not None and abs(v-_r2(v))>D('1e-10') for v in dims):raise ValueError('Dimensiones no representables.')
            if r.parcial is None:
                if any(v is not None for v in dims):raise ValueError('Parcial ausente con dimensiones.')
                parcial=D(0)
            else:
                if (2,2) not in reglas_parcial(s):raise ValueError('Parcial no conciliado.')
                parcial=r.parcial
            comentario=m.comentario.decode('cp1252') if isinstance(m.comentario,bytes) else m.comentario
            ls.append(LineaSimple(m.identificador,comentario,tuple(None if v is None else _r2(v) for v in dims),parcial))
            subtotales.extend(v for _,v in r.subtotales)
        total=sum((x.parcial for x in ls),D(0))
        f=fs[k]
        if total!=f.cantidad_proyectada or (subtotales and _r2(sum(subtotales,D(0)))!=total) or (not subtotales and (f.cantidad_nativa is not None or total!=0)):
            raise ValueError('Grupo de mediciones no conciliado.')
        resultado[k]=tuple(ls)
    return resultado


def proyectar_arlegui(datos, *, raiz=b'VS'):
    i=leer_indice_conceptos(datos)
    if (i.familia,i.revision)!=(12,10):raise ValueError('Variante no contrastada.')
    p=proyectar(leer_campos_conceptos(datos),leer_relaciones_modernas(datos,revision=True),datos,raiz=raiz)
    return p,proyectar_mediciones(p,leer_formulas_mediciones(datos))
