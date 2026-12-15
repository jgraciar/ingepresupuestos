# SPDX-License-Identifier: GPL-3.0-or-later
"""Exportación de precios descompuestos de la biblioteca a FIEBDC.

La biblioteca no registra moneda ni perfil económico por CU. El usuario
debe confirmar una única divisa para la selección. No se convierte moneda.
"""
from decimal import Decimal
from pathlib import Path
import os

from core import database as db
from core.bc3_codigos import CodigosBC3, codigo_origen, anotacion_recurso
from core.bc3_exporter import Concepto, Componente, ErrorExportacionBC3, guardar_bc3
from core.bc3_presupuesto import agregar_descomposicion, _decimal, _TIPOS


def modelo_biblioteca(conn, *, grupos=None, divisa, nombre='Biblioteca de precios'):
    dp=db.get_decimales_ppto()
    dm=db.get_decimales_metrado()
    dr=max(db.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC'))
    if dp!=2:
        raise ErrorExportacionBC3('La relectura actual de BC3 exige importes a dos decimales')
    if grupos is not None:
        grupos=tuple(dict.fromkeys(grupos))
        if not grupos:
            raise ErrorExportacionBC3('Seleccione al menos un grupo')
    sql='SELECT * FROM biblioteca_cu'
    parametros=()
    if grupos is not None:
        sql+=' WHERE grupo IN ('+','.join('?' for _ in grupos)+')'
        parametros=grupos
    cus=conn.execute(sql+' ORDER BY grupo,id',parametros).fetchall()
    if not cus:
        raise ErrorExportacionBC3('No hay precios unitarios seleccionados')
    if grupos is not None and set(grupos)!={c['grupo'] for c in cus}:
        raise ErrorExportacionBC3('Grupo de biblioteca inexistente')
    cs,ds,recursos={}, {}, {}
    capitulos={}
    origenes={cu['id']:codigo_origen(cu['especificaciones']) for cu in cus}
    codigos=CodigosBC3(origenes.values(),reservados=['BIBLIOTECA'])
    def agregar(c):
        k=c.codigo.rstrip('#')
        if k in cs and cs[k]!=c:
            raise ErrorExportacionBC3('Concepto duplicado: '+k)
        cs[k]=c
        return k
    # Los capítulos de una base son agrupaciones de catálogo, no un
    # presupuesto: precios y rendimientos de sus enlaces serán cero.
    agregar(Concepto('BIBLIOTECA##','',nombre,Decimal(0)))
    for cu in cus:
        grupo=cu['grupo'] or 'Sin grupo'
        if grupo not in capitulos:
            g=codigos.asignar(None,'G'+str(len(capitulos)+1))
            capitulos[grupo]=g
            agregar(Concepto(g+'#','',grupo,Decimal(0)))
            ds.setdefault('BIBLIOTECA',[]).append(Componente(g))
        g=capitulos[grupo]
        k=codigos.asignar(origenes[cu['id']],'CU'+str(cu['id']))
        agregar(Concepto(k,cu['unidad'] or '',cu['descripcion'],
            _decimal(cu['costo_unitario']),texto=(cu['especificaciones'] or '').strip()))
        ds.setdefault(g,[]).append(Componente(k,cantidad=Decimal(0)))
        filas=[dict(r) for r in conn.execute(
            """SELECT i.id,i.recurso_id,i.cantidad,i.desperdicio,i.codigo_bc3_origen,
                      r.tipo,r.unidad,r.descripcion,COALESCE(i.precio,r.precio,0) precio
               FROM biblioteca_acu_items i JOIN recursos r ON r.id=i.recurso_id
               WHERE i.cu_id=? ORDER BY i.id""",(cu['id'],))]
        # El importador de bibliotecas solo recupera CU descompuestos.
        # No convertir un precio declarado en un descompuesto inventado.
        if not filas:
            raise ErrorExportacionBC3(f"{cu['descripcion']}: precio sin descomposición; no se puede recuperar como CU")
        if _decimal(db._pu_desde_items(filas))!=_decimal(cu['costo_unitario']):
            raise ErrorExportacionBC3(f"{cu['descripcion']}: coste registrado distinto del análisis")
        base_tipo={'MO':0.0,'MAT':0.0,'EQ':0.0,'SC':0.0}
        base_bruta=0.0
        pct=[]
        for it in filas:
            if (it['unidad'] or '').startswith('%'):
                pct.append(it)
                it['parcial']=0.0
            else:
                it['cantidad']=db.cantidad_efectiva(it['cantidad'],it['desperdicio'],it['tipo'])
                bruto=it['cantidad']*it['precio']
                base_bruta+=bruto
                it['parcial']=db._rn(bruto,dp)
                base_tipo[it['tipo'] if it['tipo'] in base_tipo else 'MAT']+=it['parcial']
        if any(db.base_overhead(it['unidad'])=='PREV' for it in pct):
            db.porcentajes_encadenados(filas,base_bruta)
        else:
            directo=sum(base_tipo.values())
            for it in pct:
                base=db.importe_base_overhead(it['unidad'],base_tipo,directo,base_bruta)
                it['parcial']=db._rn(it['cantidad']/100*base,dp)

        def resolver(it):
            tipo=_TIPOS.get(it['tipo'])
            if tipo is None:
                raise ErrorExportacionBC3(f"{cu['descripcion']}: naturaleza de recurso no representada")
            origen=it.get('codigo_bc3_origen')
            clave=(it['recurso_id'],it['descripcion'],it['unidad'],tipo,_decimal(it['precio']),origen)
            if clave not in recursos:
                h=codigos.asignar_recurso(origen,('SC_' if tipo==0 else 'R')+str(len(recursos)+1),subcontrata=tipo==0)
                recursos[clave]=h
                agregar(Concepto(h,it['unidad'] or 'ud',it['descripcion'],_decimal(it['precio']),tipo,texto=anotacion_recurso(origen,h)))
            return recursos[clave]
        agregar_descomposicion(filas,k,ds,agregar,resolver,cu['descripcion'])
    return (tuple(cs.values()),ds),dict(divisa=divisa,dp=dp,dm=dm,dr=dr,presupuesto=False)


def exportar_biblioteca_bc3(destino, *, divisa, grupos=None, nombre='Biblioteca de precios'):
    destino=Path(destino)
    activa=Path(db.DB_PATH)
    if (destino.resolve()==activa.resolve() or
            (destino.exists() and activa.exists() and os.path.samefile(destino,activa))):
        raise ErrorExportacionBC3('No se puede sobrescribir la base activa')
    conn=db.get_db()
    try:
        conn.execute('BEGIN')
        args,opciones=modelo_biblioteca(conn,grupos=grupos,divisa=divisa,nombre=nombre)
        return guardar_bc3(destino,*args,**opciones)
    finally:
        conn.close()
