# SPDX-License-Identifier: GPL-3.0-or-later
"""Planilla PZH contrastada: subtotal de bloque informativo y cantidad por fila.

El subtotal cierra el bloque DESPUÉS de incluir la fila marcada. No es otra
medición. Una fila sin unidades aporta cero aunque tenga otras dimensiones.
Conserva la información original y materializa los parciales para lectura.
La edición ordinaria queda bloqueada; esta API usa identificadores y versión.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext, DecimalException
import json
from math import isfinite


@dataclass(frozen=True)
class FilaPlanillaPZH:
    identificador: int
    comentario: bytes
    dimensiones: tuple
    indicador: int | None
    estado: int | None
    subtotal_origen: D | None


def _json(v):
    return json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(',',':'))


@contextmanager
def _transaccion(conn):
    conn.execute('SAVEPOINT planilla_nativa_pzh')
    try:
        yield
        conn.execute('RELEASE planilla_nativa_pzh')
    except BaseException:
        conn.execute('ROLLBACK TO planilla_nativa_pzh')
        conn.execute('RELEASE planilla_nativa_pzh')
        raise


def _red(d):
    return d.quantize(D('.01'),rounding=ROUND_HALF_UP)


def _decimal(x):
    if x is None:
        return None
    if isinstance(x,bool) or not isinstance(x,(D,str,int,float)) or len(str(x))>64:
        raise ValueError('Dimensión PZH no válida.')
    try:
        d=D(str(x)); f=float(d)
    except (DecimalException,ValueError,OverflowError) as e:
        raise ValueError('Dimensión PZH no válida.') from e
    if not d.is_finite() or abs(d)>D('1e15') or not isfinite(f) or D(str(f))!=d:
        raise ValueError('Dimensión PZH no representable.')
    return d


def _origen(filas):
    return [{'identificador':f.identificador,'comentario_hex':f.comentario.hex(),
             'dimensiones':[str(x) if x is not None else None for x in f.dimensiones],
             'indicador':f.indicador,'estado':f.estado,
             'subtotal_origen':str(f.subtotal_origen) if f.subtotal_origen is not None else None}
            for f in filas]


def _recalcular(filas):
    if not filas or len({f['identificador'] for f in filas})!=len(filas):
        raise ValueError('Identidad de líneas PZH no unívoca.')
    out=[];total=D('0.00');bloque=D('0.00')
    with localcontext() as ctx:
        ctx.prec=120
        for f in filas:
            if (type(f['identificador']) is not int or f['identificador']<0
                or f['indicador'] not in (None,2) or f['estado'] not in (None,1)
                or len(f['dimensiones'])!=4):
                raise ValueError('Fila PZH fuera de la variante contrastada.')
            comentario=bytes.fromhex(f['comentario_hex']).decode('cp1252')
            if '\x00' in comentario:
                raise ValueError('Comentario con terminador interno.')
            dims=[_decimal(x) for x in f['dimensiones']]
            p=D('0.00')
            if dims[0] is not None:
                p=D(1)
                for x in dims:
                    if x is not None:p*=x
                p=_red(p)
            _decimal(p)
            total+=p;bloque+=p
            sub=bloque if f['indicador']==2 else None
            if sub is not None:
                _decimal(sub);bloque=D('0.00')
            out.append({'identificador':f['identificador'],
                        'comentario_hex':f['comentario_hex'],
                        'dimensiones':[str(x) if x is not None else None for x in dims],
                        'indicador':f['indicador'],'estado':f['estado'],
                        'parcial':str(p),'subtotal':str(sub) if sub is not None else None})
        _decimal(total)
    return {'filas':out,'total':str(total)}


def preparar_planilla_pzh(auditadas, cantidad):
    """Solo grupos ya contrastados íntegramente con BC3 en el importador."""
    filas=[]
    for a in auditadas:
        m=a.medicion
        if (a.marca!=0 or a.referencia is not None or m.fase!=1
            or m.indicador not in (None,2) or m.estado not in (None,1)
            or m.texto_auxiliar is not None
            or (m.valor_auxiliar is not None and m.indicador!=2)):
            raise ValueError('Marca o campo de medición no contrastado.')
        dims=(m.unidades,m.longitud,m.anchura,m.altura)
        filas.append(FilaPlanillaPZH(m.identificador,m.comentario,dims,
                        m.indicador,m.estado,m.valor_auxiliar))
    orig=_origen(filas)
    actual=_recalcular(orig)
    if D(actual['total'])!=cantidad:
        raise ValueError('La planilla nativa no concilia con el metrado.')
    for f,a in zip(orig,actual['filas']):
        if f['indicador']==2:
            esperado=D(a['subtotal'])
            almacenado=f['subtotal_origen']
            if (almacenado is None and esperado!=0 or
                almacenado is not None and _red(D(almacenado))!=esperado):
                raise ValueError('Subtotal de bloque PZH no conciliado.')
    return tuple(filas)


def _esquema(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS planillas_nativas_pzh (
        partida_id INTEGER PRIMARY KEY REFERENCES partidas(id) ON DELETE CASCADE,
        relacion INTEGER NOT NULL, precision INTEGER NOT NULL CHECK(precision=2),
        version INTEGER NOT NULL DEFAULT 0 CHECK(version>=0),
        origen_json TEXT NOT NULL, actual_json TEXT NOT NULL,
        en_edicion INTEGER NOT NULL DEFAULT 0 CHECK(en_edicion IN (0,1)))''')

    def bloqueada(ref):
        return f'''EXISTS (SELECT 1 FROM planillas_nativas_pzh n JOIN partidas p
          ON p.id=n.partida_id WHERE n.partida_id={ref} AND n.en_edicion=0)'''
    for tabla in ('metrados_detalle','acero_detalle'):
        for evento,expr in (
                ('INSERT',bloqueada('NEW.partida_id')),
                ('UPDATE',bloqueada('OLD.partida_id')+' OR '+bloqueada('NEW.partida_id')),
                ('DELETE',bloqueada('OLD.partida_id'))):
            conn.execute(f'''CREATE TRIGGER IF NOT EXISTS pzh_proteger_{tabla}_{evento.lower()}
                BEFORE {evento} ON {tabla} WHEN {expr}
                BEGIN SELECT RAISE(ABORT,'Utilice la edición de planilla PZH nativa'); END''')
    conn.execute(f'''CREATE TRIGGER IF NOT EXISTS pzh_proteger_partida
        BEFORE UPDATE OF metrado,metrado_redondeo,es_titulo,es_subanalisis,proyecto_id ON partidas
        WHEN ({bloqueada('OLD.id')}) AND (
            OLD.metrado IS NOT NEW.metrado OR OLD.metrado_redondeo IS NOT NEW.metrado_redondeo
            OR OLD.es_titulo IS NOT NEW.es_titulo OR OLD.es_subanalisis IS NOT NEW.es_subanalisis
            OR OLD.proyecto_id IS NOT NEW.proyecto_id)
        BEGIN SELECT RAISE(ABORT,'Utilice la edición de planilla PZH nativa'); END''')
    conn.execute('''CREATE TRIGGER IF NOT EXISTS pzh_proteger_desvinculacion
        BEFORE DELETE ON planillas_nativas_pzh WHEN OLD.en_edicion=0 AND
        EXISTS(SELECT 1 FROM partidas WHERE id=OLD.partida_id)
        BEGIN SELECT RAISE(ABORT,'La planilla PZH nativa no se desvincula automáticamente'); END''')


def _filas_sql(actual,ids=None):
    if ids is None:ids=[None]*len(actual['filas'])
    if len(ids)!=len(actual['filas']):
        raise ValueError('Identidad de filas materializadas no válida.')
    vals=[]
    for orden,(fid,f) in enumerate(zip(ids,actual['filas'])):
        a,b,c,d=(None if x is None else float(_decimal(x)) for x in f['dimensiones'])
        vals.append((fid,orden,bytes.fromhex(f['comentario_hex']).decode('cp1252'),
                     None,a,None,b,c,d,float(_decimal(f['parcial']))))
    return vals


def _materializacion(conn,partida,actual):
    filas=[tuple(r) for r in conn.execute(
        '''SELECT id,orden,descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial
           FROM metrados_detalle WHERE partida_id=? ORDER BY orden,id''',(partida,))]
    ids=[r[0] for r in filas]
    p=conn.execute('SELECT metrado,es_titulo,es_subanalisis,metrado_redondeo FROM partidas WHERE id=?',(partida,)).fetchone()
    if (filas!=_filas_sql(actual,ids) or p is None or p[1] or p[2] or p[3]!='fila'
        or D(str(p[0]))!=D(actual['total'])
        or conn.execute('SELECT 1 FROM acero_detalle WHERE partida_id=?',(partida,)).fetchone()):
        raise ValueError('Planilla materializada PZH incoherente.')
    return ids


def _escribir(conn,partida,actual,ids=None):
    from core.database import guardar_filas_metrado
    nuevos=guardar_filas_metrado(conn,partida,_filas_sql(actual,ids))
    conn.execute('UPDATE partidas SET metrado=? WHERE id=?',(float(_decimal(actual['total'])),partida))
    if _materializacion(conn,partida,actual)!=nuevos:
        raise ValueError('Identidad de filas PZH diferente.')
    return nuevos


def _activar_planilla_pzh(conn,partida,relacion,padre,hijo,filas,cantidad):
    """Uso interno: el importador ya contrastó identidad y BC3 completo."""
    o={'relacion':relacion,'padre':padre.hex(),'hijo':hijo.hex(),'filas':_origen(filas)}
    a=_recalcular(o['filas'])
    if D(a['total'])!=cantidad:
        raise ValueError('Total de activación PZH diferente.')
    p=conn.execute('SELECT metrado,es_titulo,es_subanalisis,metrado_redondeo FROM partidas WHERE id=?',(partida,)).fetchone()
    if p is None or p[1] or p[2] or p[3]!='fila' or D(str(p[0]))!=cantidad:
        raise ValueError('Partida no equivalente a la planilla PZH.')
    _esquema(conn)
    if any(conn.execute(f'SELECT 1 FROM {t} WHERE partida_id=?',(partida,)).fetchone()
           for t in ('metrados_detalle','acero_detalle','planillas_nativas_pzh')):
        raise ValueError('La partida ya tiene detalle.')
    conn.execute('''INSERT INTO planillas_nativas_pzh
      (partida_id,relacion,precision,origen_json,actual_json,en_edicion) VALUES (?,?,2,?,?,1)''',
      (partida,relacion,_json(o),_json(a)))
    ids=_escribir(conn,partida,a)
    conn.execute('UPDATE planillas_nativas_pzh SET en_edicion=0 WHERE partida_id=?',(partida,))
    return ids


def leer_planilla_pzh(conn,partida):
    """Verifica el original archivado, su vínculo, cálculo y vista materializada."""
    r=conn.execute('''SELECT n.relacion,n.precision,n.version,n.origen_json,n.actual_json,n.en_edicion,p.proyecto_id
       FROM planillas_nativas_pzh n JOIN partidas p ON p.id=n.partida_id WHERE n.partida_id=?''',(partida,)).fetchone()
    if r is None or r[5] or r[1]!=2 or r[2]<0:
        raise ValueError('Planilla PZH ausente o en edición.')
    o=json.loads(r[3]);a=json.loads(r[4])
    from core.proyecto_pzh_declarado import recuperar_fuentes_pzh_declarado
    from core.mediciones_pzh import auditar_mediciones_pzh
    original,_,mapa=recuperar_fuentes_pzh_declarado(conn,r[6])
    mapa_p=[f for f in mapa['partidas'] if f['id']==partida]
    if (len(mapa_p)!=1 or mapa_p[0]['padre']!=o['padre'] or mapa_p[0]['codigo']!=o['hijo']
        or mapa_p[0]['relacion']!=r[0] or o['relacion']!=r[0]
        or str(partida) not in mapa.get('planillas_pzh_nativas',{})):
        raise ValueError('Identidad de partida PZH no corroborada.')
    grupo=[x for x in auditar_mediciones_pzh(original)
           if x.medicion.padre.hex()==o['padre'] and x.medicion.hijo.hex()==o['hijo']]
    total_origen=D(_recalcular(o['filas'])['total'])
    if (_origen(preparar_planilla_pzh(grupo,total_origen))!=o['filas']
        or _recalcular(a['filas'])!=a
        or [(f['identificador'],f['indicador'],f['estado']) for f in o['filas']] !=
           [(f['identificador'],f['indicador'],f['estado']) for f in a['filas']]):
        raise ValueError('Procedencia o cálculo de planilla PZH incoherente.')
    ids=_materializacion(conn,partida,a)
    if mapa['planillas_pzh_nativas'][str(partida)]!=[
           {'id':i,'origen':f['identificador']} for i,f in zip(ids,o['filas'])]:
        raise ValueError('Identidad materializada PZH incoherente.')
    return {'partida_id':partida,'relacion':r[0],'precision':r[1],'version':r[2],
            'origen':o,'actual':a,'ids':ids}


def guardar_ediciones_planilla_pzh(conn,partida,ediciones,*,version):
    """Edición conjunta de comentarios y cuatro dimensiones por ID nativo.

    No modifica marcas ni inventa fórmulas o referencias a subtotales.
    """
    if not isinstance(ediciones,(tuple,list)) or not 1<=len(ediciones)<=10000:
        raise ValueError('Ediciones PZH no válidas.')
    with _transaccion(conn):
        g=leer_planilla_pzh(conn,partida)
        if type(version) is not int or version!=g['version']:
            raise ValueError('Versión de planilla PZH distinta.')
        borrador=g['actual']['filas']
        por_id={f['identificador']:f for f in borrador}
        vistos=set()
        for e in ediciones:
            if (not isinstance(e,dict) or set(e)-{'identificador','comentario','dimensiones'}
                or 'identificador' not in e or type(e['identificador']) is not int
                or e['identificador'] not in por_id or e['identificador'] in vistos
                or len(e)<2):
                raise ValueError('Edición de fila PZH no válida.')
            i=e['identificador'];f=por_id[i];vistos.add(i)
            if 'comentario' in e:
                c=e['comentario']
                if not isinstance(c,str) or len(c)>65535 or '\x00' in c:
                    raise ValueError('Comentario PZH no válido.')
                try:f['comentario_hex']=c.encode('cp1252').hex()
                except UnicodeEncodeError as exc:raise ValueError('Comentario fuera de CP1252.') from exc
            if 'dimensiones' in e:
                dims=e['dimensiones']
                if not isinstance(dims,(tuple,list)) or len(dims)!=4:
                    raise ValueError('Se requieren cuatro dimensiones.')
                f['dimensiones']=[str(_decimal(x)) if x is not None else None for x in dims]
        a=_recalcular(borrador)
        n=conn.execute('''UPDATE planillas_nativas_pzh SET en_edicion=1
           WHERE partida_id=? AND version=? AND en_edicion=0''',(partida,version)).rowcount
        if n!=1:
            raise ValueError('Versión de planilla PZH distinta.')
        if _escribir(conn,partida,a,g['ids'])!=g['ids']:
            raise ValueError('IDs de planilla PZH modificados.')
        conn.execute('''UPDATE planillas_nativas_pzh SET actual_json=?,version=version+1,en_edicion=0
           WHERE partida_id=?''',(_json(a),partida))
        return leer_planilla_pzh(conn,partida)
