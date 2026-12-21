# SPDX-License-Identifier: GPL-3.0-or-later
"""Exportación conjunta de ACU y mediciones BC3 históricas contrastadas.

No se inventan conceptos ni se cambia la semántica de sus relaciones.
Los precios/tasas de un mismo código C deben ser unívocos y no afectar
a un ACU archivado o a otro concepto no editable. La huella original
verifica toda la estructura excluyendo únicamente valores contrastados.
"""
from decimal import Decimal as D, localcontext
import hashlib
import json
import os
from pathlib import Path
import tempfile

from core import database as db
from core.bc3_exporter import ErrorExportacionBC3
from core.bc3_importer import _parsear_bc3, Bc3Error
from core.bc3_precios_declarados import leer_fuente_declarada
from core.bc3_revision_historica import _transaccion,_leer_proyecto,_verificar_importes
from core.bc3_revision_pzh import _reescribir
from core.acu_historico_bc3 import preparar_acus_historicos, _red, _precision
from core.planilla_historica_bc3 import preparar_planillas_historicas
from core.contraste_precios_pzh import _conceptos_bc3
from core.contraste_factor_pzh import _descomposiciones
from core.contraste_detalle_medicion_pzh import _mediciones_bc3


def _error(msg):
    raise ErrorExportacionBC3(msg)


def _decimal(x,n):
    if x is None:
        _error('Valor de ACU ausente.')
    d=D(str(x))
    if not d.is_finite() or abs(d)>D('1e12') or d!=_red(d,n):
        _error(f'Valor no representable exactamente con {n} decimales en BC3 histórico.')
    return d


def _numero(d,n):
    return format(_decimal(d,n),f'.{n}f').encode('ascii')


def _unico(m,k,v,descripcion):
    if k in m and m[k]!=v:
        _error(f'{descripcion} distintos para el código {k!r}; el BC3 histórico solo admite un valor.')
    m[k]=v


def _leer_acus(conn,pid,raw,b,grupos):
    """Recupera identidades y compara el estado editable con la fuente."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bc3_acu_historicos'").fetchone():
        _error('El proyecto no dispone de ACU históricos contrastados.')
    orig=preparar_acus_historicos(raw,b,grupos)
    regs=conn.execute('''SELECT n.partida_id,n.detalle_json,p.precio_unitario,p.proyecto_id
        FROM bc3_acu_historicos n JOIN partidas p ON p.id=n.partida_id
        WHERE n.proyecto_id=? ORDER BY n.partida_id''',(pid,)).fetchall()
    if not regs:_error('El proyecto no dispone de ACU históricos contrastados.')
    normalizar={'precios_partida':{},'filas':{}}
    precios={};pu={};rend={};ocurrencias={};activos=set()
    for r in regs:
        i=r['partida_id'];o=json.loads(r['detalle_json']);cod=o['codigo'];k=cod.encode('cp1252')
        if r['proyecto_id']!=pid or o['estado']!='editable' or orig[cod]['estado']!='editable':
            _error('Procedencia del ACU histórico incoherente.')
        tr=o['filas'];base=orig[cod]['items']
        filas=conn.execute('''SELECT ai.id,ai.recurso_id,ai.cantidad,ai.precio,r.codigo,r.unidad
           FROM acu_items ai JOIN recursos r ON r.id=ai.recurso_id WHERE ai.partida_id=? ORDER BY ai.id''',(i,)).fetchall()
        if len(filas)!=len(tr) or len(tr)!=len(base):
            _error('Altas, bajas o cambios de orden de ACU no admitidos.')
        activo=[]
        for a,t,esperado in zip(filas,tr,base):
            # La traza original debe corresponder al cálculo desde los
            # bytes archivados, antes de permitir ninguna normalización.
            if (any(t.get(x)!=v for x,v in esperado.items())
                or a['id']!=t['id'] or a['recurso_id']!=t['recurso_id']
                or a['codigo']!=t['codigo_destino'] or a['unidad']!=t['unidad']):
                _error('Identidad, naturaleza o procedencia de línea de ACU modificada.')
            h=t['codigo_bc3'].encode('cp1252')
            pct=t['unidad'].startswith('%')
            q=_decimal(a['cantidad'],2 if pct else 3)
            p=_decimal(a['precio'],2)
            if pct:
                # El precio almacenado en el motor porcentual es nominal;
                # el cálculo usa la tasa (cantidad). No permitir ediciones
                # ambiguas del precio nominal de esa fila.
                if p!=D(str(t['precio'])):
                    _error('Edite la tasa porcentual, no el precio nominal de la línea.')
                p=q;cantidad=_decimal(q/100,3)
            else:
                cantidad=q
            normalizar['filas'][a['id']]={'cantidad':t['cantidad'],'precio':t['precio']}
            _unico(precios,h,p,'Precios o tasas')
            _unico(rend,(k,h),cantidad,'Rendimientos')
            activo.append((a['id'],h,q,p,pct))
        precio=_decimal(r['precio_unitario'],2)
        _unico(pu,k,precio,'Precios unitarios de partida')
        normalizar['precios_partida'][i]=float(D(orig[cod]['precio_declarado']))
        ocurrencias[i]=(cod,activo)
        activos.add(k)
    # No aceptar que se haya perdido una ocurrencia de un ACU editable.
    esperados={k.encode('cp1252') for k,a in orig.items() if a['estado']=='editable'}
    if activos!=esperados:
        _error('El conjunto de ACU editables difiere de la fuente.')
    return normalizar,precios,pu,rend,ocurrencias,orig


def _verificar_dependencias(raw,b,precios,pu):
    cs=_conceptos_bc3(raw);d=_descomposiciones(raw)
    caps={x.encode('cp1252') for x in b['capitulos']}
    hojas={h for _,h in _mediciones_bc3(raw)}
    nuevos_rec={k:p for k,p in precios.items() if cs[k][2]!=p}
    nuevos_pu={k:p for k,p in pu.items() if _red(cs[k][2])!=p}
    if set(nuevos_rec)&(caps|hojas):
        _error('Un recurso con precio cambiado es también un concepto presupuestario.')
    for padre,ls in d.items():
        for h,_,_ in ls:
            if h in nuevos_rec and padre not in pu:
                _error(f'El recurso {h!r} también interviene en un análisis archivado o ajeno.')
            if h in nuevos_pu and padre not in caps:
                _error(f'El precio de {h!r} se utiliza como auxiliar en otro análisis.')
    return {**nuevos_rec,**nuevos_pu}


def _reescribir_economia(raw,precios,rend):
    """Modifica únicamente C y rendimientos D autorizados, preserva los bytes restantes."""
    cs=_conceptos_bc3(raw);descomp=_descomposiciones(raw)
    cambios_d={k:q for k,q in rend.items()
               if next((v for h,f,v in descomp.get(k[0],()) if h==k[1]),None)!=q}
    vistos_c=set();vistos_d=set();lineas=[]
    for l in raw.split(b'\r\n'):
        p=l.split(b'|')
        if p[0]==b'~C':
            if len(p)!=8:_error('Registro C fuera de la variante histórica.')
            k=p[1].rstrip(b'#')
            if k in precios:
                if k in vistos_c:_error('Concepto C duplicado.')
                p[4]=_numero(precios[k],2);vistos_c.add(k);l=b'|'.join(p)
        elif p[0]==b'~D':
            if len(p)!=4:_error('Registro D fuera de la variante histórica.')
            k=p[1].rstrip(b'#')
            campos=p[2].removesuffix(b'\\').split(b'\\');cambio=False
            for i in range(0,len(campos),3):
                par=(k,campos[i].rstrip(b'#'))
                if par in cambios_d:
                    if par in vistos_d or D(campos[i+1].decode('ascii'))!=1:
                        _error('Relación D ambigua o ponderada.')
                    campos[i+2]=_numero(cambios_d[par],3);vistos_d.add(par);cambio=True
            if cambio:p[2]=b'\\'.join(campos)+b'\\';l=b'|'.join(p)
        lineas.append(l)
    if vistos_c!=set(precios) or vistos_d!=set(cambios_d):
        _error('Registros económicos originales incompletos.')
    nuevo=b'\r\n'.join(lineas)
    if _conceptos_bc3(nuevo)!={k:(x[0],x[1],precios.get(k,x[2])) for k,x in cs.items()}:
        _error('La relectura de precios de ACU difiere.')
    d_esp={k:tuple((h,f,cambios_d.get((k,h),q)) for h,f,q in ls) for k,ls in descomp.items()}
    if _descomposiciones(nuevo)!=d_esp or _mediciones_bc3(nuevo)!=_mediciones_bc3(raw):
        _error('La relectura de las relaciones de ACU difiere.')
    return nuevo


def _verificar_proyeccion(conn,datos,ocurrencias,orig):
    """Relectura con el importador autónomo y contraste por parcial/ID."""
    b=_parsear_bc3(datos,'revision.bc3')
    g=preparar_planillas_historicas(datos,b)
    actual=preparar_acus_historicos(datos,b,g)
    if set(actual)!=set(orig) or any(x['estado']!=actual[k]['estado'] for k,x in orig.items()):
        _error('La revisión cambia el alcance de los ACU conciliados o archivados.')
    for i,(cod,ls) in ocurrencias.items():
        a=actual[cod];items=a['items']
        if len(ls)!=len(items):_error('Número de líneas distinto tras la relectura.')
        esperados={}
        for (aid,h,q,p,pct),it in zip(ls,items):
            if (h.decode('cp1252')!=it['codigo_bc3'] or q!=D(str(it['cantidad']))
                or p!=D(str(it['precio'])) or pct!=it['unidad'].startswith('%')):
                _error(f'{cod}: la exportación no reproduce los datos de ACU.')
            esperados[aid]=D(it['parcial_esperado'])
        reales,_=db.get_acu_items(conn,i)
        if ({r['id']:D(str(r['parcial'])) for r in reales}!=esperados
            or sum(esperados.values(),D(0))!=D(a['precio_declarado'])):
            _error(f'{cod}: parciales o precio unitario no reproducidos.')


def generar_revision_acu_bc3_historica(conn,pid):
    """Exporta solo cantidades/tasas, precios de uso común y mediciones contrastadas."""
    with _transaccion(conn),localcontext() as ctx:
        ctx.prec=100
        try:
            _precision()
            raw=leer_fuente_declarada(conn,pid);b=_parsear_bc3(raw,'fuente.bc3')
            grupos=preparar_planillas_historicas(raw,b)
            normalizar,precios,pu,rend,ocurrencias,orig=_leer_acus(conn,pid,raw,b,grupos)
            v,base,mediciones,_,por_id=_leer_proyecto(conn,pid,normalizar_acu=normalizar,precios_actuales=pu)
            if base!=raw:_error('Fuente de revisión diferente.')
            # Cada ocurrencia editable de presupuesto se debe corresponder
            # con una traza y su código, no solo con un grupo único.
            if {i for i,f in por_id.items() if not f.titulo and orig[f.codigo.decode('cp1252')]['estado']=='editable'}!=set(ocurrencias):
                _error('Identidades de partidas con ACU distintas.')
            for i,(cod,_) in ocurrencias.items():
                if por_id[i].codigo.decode('cp1252')!=cod:_error('Vínculo de ACU distinto.')
            cambios=_verificar_dependencias(raw,b,precios,pu)
            economia=_reescribir_economia(raw,cambios,rend)
            datos,tot=_reescribir(v,economia,mediciones)
            _verificar_importes(conn,pid,v,mediciones,por_id,tot)
            _verificar_proyeccion(conn,datos,ocurrencias,orig)
            return datos
        except (Bc3Error, ValueError, ArithmeticError, KeyError) as e:
            if isinstance(e,ErrorExportacionBC3):raise
            raise ErrorExportacionBC3(f'Revisión de ACU histórica no conciliada: {e}') from e


def exportar_revision_acu_bc3_historica(conn,pid,destino,*,confirmar=False):
    if confirmar is not True:_error('Confirme la exportación de ACU históricos.')
    destino=Path(destino)
    if os.path.lexists(destino):_error('La salida ya existe; no se sobrescribirá.')
    datos=generar_revision_acu_bc3_historica(conn,pid)
    fd,tmp=tempfile.mkstemp(prefix='.revision-acu-bc3-',dir=destino.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(datos);f.flush();os.fsync(f.fileno())
        os.link(tmp,destino)
    finally:
        os.unlink(tmp)
    return {'sha256':hashlib.sha256(datos).hexdigest(),'bytes':len(datos)}


def aplicar_revision_acu_bc3_historica(conn,pid,datos,*,sha256_actual,confirmar=False):
    """Aplica una revisión de la misma plantilla conservando los IDs.

    Los valores editables se aplican en una única transacción. La nueva
    exportación debe coincidir exactamente con el archivo solicitado;
    cualquier cambio ajeno al alcance revierte todo, incluidas mediciones.
    """
    if confirmar is not True:_error('Confirme la aplicación de la revisión de ACU.')
    if not isinstance(datos,bytes) or not datos or len(datos)>256*1024*1024:
        _error('Revisión de ACU BC3 fuera de alcance.')
    with _transaccion(conn),localcontext() as ctx:
        ctx.prec=100
        try:
            previa=generar_revision_acu_bc3_historica(conn,pid)
            if hashlib.sha256(previa).hexdigest()!=sha256_actual:
                _error('La revisión actual ha cambiado; vuelva a leer su huella.')
            raw=leer_fuente_declarada(conn,pid);b=_parsear_bc3(raw,'fuente.bc3')
            grupos=preparar_planillas_historicas(raw,b)
            normalizar,_,pu,_,ocurrencias,orig=_leer_acus(conn,pid,raw,b,grupos)
            _,_,mediciones,ids,_=_leer_proyecto(conn,pid,normalizar_acu=normalizar,precios_actuales=pu)
            candidato=_parsear_bc3(datos,'revision.bc3')
            g=preparar_planillas_historicas(datos,candidato)
            proy=preparar_acus_historicos(datos,candidato,g)
            if set(proy)!=set(orig) or any(x['estado']!=proy[k]['estado'] for k,x in orig.items()):
                _error('La revisión cambia el alcance de los ACU conciliados o archivados.')
            nueva=_mediciones_bc3(datos)
            if set(nueva)!=set(mediciones):
                _error('Revisión ajena a la jerarquía original.')
            # Validar primero identidades y estructura; la relectura final
            # cubrirá también precios compartidos y dependencias externas.
            cambios=[]
            for i,(cod,ls) in ocurrencias.items():
                items=proy[cod]['items']
                if len(ls)!=len(items):_error('Altas o bajas de ACU no admitidas.')
                edits=[]
                for (aid,h,q,p,pct),it,antes in zip(ls,items,orig[cod]['items']):
                    if (h.decode('cp1252')!=it['codigo_bc3'] or pct!=it['unidad'].startswith('%')
                        or any(it[k]!=antes[k] for k in ('tipo','unidad','descripcion','unidad_origen','tipo_origen','factor_origen'))):
                        _error('La revisión cambia la identidad de un recurso.')
                    nq=D(str(it['cantidad']));np=D(str(it['precio']))
                    if nq!=q or np!=p:
                        edits.append((aid,nq,None if pct else np))
                if edits:cambios.append((i,edits,D(proy[cod]['precio_declarado'])))
            from core.planilla_historica_bc3 import _leer_planilla_historica,guardar_ediciones_planilla_historica
            cambios_m=[]
            for clave,(q,ls) in nueva.items():
                if (q,ls)==mediciones[clave]:continue
                i=ids[clave];plan=_leer_planilla_historica(conn,i,pid,grupos)
                viejas=mediciones[clave][1]
                if len(ls)!=len(viejas) or [a[0] for a in ls]!=[a[0] for a in viejas]:
                    _error('Altas, bajas o marcas de mediciones distintas.')
                edits=[]
                for f,a,z in zip(plan['actual']['filas'],viejas,ls):
                    if a!=z:
                        edits.append({'identificador':f['identificador'],'comentario':z[1].decode('cp1252'),
                                      'dimensiones':[None if v is None else str(v) for v in z[2]]})
                if not edits:_error('Cantidad nueva sin líneas de medición modificadas.')
                cambios_m.append((i,plan,edits,q))
            for i,edits,precio in cambios:
                for aid,nq,np in edits:
                    if np is None:
                        # Preservar el precio nominal de origen de las filas
                        # porcentuales; el motor usa la tasa en cantidad.
                        conn.execute('UPDATE acu_items SET cantidad=? WHERE id=? AND partida_id=?',(float(nq),aid,i))
                    else:
                        conn.execute('UPDATE acu_items SET cantidad=?,precio=? WHERE id=? AND partida_id=?',
                                     (float(nq),float(np),aid,i))
                if D(str(db._recalcular_pu(conn,i)))!=precio:
                    _error('El análisis aplicado no reproduce su PU.')
            for i,plan,edits,q in cambios_m:
                actualizado=guardar_ediciones_planilla_historica(conn,i,edits,version=plan['version'])
                if D(actualizado['actual']['total'])!=q or actualizado['ids']!=plan['ids']:
                    _error('La medición aplicada no reproduce su cantidad o identidad.')
            if generar_revision_acu_bc3_historica(conn,pid)!=datos:
                _error('La reexportación difiere de la revisión; cambios revertidos.')
            return {'acus_modificados':len(cambios),'lineas_acu_modificadas':sum(len(x[1]) for x in cambios),
                    'planillas_modificadas':len(cambios_m),'filas_medicion_modificadas':sum(len(x[2]) for x in cambios_m),
                    'sha256':hashlib.sha256(datos).hexdigest()}
        except (Bc3Error, ValueError, ArithmeticError, KeyError) as e:
            if isinstance(e,ErrorExportacionBC3):raise
            raise ErrorExportacionBC3(f'Aplicación de revisión de ACU no conciliada: {e}') from e
