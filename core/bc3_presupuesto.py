# SPDX-License-Identifier: GPL-3.0-or-later
"""Adaptador de presupuestos SQLite al modelo de exportación BC3.

Se exporta el coste de ejecución del árbol, no el total con impuestos.
Los porcentajes del pie simple viajan como información en ~K. Las
situaciones todavía no representables provocan un error explícito.
"""
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import os

from core import database as db
from core.bc3_codigos import CodigosBC3, codigo_origen, anotacion_recurso
from core.bc3_exporter import (
    Concepto, Componente, Medicion, ErrorExportacionBC3, guardar_bc3,
)

_DIVISAS = {
    'Euros':'EUR','Dólares':'USD','Soles':'PEN','Pesos Chilenos':'CLP',
    'Pesos Colombianos':'COP','Bolivianos':'BOB','Reales':'BRL',
    'Pesos Argentinos':'ARS','Guaraníes':'PYG','Pesos Uruguayos':'UYU',
    'Pesos Mexicanos':'MXN',
}
_TIPOS = {'MO':1,'EQ':2,'MAT':3,'SC':0}


def _decimal(n):
    return Decimal(str(n if n is not None else 0))


def agregar_descomposicion(filas,k,ds,agregar,resolver_normal,referencia, prefijo_pct=''):
    """Correspondencia común de bases porcentuales para proyecto y biblioteca."""
    def enlace(p,h,cantidad):
        ds.setdefault(p,[]).append(Componente(h,cantidad=cantidad))
    normales=[it for it in filas if not (it['unidad'] or '').startswith('%')]
    porcentajes=[it for it in filas if (it['unidad'] or '').startswith('%')]
    if any(db.base_overhead(it['unidad'])=='PREV' for it in porcentajes):
        ordenadas=sorted(filas,key=lambda it:it['id'])
    else:
        # FIEBDC necesita que las bases precedan al porcentaje. CI
        # directo antes de otros porcentajes permite conservarlo dinámico.
        ordenadas=normales+sorted(porcentajes,key=lambda it:db.base_overhead(it['unidad'])!='CI')
    anteriores=[]
    for it in ordenadas:
        if (it['unidad'] or '').startswith('%'):
            from dataclasses import replace
            base=db.base_overhead(it['unidad'])
            if it['unidad'].lower().strip() not in ('%mo','%mt','%mat','%eq','%ci','%prev','%ci_prev'):
                raise ErrorExportacionBC3(f"{referencia}: porcentaje no representable: {it['unidad']}")
            if base=='PREV':
                cubiertas=list(range(len(anteriores)))
            elif base=='CI':
                cubiertas=[n for n,x in enumerate(anteriores) if not (x['unidad'] or '').startswith('%')]
                if len(cubiertas)!=len(normales) or len(cubiertas)!=len(anteriores):
                    raise ErrorExportacionBC3(f"{referencia}: CI directo con secuencia no representable")
            else:
                cubiertas=[n for n,x in enumerate(anteriores)
                           if x['tipo']==base and not (x['unidad'] or '').startswith('%')]
                if len(cubiertas)!=sum(x['tipo']==base for x in normales):
                    raise ErrorExportacionBC3(f"{referencia}: base porcentual posterior")
            if not cubiertas:
                raise ErrorExportacionBC3(f"{referencia}: porcentaje sin base")
            tasa=_decimal(it['cantidad'])
            h=('%CI_' if base=='CI' or it['unidad'].lower().strip()=='%ci_prev' else '%P_')+prefijo_pct+str(it['id'])
            importe=sum((_decimal(anteriores[n]['parcial']) for n in cubiertas),Decimal(0))
            if (importe*tasa/100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)!=_decimal(it['parcial']):
                raise ErrorExportacionBC3(f"{referencia}: base porcentual no concilia")
            agregar(Concepto(h,'%',it['descripcion'],tasa,texto=anotacion_recurso(it.get('codigo_bc3_origen'),h)))
            for n in cubiertas:
                anterior=ds[k][n]
                ds[k][n]=replace(anterior,porcentajes=anterior.porcentajes+(h,))
            enlace(k,h,tasa/100)
            anteriores.append(it)
            continue
        h=resolver_normal(it)
        enlace(k,h,_decimal(it['cantidad']))
        anteriores.append(it)


def modelo_presupuesto(conn, pid, *, permitir_mediciones_equivalentes=False):
    # La rama de integración nativa aún no contiene el módulo de perfiles
    # por proyecto del exportador original. Cuando esté disponible, úselo.
    try:
        from core.precision_proyecto import proyecto
    except ModuleNotFoundError as e:
        if e.name != 'core.precision_proyecto':
            raise
        return _modelo_presupuesto(conn,pid,permitir_mediciones_equivalentes=permitir_mediciones_equivalentes)
    with proyecto(conn,pid):
        return _modelo_presupuesto(conn,pid,permitir_mediciones_equivalentes=permitir_mediciones_equivalentes)


def _modelo_presupuesto(conn, pid, *, permitir_mediciones_equivalentes=False):
    """Construye el modelo a partir de una única transacción de lectura."""
    proyecto=conn.execute('SELECT * FROM proyectos WHERE id=?',(pid,)).fetchone()
    if proyecto is None:
        raise ErrorExportacionBC3('Proyecto inexistente')
    divisa=_DIVISAS.get(proyecto['moneda'])
    if divisa is None:
        raise ErrorExportacionBC3('Divisa del proyecto no admitida')
    dp,dm_base=db.get_decimales_ppto(),db.get_decimales_metrado()
    from core.planilla_nativa_ole import leer_planilla_ole
    from core.bc3_mediciones_nativas import lineas_equivalentes
    if (conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='planillas_nativas_pzh'").fetchone()
        and conn.execute('SELECT 1 FROM planillas_nativas_pzh n JOIN partidas p ON p.id=n.partida_id WHERE p.proyecto_id=?',(pid,)).fetchone()):
        raise ErrorExportacionBC3('La exportación de planillas PZH con subtotales aún no está validada; conserve la base SQLite íntegra.')
    if (conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='planillas_historicas_bc3'").fetchone()
        and conn.execute('SELECT 1 FROM planillas_historicas_bc3 n JOIN partidas p ON p.id=n.partida_id WHERE p.proyecto_id=?',(pid,)).fetchone()):
        raise ErrorExportacionBC3('Seleccione la revisión explícita de mediciones BC3 históricas; la exportación ordinaria no conserva sus marcas.')
    prec_nativas=db.precisiones_metrado_nativas(conn)
    nativas={}
    for p in conn.execute('SELECT id,item,es_titulo,es_subanalisis FROM partidas WHERE proyecto_id=?',(pid,)):
        if p['id'] not in prec_nativas:
            continue
        if not permitir_mediciones_equivalentes:
            raise ErrorExportacionBC3(f"{p['item']}: la planilla nativa requiere autorización de conversión equivalente; use SQLite para conservarla editable")
        if p['es_titulo'] or p['es_subanalisis']:
            raise ErrorExportacionBC3(f"{p['item']}: partida nativa incompatible")
        nativas[p['id']]=leer_planilla_ole(conn,p['id'])
    dm=max([dm_base]+[g['precision'] for g in nativas.values()])
    dr=max(db.get_decimales_cant_acu(t) for t in ('MO','EQ','MAT','SC'))
    if dp!=2:
        raise ErrorExportacionBC3('La relectura actual de BC3 exige importes a dos decimales')
    items,totales=db.calcular_totales(pid,conn)
    cs={}
    ds={}
    ms=[]
    pendientes=[]
    titulos={}
    recursos={}
    pila=set()
    # sub-partidas: incluidas; el exportador necesita sus códigos originales
    # para resolver los auxiliares enlazados, sin incorporarlos al PEM.
    origenes={p['id']:codigo_origen(p['especificaciones']) for p in
              conn.execute('SELECT id,especificaciones FROM partidas WHERE proyecto_id=?',(pid,))}
    codigos=CodigosBC3(origenes.values(),reservados=['OBRA'])
    aux_codigos={}
    sub_codigos={}
    # Los códigos generados son inequívocos incluso si los ítems se repiten
    # entre subpresupuestos o un recurso tiene varios precios de uso.
    def agregar(c):
        k=c.codigo.rstrip('#')
        if k in cs and cs[k]!=c:
            raise ErrorExportacionBC3('Código repetido con distinto contenido: '+k)
        cs[k]=c
        return k
    def enlace(p,h,cantidad=Decimal(1)):
        ds.setdefault(p,[]).append(Componente(h,cantidad=cantidad))

    def acu(p,k,tipo=0):
        if p['id'] in pila:
            raise ErrorExportacionBC3('Ciclo de auxiliares')
        if k in cs:
            return
        pila.add(p['id'])
        agregar(Concepto(k,p['unidad'] or '',p['descripcion'],
            _decimal(p['precio_unitario']),tipo=tipo,texto=(p['especificaciones'] or '').strip()))
        filas,_=db.get_acu_items(conn,p['id'])
        def resolver_normal(it):
            if it.get('sub_partida_id') is not None:
                auxiliar=conn.execute('SELECT * FROM partidas WHERE id=? AND proyecto_id=?',
                    (it['sub_partida_id'],pid)).fetchone()
                if auxiliar is None:
                    raise ErrorExportacionBC3('Auxiliar ajeno o inexistente')
                tipo=_TIPOS.get(it['tipo'])
                if tipo is None:
                    raise ErrorExportacionBC3('Naturaleza desconocida de auxiliar: '+str(it['tipo']))
                clave_aux=(auxiliar['id'],tipo)
                if clave_aux not in aux_codigos:
                    aux_codigos[clave_aux]=codigos.asignar(origenes[auxiliar['id']], 'A'+str(tipo)+'_'+str(auxiliar['id']))
                h=aux_codigos[clave_aux]
                acu(auxiliar,h,tipo)
                if cs[h].precio!=_decimal(it['precio']):
                    raise ErrorExportacionBC3('Precio de uso del auxiliar discordante')
            else:
                tipo=_TIPOS.get(it['tipo'])
                if tipo is None:
                    raise ErrorExportacionBC3(f"{p['item']}: naturaleza de recurso no representada todavía")
                origen=it.get('codigo_bc3_origen')
                clave=(it['recurso_id'],it['descripcion'],it['unidad'],tipo,_decimal(it['precio']),origen)
                if clave not in recursos:
                    h=codigos.asignar_recurso(origen,('SC_' if tipo==0 else 'R')+str(len(recursos)+1),subcontrata=tipo==0)
                    recursos[clave]=h
                    agregar(Concepto(h,it['unidad'] or 'ud',it['descripcion'],
                        _decimal(it['precio']),tipo,texto=anotacion_recurso(origen,h)))
                h=recursos[clave]
            return h
        agregar_descomposicion(filas,k,ds,agregar,resolver_normal,p['item'])
        pila.remove(p['id'])

    # La planilla de acero conserva parciales con cuatro decimales.
    # DSP es común a todo el BC3; si otra línea no concilia a esa
    # precisión, el generador rechazará el archivo.
    try:
        from core.precision_proyecto import actual
    except ModuleNotFoundError as e:
        if e.name != 'core.precision_proyecto':
            raise
        perfil=None
    else:
        perfil=actual()
    dsp=max(dm,perfil.parciales_medicion) if perfil is not None else dm
    def detalle(p):
        nonlocal dsp
        acero=conn.execute('SELECT * FROM acero_detalle WHERE partida_id=? ORDER BY orden,id',
                           (p['id'],)).fetchall()
        filas=conn.execute('SELECT * FROM metrados_detalle WHERE partida_id=? ORDER BY orden,id',
                          (p['id'],)).fetchall()
        if p['id'] in nativas:
            if acero:
                raise ErrorExportacionBC3(f"{p['item']}: planilla nativa con acero")
            return lineas_equivalentes(nativas[p['id']])
        if acero and filas:
            raise ErrorExportacionBC3(f"{p['item']}: coexistencia de planillas de acero y ordinaria")
        if acero and not permitir_mediciones_equivalentes:
            raise ErrorExportacionBC3(f"{p['item']}: la planilla de acero requiere autorización de conversión equivalente")
        salida=[]
        def producto(vs):
            presentes=[_decimal(x) for x in vs if x is not None]
            if not presentes:
                return None
            resultado=Decimal(1)
            for x in presentes:
                resultado*=x
            return resultado
        def descripcion(f,claves):
            datos=', '.join(f"{nombre}={format(_decimal(f[k]),'f')}" for k,nombre in claves
                            if f[k] is not None)
            return (f['descripcion'] or '')+(' — ' if f['descripcion'] else '')+datos
        if acero:
            dsp=max(dsp,dm,4)
            for f in acero:
                claves=(('n_estructuras','N. estr.'),('n_elementos','N. elem.'),
                        ('n_veces','Veces'),('longitud','Longitud'),('kg_ml','kg/m'))
                texto=descripcion(f,claves)
                if f['diametro']:
                    texto+=(' — ' if texto else '')+'Diámetro '+f['diametro']
                texto='Acero: '+texto
                n=producto([f['n_estructuras'],f['n_elementos'],f['n_veces']])
                if f['longitud'] is None or f['kg_ml'] is None:
                    if f['parcial'] not in (None,0):
                        raise ErrorExportacionBC3(f"{p['item']}: acero sin longitud o peso lineal")
                    # Una anotación sin magnitudes conserva su comentario.
                    if any(f[k] is not None for k,_ in claves):
                        raise ErrorExportacionBC3(f"{p['item']}: fila de acero incompleta")
                    salida.append((texto,None,None,None,None,0))
                else:
                    salida.append((texto,n,f['longitud'],f['kg_ml'],None,f['parcial']))
            return tuple(salida)
        for f in filas:
            n=f['n_elementos']
            texto=f['descripcion'] or ''
            if f['n_estructuras'] not in (None,1) or f['area'] is not None:
                if not permitir_mediciones_equivalentes:
                    raise ErrorExportacionBC3(f"{p['item']}: factores adicionales requieren autorización de conversión equivalente")
                texto=descripcion(f,(('n_estructuras','N. estr.'),('n_elementos','N. elem.'),('area','Área')))
                n=producto([f['n_estructuras'],f['n_elementos'],f['area']])
            salida.append((texto,n,f['largo'],f['ancho'],f['alto'],f['parcial']))
        return tuple(salida)

    agregar(Concepto('OBRA##','',proyecto['nombre'],_decimal(db._rn(totales['cd'],dp))))
    subs={r['id']:r['nombre'] for r in conn.execute(
        'SELECT id,nombre FROM sub_presupuestos WHERE proyecto_id=?',(pid,))}
    grupos={}
    for x in items:
        p=x['partida']
        sid=p['sub_presupuesto_id']
        if sid is not None and sid not in subs:
            raise ErrorExportacionBC3('Subpresupuesto inexistente')
        if sid is not None:
            grupos[sid]=grupos.get(sid,Decimal(0))+(_decimal(db._rn(x['total'],dp)) if not p['es_titulo'] else 0)
    for x in items:
        p=x['partida']
        sid=p['sub_presupuesto_id']
        clave=(sid,p['item'])
        if clave in titulos:
            raise ErrorExportacionBC3('Ítem duplicado: '+str(clave))
        if p['es_titulo']:
            k=codigos.asignar(origenes[p['id']], 'C'+str(p['id']))
            agregar(Concepto(k+'#','',p['descripcion'],
                               _decimal(db._rn(x['total'],dp)),texto=(p['especificaciones'] or '').strip()))
            titulos[clave]=k
        else:
            k=codigos.asignar(origenes[p['id']], 'P'+str(p['id']))
            acu(p,k)
            titulos[clave]=None
        pendientes.append((p,k))
    sub_creados=set()
    for p,k in pendientes:
        sid=p['sub_presupuesto_id']
        padre='OBRA'
        if sid is not None:
            if sid not in sub_codigos:
                sub_codigos[sid]=codigos.asignar(None,'S'+str(sid))
            padre=sub_codigos[sid]
            if sid not in sub_creados:
                agregar(Concepto(padre+'#','',subs[sid],grupos[sid]))
                enlace('OBRA',padre)
                sub_creados.add(sid)
        pref=p['item'].rsplit('.',1)[0] if '.' in p['item'] else None
        while pref:
            if titulos.get((sid,pref)):
                padre=titulos[(sid,pref)]
                break
            pref=pref.rsplit('.',1)[0] if '.' in pref else None
        cantidad = (Decimal(1) if p['es_titulo'] else
                    Decimal(nativas[p['id']]['actual']['total']) if p['id'] in nativas
                    else _decimal(db._rn(p['metrado'],dm_base)))
        enlace(padre,k,cantidad)
    por_codigo={k:p for p,k in pendientes if not p['es_titulo']}
    def rutas(p,ruta):
        for i,it in enumerate(ds.get(p,()),1):
            h=it.codigo
            pos=ruta+(i,)
            if cs[h].codigo.endswith('#'):
                rutas(h,pos)
            else:
                partida=por_codigo[h]
                ms.append(Medicion(p,h,pos,it.cantidad,detalle(partida)))
    rutas('OBRA',())
    # El ~K conserva las tasas nominales, no un pie arbitrario ni su estado
    # de activación. No se aplica automáticamente al PEM reimportado.
    return (tuple(cs.values()),ds,ms),dict(divisa=divisa,dp=dp,dm=dm,dr=dr,
        gg=proyecto['gf_pct'],bi=proyecto['utilidad_pct'],iva=proyecto['igv_pct'],dsp=dsp,
        permitir_formulas_legacy=not bool(nativas))


def exportar_presupuesto_bc3(pid,destino,usuario=None,*,permitir_mediciones_equivalentes=False,
                            revision_mediciones_pzh=False,revision_mediciones_historicas=False,revision_acu_historicos=False):
    """Exporta el presupuesto, sin modificar la BD activa."""
    destino=Path(destino)
    activa=Path(db.DB_PATH)
    if (destino.resolve()==activa.resolve() or
            (destino.exists() and activa.exists() and os.path.samefile(destino,activa))):
        raise ErrorExportacionBC3('No se puede sobrescribir la base activa')
    conn=db.get_db()
    try:
        conn.execute('BEGIN')
        if usuario is not None:
            from core import comparar_presupuestos as C
            C._autorizar_proyectos_archivo(conn,usuario,(pid,))
        if sum(bool(x) for x in (revision_mediciones_pzh,revision_mediciones_historicas,revision_acu_historicos))>1:
            raise ErrorExportacionBC3('Seleccione una sola modalidad de revisión.')
        if revision_acu_historicos is True:
            from core.bc3_revision_acu_historica import exportar_revision_acu_bc3_historica
            exportar_revision_acu_bc3_historica(conn,pid,destino,confirmar=True)
            return destino
        if revision_mediciones_historicas is True:
            from core.bc3_revision_historica import exportar_revision_bc3_historica
            exportar_revision_bc3_historica(conn,pid,destino,confirmar=True)
            return destino
        if revision_mediciones_pzh is True:
            from core.bc3_revision_pzh import exportar_revision_pzh_bc3
            exportar_revision_pzh_bc3(conn,pid,destino,confirmar=True)
            return destino
        args,opciones=modelo_presupuesto(conn,pid,permitir_mediciones_equivalentes=permitir_mediciones_equivalentes)
        return guardar_bc3(destino,*args,**opciones)
    finally:
        conn.close()
