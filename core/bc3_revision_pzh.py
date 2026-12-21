# SPDX-License-Identifier: GPL-3.0-or-later
"""Revisión de mediciones del BC3 histórico contrastado de un proyecto PZH.

Mantiene el dialecto, la cabecera y los registros originales. Solo cambia M,
los rendimientos de partida de D jerárquicos y los precios de capítulos/raíz.
No inventa correspondencias para precios o ACU editados. Relectura exacta.
"""
from collections import defaultdict
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import hashlib
from pathlib import Path
import os
import tempfile

from core import database as db
from core.bc3_exporter import ErrorExportacionBC3
from core.contraste_precios_pzh import _conceptos_bc3
from core.contraste_factor_pzh import _descomposiciones
from core.contraste_detalle_medicion_pzh import _mediciones_bc3
from core.proyecto_pzh_ampliado import _modelo, _texto
from core.proyecto_pzh_declarado import recuperar_fuentes_pzh_declarado
from core.planilla_nativa_pzh import leer_planilla_pzh, guardar_ediciones_planilla_pzh


def _error(mensaje):
    raise ErrorExportacionBC3(mensaje)


def _red(d):
    return d.quantize(D('.01'),rounding=ROUND_HALF_UP)


def _numero(v):
    if v is None:return b''
    d=D(str(v))
    if not d.is_finite() or abs(d)>D('1e15') or d!=_red(d):
        _error('El BC3 histórico contrastado exige valores a dos decimales; no se redondean dimensiones.')
    return format(_red(d),'f').encode('ascii')


def _comentario(v):
    if not isinstance(v,bytes) or len(v)>64 or any(x<32 or x==127 for x in v) or any(x in v for x in (b'|',b'~',b'\\')):
        _error('Comentario no representable en el BC3 histórico contrastado.')
    return v


def _parcial(dims):
    if len(dims)!=4:_error('Número de dimensiones no válido.')
    for d in dims:_numero(d)
    if dims[0] is None:return D('0.00')
    p=D(1)
    for d in dims:
        if d is not None:p*=d
    return _red(p)


def _validar_medicion(total,filas):
    with localcontext() as ctx:
        ctx.prec=100
        suma=D('0.00')
        for marca,com,dims in filas:
            if marca not in (b'',b'1'):_error('Marca de medición no contrastada.')
            _comentario(com)
            suma+=_parcial(dims)
        if suma!=total:_error('La suma de la medición no concilia con su cantidad.')
        _numero(total)
    return total,tuple(filas)


def _leer_proyecto(conn,pid):
    original,bc3,m=recuperar_fuentes_pzh_declarado(conn,pid)
    if not m.get('habilitar_planillas_pzh') or m.get('pie_nativo_importado'):
        _error('La revisión requiere PZH declarado con planillas protegidas y pie sin aplicar.')
    v,cs,_=_modelo(original,bc3,politica_precios='declarados',
                   habilitar_acu_documentados=m.get('habilitar_acu_documentados',False),
                   habilitar_planillas_pzh=True)
    if v.mediciones_archivadas:
        _error('Hay mediciones no representadas en el proyecto.')
    proy=conn.execute('SELECT * FROM proyectos WHERE id=?',(pid,)).fetchone()
    if (proy is None or proy['nombre']!=(_texto(cs[v.raiz].resumen) or _texto(v.raiz))
        or proy['moneda']!='Euros' or any(D(str(proy[x] or 0))!=0 for x in ('gf_pct','utilidad_pct','igv_pct'))):
        _error('Proyecto o pie modificado fuera del alcance de la revisión de mediciones.')
    for tabla in ('pie_presupuesto','pie_rubros','gastos_generales','sub_presupuestos'):
        if conn.execute(f'SELECT 1 FROM {tabla} WHERE proyecto_id=?',(pid,)).fetchone():
            _error('Pie, gastos o subpresupuestos añadidos fuera del alcance de la revisión.')
    partidas={p['id']:p for p in conn.execute('SELECT * FROM partidas WHERE proyecto_id=?',(pid,))}
    if set(partidas)!={x['id'] for x in m['partidas']} or len(partidas)!=len(v.filas):
        _error('Jerarquía modificada; no se puede revisar solo mediciones.')
    por_ruta={f.ruta:f for f in v.filas}
    acus=dict(v.acus);mediciones={};ids={}
    for o in m['partidas']:
        i=o['id'];p=partidas[i];f=por_ruta.get(tuple(o['ruta']))
        if (f is None or o['codigo']!=f.codigo.hex() or o['padre']!=f.padre.hex()
                or o['relacion']!=f.relacion or p['item']!='.'.join(str(n).zfill(3) for n in f.ruta)
                or bool(p['es_titulo'])!=f.titulo or p['es_subanalisis'] or p['sub_presupuesto_id'] is not None
                or p['descripcion']!=(_texto(cs[f.codigo].resumen) or _texto(f.codigo))
                or p['unidad']!=('' if f.titulo else _texto(cs[f.codigo].unidad))
                or p['especificaciones'] or p['metrado_redondeo']!='fila'):
            _error('Identidad, texto o estructura de partida modificada.')
        # Los capítulos no tienen precio unitario ni medición propios.
        if D(str(p['precio_unitario']))!=(0 if f.titulo else f.precio):
            _error('Precio declarado modificado; revisión de mediciones no aplicable.')
        if f.titulo:
            if p['metrado'] or conn.execute('SELECT 1 FROM acu_items WHERE partida_id=?',(i,)).fetchone():
                _error('Capítulo con medición o ACU propio.')
            continue
        clave=(f.padre,f.codigo);ids[clave]=i
        # Verificar cada recurso y cada parcial activo contra el original.
        ls=acus.get(f.codigo,())
        mapa=m['acus_editables'].get(str(i),[])
        reales=conn.execute('''SELECT ai.id,ai.cantidad,ai.precio,ai.cuadrilla,ai.desperdicio,ai.sub_partida_id,
              r.codigo,r.descripcion,r.tipo,r.unidad FROM acu_items ai JOIN recursos r ON r.id=ai.recurso_id
              WHERE ai.partida_id=? ORDER BY ai.id''',(i,)).fetchall()
        parciales={r['id']:D(str(r['parcial'])) for r in db.get_acu_items(conn,i)[0]}
        if len(reales)!=len(ls) or len(mapa)!=len(ls):
            _error('Descomposición modificada; no se perderá la edición.')
        for r,x,a in zip(reales,ls,mapa):
            cod=_texto(x.codigo);desc=_texto(cs[x.codigo].resumen) or cod
            if 'tipo0_hoja_material_convencion_bc3' in x.proyeccion:desc+=' [BC3 tipo 0 sin clasificar]'
            sufijo=r['codigo'][len(cod):] if r['codigo'].startswith(cod) else ''
            if (r['id']!=a['id'] or a['relacion']!=x.relacion
                or D(str(r['cantidad']))!=x.cantidad or r['precio'] is None or D(str(r['precio']))!=x.precio
                or (r['cuadrilla'] or 0)!=0 or (r['desperdicio'] or 0)!=0 or r['sub_partida_id'] is not None
                or r['tipo']!=x.tipo or r['unidad']!=x.unidad or r['descripcion']!=desc
                or not (r['codigo']==cod or sufijo.startswith('-N') and sufijo[2:].isdigit())
                or parciales.get(r['id'])!=x.parcial):
                _error('Recurso o rendimiento de ACU modificado; revisión no aplicable.')
        if conn.execute('SELECT 1 FROM acero_detalle WHERE partida_id=?',(i,)).fetchone():
            _error('Planilla de acero no representable en la revisión.')
        if str(i) in m['planillas_pzh_nativas']:
            g=leer_planilla_pzh(conn,i)
            filas=tuple((b'1' if x['indicador']==2 else b'',bytes.fromhex(x['comentario_hex']),
                         tuple(None if n is None else D(n) for n in x['dimensiones']))
                        for x in g['actual']['filas'])
        else:
            filas=[]
            for x in conn.execute('SELECT * FROM metrados_detalle WHERE partida_id=? ORDER BY orden,id',(i,)):
                if x['n_estructuras'] is not None or x['area'] is not None:
                    _error('Factor adicional no representable en esta revisión.')
                dims=tuple(None if x[k] is None else D(str(x[k])) for k in ('n_elementos','largo','ancho','alto'))
                try:com=(x['descripcion'] or '').encode('cp1252')
                except UnicodeEncodeError as e:raise ErrorExportacionBC3('Comentario fuera de CP1252.') from e
                if com.strip()!=com or (not com and all(n is None for n in dims)):
                    _error('Comentario o fila vacía no representable en planilla ordinaria.')
                if _parcial(dims)!=D(str(x['parcial'] or 0)):
                    _error('Parcial materializado de medición diferente.')
                if dims[0] is None and any(x is not None for x in dims[1:]):
                    _error('Una planilla ordinaria no conserva semántica de unidades ausentes.')
                filas.append((b'',com,dims))
            if not filas:_error('Planilla ordinaria eliminada; no se exporta sin detalle.')
        mediciones[clave]=_validar_medicion(D(str(p['metrado'])),filas)
    if set(mediciones)!=set(_mediciones_bc3(bc3)):
        _error('Alcance de mediciones diferente del BC3 de origen.')
    return v,bc3,m,mediciones,ids


def _totales(v,mediciones):
    with localcontext() as ctx:
        ctx.prec=100
        return _totales_preciso(v,mediciones)

def _totales_preciso(v,mediciones):
    tot=defaultdict(lambda:D('0.00'))
    por_ruta={f.ruta:f for f in v.filas}
    for f in v.filas:
        if f.titulo:continue
        q,_=mediciones[f.padre,f.codigo]
        importe=_red(q*f.precio)
        tot[()]+=importe
        for n in range(1,len(f.ruta)):
            pref=f.ruta[:n]
            if not por_ruta[pref].titulo:_error('Ruta jerárquica inválida.')
            tot[pref]+=importe
    return {v.raiz:tot[()],**{f.codigo:tot[f.ruta] for f in v.filas if f.titulo}}


def _reescribir(v,base,mediciones):
    """Solo acepta las formas C/D/M observadas y preserva los otros bytes."""
    if not base.endswith(b'\r\n') or base.count(b'\n')!=base.count(b'\r\n'):
        _error('Separadores del BC3 de origen no contrastados.')
    antiguas=_mediciones_bc3(base)
    if set(mediciones)!=set(antiguas):_error('Parejas de medición distintas.')
    for clave,(q,ls) in mediciones.items():
        _validar_medicion(q,ls)
        # Revisión de contenido con IDs implícitos en el orden de las filas.
        # No se inventan altas, bajas ni reordenamientos de marcas.
        origen=antiguas[clave][1]
        if len(ls)!=len(origen) or [a[0] for a in ls]!=[a[0] for a in origen]:
            _error('Altas, bajas o cambios de marca de medición no admitidos en esta revisión.')
    tot=_totales(v,mediciones);conceptos=_conceptos_bc3(base)
    d_orig=_descomposiciones(base)
    lineas=[];vistas=set();vistas_c=set();vistas_d=set()
    for l in base.split(b'\r\n'):
        p=l.split(b'|')
        if p[0]==b'~C':
            if len(p)!=8:_error('Registro C fuera de la variante histórica.')
            k=p[1].rstrip(b'#')
            if k in tot:
                vistas_c.add(k)
                if conceptos[k][2]!=tot[k]:p[4]=_numero(tot[k]);l=b'|'.join(p)
        elif p[0]==b'~D':
            if len(p)!=4:_error('Registro D fuera de la variante histórica.')
            k=p[1].rstrip(b'#')
            if k in tot:
                vistas_d.add(k)
                campos=p[2].removesuffix(b'\\').split(b'\\')
                cambio=False
                for pos in range(0,len(campos),3):
                    h=campos[pos].rstrip(b'#');clave=(k,h)
                    if clave not in mediciones:continue
                    q=mediciones[clave][0]
                    if D(campos[pos+2].decode('ascii'))!=q:
                        campos[pos+2]=_numero(q);cambio=True
                if cambio:p[2]=b'\\'.join(campos)+b'\\';l=b'|'.join(p)
        elif p[0]==b'~M':
            if len(p)!=6:_error('Registro M fuera de la variante histórica.')
            k=tuple(x.rstrip(b'#') for x in p[1].split(b'\\'))
            if k in vistas or k not in mediciones:_error('Registro M no unívoco.')
            vistas.add(k)
            q,ls=mediciones[k]
            if (q,ls)!=antiguas[k]:
                p[3]=_numero(q)
                campos=[]
                for marca,com,dims in ls:campos.extend((marca,_comentario(com),*map(_numero,dims)))
                p[4]=b'\\'.join(campos)+b'\\'
                l=b'|'.join(p)
        lineas.append(l)
    if vistas!=set(mediciones) or vistas_c!=set(tot) or vistas_d!=set(tot):
        _error('Registros de jerarquía o medición omitidos.')
    nuevo=b'\r\n'.join(lineas)
    # Relectura independiente de las tres tablas económicas.
    if _mediciones_bc3(nuevo)!=mediciones:
        _error('La relectura de mediciones difiere de lo exportado.')
    c_esperado={k:(x[0],x[1],tot.get(k,x[2])) for k,x in conceptos.items()}
    if _conceptos_bc3(nuevo)!=c_esperado:
        _error('La relectura de precios declarados difiere.')
    d_esperado={k:tuple((h,fa,mediciones[k,h][0] if (k,h) in mediciones else q)
                        for h,fa,q in ls) for k,ls in d_orig.items()}
    if _descomposiciones(nuevo)!=d_esperado:
        _error('La relectura de rendimientos difiere.')
    return nuevo,tot


def generar_revision_pzh_bc3(conn,pid):
    v,base,m,mediciones,_=_leer_proyecto(conn,pid)
    datos,tot=_reescribir(v,base,mediciones)
    filas,real=db.calcular_totales(pid,conn=conn)
    if (_red(D(str(real['cd'])))!=tot[v.raiz] or _red(D(str(real['total'])))!=tot[v.raiz]):
        _error('El PEM calculado por la BD no coincide con la revisión.')
    por_id={f['id']:(bytes.fromhex(f['padre']),bytes.fromhex(f['codigo'])) for f in m['partidas']}
    precios={f.codigo:f.precio for f in v.filas if not f.titulo}
    for f in filas:
        clave=por_id[f['partida']['id']]
        esperado=tot[clave[1]] if f['partida']['es_titulo'] else _red(mediciones[clave][0]*precios[clave[1]])
        if _red(D(str(f['total'])))!=esperado:
            _error('Importe de partida o capítulo diferente de la revisión.')
    return datos


def exportar_revision_pzh_bc3(conn,pid,destino,*,confirmar=False):
    """Publica solo una revisión validada, sin tocar la fuente ni la BD."""
    if confirmar is not True:_error('Confirme la revisión de mediciones del BC3 histórico.')
    destino=Path(destino)
    if os.path.lexists(destino):_error('La salida ya existe; no se sobrescribirá.')
    conn.execute('SAVEPOINT exportar_revision_pzh')
    try:
        datos=generar_revision_pzh_bc3(conn,pid)
        conn.execute('RELEASE exportar_revision_pzh')
    except BaseException:
        conn.execute('ROLLBACK TO exportar_revision_pzh');conn.execute('RELEASE exportar_revision_pzh')
        raise
    fd,tmp=tempfile.mkstemp(prefix='.revision-pzh-',dir=destino.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(datos);f.flush();os.fsync(f.fileno())
        os.link(tmp,destino)
    finally:
        os.unlink(tmp)
    return {'sha256':hashlib.sha256(datos).hexdigest(),'bytes':len(datos)}

def aplicar_revision_pzh_bc3(conn,pid,datos,*,sha256_actual,confirmar=False):
    """Reimporta una revisión propia en el PZH de origen con sus marcas e IDs.

    Exige la huella de la revisión actual para no pisar cambios posteriores.
    No es un importador autónomo de cualquier BC3 ni convierte su ACU.
    """
    if confirmar is not True:
        _error('Confirme la reimportación de la revisión de mediciones.')
    if not isinstance(datos,bytes) or not datos or len(datos)>256*1024*1024:
        _error('Revisión BC3 fuera de alcance.')
    conn.execute('SAVEPOINT aplicar_revision_pzh')
    try:
        v,base,m,actual,ids=_leer_proyecto(conn,pid)
        previa,_=_reescribir(v,base,actual)
        if hashlib.sha256(previa).hexdigest()!=sha256_actual:
            _error('La revisión actual ha cambiado; vuelva a leer su huella.')
        nueva=_mediciones_bc3(datos)
        reconstruida,_=_reescribir(v,base,nueva)
        if reconstruida!=datos:
            _error('Revisión ajena o cambios fuera de las mediciones autorizadas.')
        modificadas=0;filas_modificadas=0
        for clave,(q,ls) in nueva.items():
            if (q,ls)==actual[clave]:continue
            i=ids[clave]
            viejas=actual[clave][1]
            if str(i) in m['planillas_pzh_nativas']:
                g=leer_planilla_pzh(conn,i)
                edits=[]
                for f,antes,despues in zip(g['actual']['filas'],viejas,ls):
                    if antes!=despues:
                        edits.append({'identificador':f['identificador'],
                            'comentario':despues[1].decode('cp1252'),
                            'dimensiones':[str(x) if x is not None else None for x in despues[2]]})
                if not edits:
                    _error('Cantidad nativa modificada sin líneas correspondientes.')
                h=guardar_ediciones_planilla_pzh(conn,i,edits,version=g['version'])
                if D(h['actual']['total'])!=q:
                    _error('Reimportación nativa diferente.')
                filas_modificadas+=len(edits)
            else:
                filas=conn.execute('SELECT id FROM metrados_detalle WHERE partida_id=? ORDER BY orden,id',(i,)).fetchall()
                if len(filas)!=len(ls):
                    _error('Número de filas ordinarias diferente.')
                vals=[]
                for orden,(r,(marca,com,dims)) in enumerate(zip(filas,ls)):
                    if marca or com.strip()!=com or (not com and all(x is None for x in dims)):
                        _error('Comentario, vacío o marca no representable en el editor ordinario.')
                    if dims[0] is None and any(x is not None for x in dims[1:]):
                        _error('Unidades ausentes no representables en el editor ordinario.')
                    a,b,c,d=(None if x is None else float(x) for x in dims)
                    vals.append((r[0],orden,com.decode('cp1252'),None,a,None,b,c,d,float(_parcial(dims))))
                if db.guardar_filas_metrado(conn,i,vals)!=[r[0] for r in filas]:
                    _error('Identidad de filas ordinarias modificada.')
                conn.execute('UPDATE partidas SET metrado=? WHERE id=?',(float(q),i))
                filas_modificadas+=sum(x!=y for x,y in zip(viejas,ls))
            modificadas+=1
        if generar_revision_pzh_bc3(conn,pid)!=datos:
            _error('La reexportación no coincide byte a byte con la revisión.')
        conn.execute('RELEASE aplicar_revision_pzh')
        return {'planillas_modificadas':modificadas,'filas_modificadas':filas_modificadas,
                'sha256':hashlib.sha256(datos).hexdigest()}
    except BaseException:
        conn.execute('ROLLBACK TO aplicar_revision_pzh')
        conn.execute('RELEASE aplicar_revision_pzh')
        raise
