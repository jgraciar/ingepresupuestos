# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección opcional de ausencias acreditadas por un BC3 acompañante.

El BC3 confirma valores de intercambio, no recupera datos nativos perdidos.
Se conserva el modelo fuente sin cambios y se devuelve un modelo de cálculo
separado con lista explícita de campos proyectados. Nunca corrige diferencias.
"""
from dataclasses import replace
from decimal import Decimal as D
from core.descompuestos_revision_9_2 import contrastar_bc3
from core.proyeccion_derribo_moderno import red


def leer_contraste_bc3(datos):
    if not isinstance(datos,bytes) or not datos or len(datos)>30*1024*1024:
        raise ValueError('BC3 de contraste no representable.')
    precios={};relaciones={};precios_explicitos=set();cantidades_cero=set()
    for registro in datos.split(b'~'):
        f=registro.strip().split(b'|')
        if f[0]==b'C':
            k=f[1].split(b'\\',1)[0].rstrip(b'#')
            if k in precios:raise ValueError('Concepto BC3 duplicado.')
            v=D((f[4] or b'0').decode('ascii'))
            if not v.is_finite():raise ValueError('Precio BC3 inválido.')
            precios[k]=v
            if f[4]:precios_explicitos.add(k)
        elif f[0]==b'D':
            k=f[1].rstrip(b'#');v=f[2].rstrip(b'\\').split(b'\\')
            if len(v)%3 or k in relaciones:raise ValueError('Grupo BC3 no representable.')
            ls=[]
            for h,a,q in zip(v[::3],v[1::3],v[2::3]):
                h=h.rstrip(b'#')
                factor=D((a or b'1').decode('ascii'));cantidad=D((q or b'0').decode('ascii'))
                if not factor.is_finite() or not cantidad.is_finite():raise ValueError('Cantidad BC3 inválida.')
                ls.append((h,factor*cantidad))
                if q and cantidad==0:cantidades_cero.add((k,h))
            relaciones[k]=ls
    return precios,relaciones,precios_explicitos,cantidades_cero


def proyectar_ausencias_con_bc3(j,grupos,bc3):
    """Contrasta toda la obra antes de utilizar ceros de intercambio.

    Solo actúa sobre grupos con ausencias ordinarias o PU ausente. El grupo
    debe quedar conciliado y cada campo ordinario ausente debe corresponder
    a cero explícito en el BC3. Un PU declarado discrepante no se toca.
    """
    precios,relaciones,precios_explicitos,cantidades_cero=leer_contraste_bc3(bc3)
    p=j.presupuesto;por_padre={}
    if precios.get(p.raiz)!=p.declarado:raise ValueError('Raíz BC3 diferente.')
    for f in p.filas:
        if precios.get(f.codigo)!=f.precio_proyectado:
            raise ValueError('Precio presupuestario BC3 diferente.')
        por_padre.setdefault(f.padre,[]).append((f.codigo,f.cantidad_proyectada))
    if any(relaciones.get(k)!=ls for k,ls in por_padre.items()):
        raise ValueError('Jerarquía BC3 diferente.')
    contrastar_bc3(grupos,precios,relaciones)
    salida=[];trazas=[]
    for g in grupos:
        if g.estado=='discrepancia' or not (g.declarado is None or any(
                not x.porcentaje and (x.cantidad_nativa is None or x.precio_nativo is None)
                for x in g.lineas)):
            salida.append(g);continue
        if g.declarado is None and (g.codigo not in precios_explicitos or precios[g.codigo]!=0):
            salida.append(g);continue
        if len({x.codigo for x in g.lineas})!=len(g.lineas):
            salida.append(g);continue
        prev=[];cambios=[];ok=True
        for x in g.lineas:
            q=x.cantidad_nativa;pu=x.precio_nativo;campos=[]
            if pu is None:
                if x.auxiliar or x.porcentaje or x.codigo not in precios_explicitos or precios[x.codigo]!=0:
                    ok=False;break
                pu=D(0);campos.append('precio')
            if q is None:
                if x.auxiliar or (g.codigo,x.codigo) not in cantidades_cero:
                    ok=False;break
                if x.porcentaje:
                    mascara=x.codigo.split(b'%',1)[0]
                    base=sum((a.parcial for a in prev if a.codigo.startswith(mascara)),D(0))
                    if base!=0 or x.parcial!=0 or mascara not in (b'',b'F',b'U'):
                        ok=False;break
                    x=replace(x,base_observada=base,base_anterior=base)
                q=D(0);campos.append('cantidad')
            if campos:
                if x.parcial!=0 or red(red(q,3)*red(pu,2),2)!=x.parcial:
                    ok=False;break
                x=replace(x,cantidad_nativa=q,precio_nativo=pu,requiere_revision=False)
                cambios.append((x.codigo,tuple(campos)))
            prev.append(x)
        if ok:
            declarado=g.declarado if g.declarado is not None else D(0)
            nuevo=replace(g,declarado=declarado,lineas=tuple(prev))
            if nuevo.estado=='conciliado':
                if g.declarado is None:cambios.append((g.codigo,('precio_grupo',)))
                salida.append(nuevo);trazas.append((g.codigo,tuple(cambios)));continue
        salida.append(g)
    return tuple(salida),tuple(trazas)
