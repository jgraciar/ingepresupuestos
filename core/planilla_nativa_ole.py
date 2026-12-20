# SPDX-License-Identifier: GPL-3.0-or-later
"""Motor de planilla OLE con precisión local y cálculo por grupo.

La tabla nativa conserva expresiones, marcas, dimensiones exactas y
procedencia. metrados_detalle es su proyección materializada de lectura;
las operaciones de edición ordinaria no pueden sobrescribirla.
"""
from decimal import Decimal as D
import json

from core.revision_mediciones_ole import (
    _json, _transaccion, _recalcular, editar_detalle_ole, leer_grupo_revision_ole,
    obtener_original_ole)


def _esquema(conn):
    # No executescript: terminaría la transacción del llamante.
    conn.execute('''CREATE TABLE IF NOT EXISTS planillas_nativas_ole (
        partida_id INTEGER PRIMARY KEY REFERENCES partidas(id) ON DELETE CASCADE,
        revision_id INTEGER NOT NULL, relacion INTEGER NOT NULL,
        version_origen INTEGER NOT NULL, version INTEGER NOT NULL DEFAULT 0,
        precision INTEGER NOT NULL CHECK(precision BETWEEN 0 AND 6),
        origen_json TEXT NOT NULL, actual_json TEXT NOT NULL,
        en_edicion INTEGER NOT NULL DEFAULT 0 CHECK(en_edicion IN (0,1)),
        FOREIGN KEY(revision_id,relacion)
           REFERENCES grupos_revision_mediciones_ole(revision_id,relacion))''')
    # Protección contra edición de las planillas ordinarias, incluidos los
    # caminos que escriben directamente en SQL. No es un control de acceso.
    def bloqueada(ref):
        return f'''EXISTS (SELECT 1 FROM planillas_nativas_ole n JOIN partidas p
          ON p.id=n.partida_id WHERE n.partida_id={ref} AND n.en_edicion=0)'''
    for tabla in ('metrados_detalle','acero_detalle'):
        for evento,expr in (
                ('INSERT',bloqueada('NEW.partida_id')),
                ('UPDATE',bloqueada('OLD.partida_id')+' OR '+bloqueada('NEW.partida_id')),
                ('DELETE',bloqueada('OLD.partida_id'))):
            conn.execute(f'''CREATE TRIGGER IF NOT EXISTS ole_proteger_{tabla}_{evento.lower()}
                BEFORE {evento} ON {tabla} WHEN {expr}
                BEGIN SELECT RAISE(ABORT,'Utilice la edición de planilla nativa'); END''')
    conn.execute(f'''CREATE TRIGGER IF NOT EXISTS ole_proteger_partida
        BEFORE UPDATE OF metrado,metrado_redondeo,es_titulo,es_subanalisis ON partidas
        WHEN ({bloqueada('OLD.id')}) AND (
            OLD.metrado IS NOT NEW.metrado OR OLD.metrado_redondeo IS NOT NEW.metrado_redondeo
            OR OLD.es_titulo IS NOT NEW.es_titulo OR OLD.es_subanalisis IS NOT NEW.es_subanalisis)
        BEGIN SELECT RAISE(ABORT,'Utilice la edición de planilla nativa'); END''')
    conn.execute('''CREATE TRIGGER IF NOT EXISTS ole_proteger_desvinculacion
        BEFORE DELETE ON planillas_nativas_ole WHEN OLD.en_edicion=0 AND
        EXISTS(SELECT 1 FROM partidas WHERE id=OLD.partida_id)
        BEGIN SELECT RAISE(ABORT,'Desvincule expresamente la planilla nativa'); END''')


def _real(x):
    if x is None:
        return None
    d=D(x);v=float(d)
    if D(str(v))!=d:
        raise ValueError('Valor no representable en la planilla materializada.')
    return v


def _filas_sql(actual,ids=None):
    if ids is None:ids=[None]*len(actual['filas'])
    if len(ids)!=len(actual['filas']):
        raise ValueError('Número de filas de destino distinto.')
    vals=[]
    for fid,f in zip(ids,actual['filas']):
        a,b,c,d=map(_real,f['dimensiones'])
        # La descripción no sustituye a la expresión ni altera sus bytes.
        texto=bytes.fromhex(f['comentario_hex']).decode('cp1252')
        vals.append((fid,f['fila'],texto,None,a,None,b,c,d,_real(f['parcial_redondeado'])))
    return vals


def _filas_guardadas(conn,partida):
    return [tuple(x) for x in conn.execute(
        '''SELECT id,orden,descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial
           FROM metrados_detalle WHERE partida_id=? ORDER BY orden,id''',(partida,))]


def _comprobar_materializacion(conn,partida,actual):
    reales=_filas_guardadas(conn,partida)
    if reales!=_filas_sql(actual,[r[0] for r in reales]):
        raise ValueError('Vista materializada de mediciones incoherente.')
    p=conn.execute('SELECT metrado FROM partidas WHERE id=?',(partida,)).fetchone()
    if p is None or D(str(p[0]))!=D(actual['total']):
        raise ValueError('Metrado de partida diferente de la planilla nativa.')
    return [r[0] for r in reales]


def _escribir(conn,partida,actual,ids=None):
    from core.database import guardar_filas_metrado
    filas=_filas_sql(actual,ids)
    nuevos=guardar_filas_metrado(conn,partida,filas)
    conn.execute('UPDATE partidas SET metrado=? WHERE id=?',(_real(actual['total']),partida))
    if _comprobar_materializacion(conn,partida,actual)!=nuevos:
        raise ValueError('Identidad de filas de destino diferente.')


def activar_planilla_ole(conn,revision,relacion,partida,*,version,confirmar=False):
    """Asocia una revisión a una partida vacía por coincidencia explícita.

    No modifica el presupuesto de partida durante la activación ni aplica
    precios o porcentajes. El traslado de una cantidad editada exige que
    ya coincida con el presupuesto de destino.
    """
    if confirmar is not True:
        raise ValueError('Confirme la correspondencia relación-partida.')
    with _transaccion(conn):
        obtener_original_ole(conn,revision)
        g=leer_grupo_revision_ole(conn,revision,relacion)
        o=g['origen'];a=g['actual']
        if type(version) is not int or version!=g['version'] or o['variante_parametrica']:
            raise ValueError('Versión o variante de origen no representable.')
        p=conn.execute('''SELECT descripcion,unidad,metrado,es_titulo,es_subanalisis,metrado_redondeo
                          FROM partidas WHERE id=?''',(partida,)).fetchone()
        if (p is None or p[3] or p[4] or p[5]!='fila' or
                p[0]!=bytes.fromhex(o['resumen_hex']).decode('cp1252') or
                p[1]!=bytes.fromhex(o['unidad_hex']).decode('cp1252') or
                D(str(p[2]))!=D(a['total'])):
            raise ValueError('Partida de destino no equivalente.')
        _esquema(conn)
        if any(conn.execute(f'SELECT 1 FROM {t} WHERE partida_id=?',(partida,)).fetchone()
               for t in ('metrados_detalle','acero_detalle','planillas_nativas_ole')):
            raise ValueError('La partida ya tiene detalle.')
        conn.execute('''INSERT INTO planillas_nativas_ole
            (partida_id,revision_id,relacion,version_origen,precision,origen_json,actual_json,en_edicion)
            VALUES (?,?,?,?,?,?,?,1)''',(partida,revision,relacion,version,g['precision'],_json(g),_json(a)))
        _escribir(conn,partida,a)
        conn.execute('UPDATE planillas_nativas_ole SET en_edicion=0 WHERE partida_id=?',(partida,))
        return leer_planilla_ole(conn,partida)


def leer_planilla_ole(conn,partida):
    r=conn.execute('''SELECT revision_id,relacion,version_origen,version,precision,
                      origen_json,actual_json,en_edicion FROM planillas_nativas_ole
                      WHERE partida_id=?''',(partida,)).fetchone()
    if r is None or r[7]!=0:
        raise ValueError('Planilla nativa ausente o en edición.')
    g=json.loads(r[5]);a=json.loads(r[6]);o=g['origen']
    if (r[1]!=o['relacion'] or r[2]!=g['version'] or r[4]!=g['precision'] or
            _recalcular(o['mascara'],r[4],g['actual']['filas'])!=g['actual'] or
            _recalcular(o['mascara'],r[4],a['filas'])!=a or
            [x['marca'] for x in a['filas']] != [x['marca'] for x in g['actual']['filas']]):
        raise ValueError('Planilla nativa incoherente.')
    ids=_comprobar_materializacion(conn,partida,a)
    return {'partida_id':partida,'revision_id':r[0],'relacion':r[1],'version_origen':r[2],
            'version':r[3],'precision':r[4],'origen':o,'instantanea_activada':g['actual'],
            'actual':a,'ids':ids}


def guardar_ediciones_planilla_ole(conn,partida,ediciones,*,version):
    """Aplica las ediciones validadas juntas, conservando IDs y origen.

    Cada edición usa las mismas reglas que la previsualización, y se
    rechaza una versión obsoleta antes de modificar el presupuesto.
    """
    if not isinstance(ediciones,(list,tuple)) or not 1<=len(ediciones)<=10000:
        raise ValueError('Número de ediciones no válido.')
    with _transaccion(conn):
        g=leer_planilla_ole(conn,partida)
        if type(version) is not int or version!=g['version']:
            raise ValueError('Versión de planilla distinta.')
        borrador=g.copy()
        for e in ediciones:
            if not isinstance(e,dict) or 'fila' not in e or set(e)-{'fila','dimensiones','comentario'}:
                raise ValueError('Edición de planilla incoherente.')
            borrador['actual']=editar_detalle_ole(borrador,**e)
        actual=borrador['actual']
        n=conn.execute("""UPDATE planillas_nativas_ole SET en_edicion=1
              WHERE partida_id=? AND version=? AND en_edicion=0""",(partida,version)).rowcount
        if n!=1:
            raise ValueError('Versión de planilla distinta.')
        _escribir(conn,partida,actual,g['ids'])
        conn.execute("""UPDATE planillas_nativas_ole SET actual_json=?,version=version+1,en_edicion=0
                       WHERE partida_id=?""",(_json(actual),partida))
        return leer_planilla_ole(conn,partida)


def editar_planilla_ole(conn,partida,fila,*,version,dimensiones=None,comentario=None):
    """Edición activa con recálculo de todo el grupo y mismos IDs de fila."""
    return guardar_ediciones_planilla_ole(conn,partida,[
        {'fila':fila,'dimensiones':dimensiones,'comentario':comentario}],version=version)
