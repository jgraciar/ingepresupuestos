# SPDX-License-Identifier: GPL-3.0-or-later
"""Planillas de la variante histórica ANSI Presto 8.8, sin fuente PZH.

Los grupos se contrastan con M, D y la ruta jerárquica. La marca 1 cierra
el bloque tras contabilizar la fila; sin unidades la contribución es cero.
No se infieren marcas, fórmulas, estados internos ni IDs del programa fuente.
"""
from decimal import Decimal as D
import json
import re
from contextlib import contextmanager

from core.contraste_detalle_medicion_pzh import _mediciones_bc3
from core.contraste_factor_pzh import _descomposiciones
from core.planilla_nativa_pzh import (
    _recalcular, _materializacion, _escribir, _json, _decimal,
)

TABLA = 'planillas_historicas_bc3'
CABECERA = b'~V|SOFT S.A.|FIEBDC-3/2002|Presto 8.8||ANSI|'


def _error(msg):
    from core.bc3_importer import Bc3Error
    raise Bc3Error(msg)


def _origen(q, filas):
    origen=[]
    for i,(marca,texto,dims) in enumerate(filas,1):
        texto.decode('cp1252')  # no sustituir bytes inválidos
        if any(c<32 or c==127 for c in texto):
            raise ValueError('Control de texto no representable.')
        if any(x is not None and x!=x.quantize(D('.01')) for x in dims):
            raise ValueError('Dimensión fuera de la precisión histórica.')
        origen.append({'identificador':i,'comentario_hex':texto.hex(),
                       'dimensiones':[None if x is None else str(x) for x in dims],
                       'indicador':2 if marca==b'1' else None,'estado':None,
                       'subtotal_origen':None})
    actual=_recalcular(origen)
    if D(actual['total'])!=q:
        raise ValueError('Las líneas no suman la cantidad declarada.')
    return origen


def preparar_planillas_historicas(raw, bc3):
    """Prueba estricta de toda la variante; toda discrepancia impide activarla."""
    if (raw.split(b'\r\n',1)[0]!=CABECERA or bc3['codificacion']!='cp1252'
        or bc3['version']!='FIEBDC-3/2002' or bc3['programa']!='Presto 8.8'
        or bc3['decimales_medicion']!=2 or bc3['decimales_linea_medicion']!=2):
        _error('Variante histórica BC3 no contrastada.')
    # No aceptar registros de continuación, mediciones divididas o campos
    # adicionales ignorados por el lector normal.
    try:
        if raw.count(b'\n')!=raw.count(b'\r\n') or not raw.endswith(b'\r\n'):
            raise ValueError('Separadores de registro distintos.')
        meds=_mediciones_bc3(raw)
        descomp=_descomposiciones(raw)
        posiciones={}
        for l in raw.split(b'\r\n'):
            if l.startswith(b'~N|') or l.startswith(b'~Y|'):
                raise ValueError('Registro de continuación no contrastado.')
            if not l.startswith(b'~M|'):continue
            p=l.split(b'|')
            if len(p)!=6 or p[-1] or not p[4].endswith(b'\\'):
                raise ValueError('Registro M fuera de la variante.')
            k=tuple(x.rstrip(b'#') for x in p[1].split(b'\\'))
            if not re.fullmatch(rb'(?:[1-9][0-9]*\\)+',p[2]):
                raise ValueError('Posición no contrastada.')
            posiciones[k]=tuple(int(x) for x in p[2].split(b'\\')[:-1])
        grupos={}
        for (padre,hijo),(q,filas) in meds.items():
            p,h=padre.decode('cp1252'),hijo.decode('cp1252')
            if p not in bc3['capitulos'] or h in bc3['capitulos'] or p.strip()!=p or h.strip()!=h:
                raise ValueError('Pareja de medición no contrastada.')
            ref=[(f,c) for k,f,c in descomp.get(padre,()) if k==hijo]
            if len(ref)!=1 or ref[0]!=(D(1),q):
                raise ValueError('Cantidad D distinta o relación no unívoca.')
            grupo={'padre':p,'hijo':h,'posicion':list(posiciones[padre,hijo]),
                   'filas':_origen(q,filas)}
            if (p,h) in grupos:raise ValueError('Código no unívoco.')
            grupos[p,h]=grupo
        # Contrastamos ruta y cantidad del lector general, pero comentarios y
        # ausencias provienen de los bytes exactos, no de campos recortados.
        if len(grupos)!=len(bc3['mediciones']):
            raise ValueError('Número de grupos M distinto.')
        for m in bc3['mediciones']:
            g=grupos[m['padre'],m['hijo']]
            if (g['posicion']!=list(m['pos']) or m['total'] is None
                or D(str(m['total']))!=D(_recalcular(g['filas'])['total'])):
                raise ValueError('Ruta o cantidad M discordante.')
        return grupos
    except (ValueError, KeyError, ArithmeticError, UnicodeError) as e:
        _error(f'Mediciones históricas no conciliadas: {e}')


@contextmanager
def _transaccion(conn):
    conn.execute('SAVEPOINT planilla_historica_bc3')
    try:
        yield
        conn.execute('RELEASE planilla_historica_bc3')
    except BaseException:
        conn.execute('ROLLBACK TO planilla_historica_bc3')
        conn.execute('RELEASE planilla_historica_bc3')
        raise


def _esquema(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS planillas_historicas_bc3 (
        partida_id INTEGER PRIMARY KEY REFERENCES partidas(id) ON DELETE CASCADE,
        proyecto_id INTEGER NOT NULL REFERENCES bc3_fuentes_precios_declarados(proyecto_id) ON DELETE CASCADE,
        precision INTEGER NOT NULL CHECK(precision=2),
        version INTEGER NOT NULL DEFAULT 0 CHECK(version>=0),
        origen_json TEXT NOT NULL, actual_json TEXT NOT NULL,
        ids_json TEXT NOT NULL,
        en_edicion INTEGER NOT NULL DEFAULT 0 CHECK(en_edicion IN (0,1)))''')

    def bloqueada(ref):
        return f'''EXISTS (SELECT 1 FROM {TABLA} n JOIN partidas p
          ON p.id=n.partida_id WHERE n.partida_id={ref} AND n.en_edicion=0)'''
    for tabla in ('metrados_detalle','acero_detalle'):
        for evento,expr in (
                ('INSERT',bloqueada('NEW.partida_id')),
                ('UPDATE',bloqueada('OLD.partida_id')+' OR '+bloqueada('NEW.partida_id')),
                ('DELETE',bloqueada('OLD.partida_id'))):
            conn.execute(f'''CREATE TRIGGER IF NOT EXISTS bc3h_proteger_{tabla}_{evento.lower()}
                BEFORE {evento} ON {tabla} WHEN {expr}
                BEGIN SELECT RAISE(ABORT,'Utilice la edición de planilla histórica BC3'); END''')
    conn.execute(f'''CREATE TRIGGER IF NOT EXISTS bc3h_proteger_partida
        BEFORE UPDATE OF metrado,metrado_redondeo,es_titulo,es_subanalisis,proyecto_id,item ON partidas
        WHEN ({bloqueada('OLD.id')}) AND (
            OLD.metrado IS NOT NEW.metrado OR OLD.metrado_redondeo IS NOT NEW.metrado_redondeo
            OR OLD.es_titulo IS NOT NEW.es_titulo OR OLD.es_subanalisis IS NOT NEW.es_subanalisis
            OR OLD.proyecto_id IS NOT NEW.proyecto_id OR OLD.item IS NOT NEW.item)
        BEGIN SELECT RAISE(ABORT,'Utilice la edición de planilla histórica BC3'); END''')
    conn.execute('''CREATE TRIGGER IF NOT EXISTS bc3h_proteger_desvinculacion
        BEFORE DELETE ON planillas_historicas_bc3 WHEN OLD.en_edicion=0 AND
        EXISTS(SELECT 1 FROM partidas WHERE id=OLD.partida_id)
        BEGIN SELECT RAISE(ABORT,'La planilla histórica BC3 no se desvincula automáticamente'); END''')


def _ruta(item):
    return [int(x) for x in item.split('.')]


def activar_planillas_historicas(conn,pid,mapa,planillas):
    """Uso interno: la conciliación documental y su fuente ya persistieron."""
    _esquema(conn)
    for item,g in planillas.items():
        i=mapa[item]
        p=conn.execute('SELECT proyecto_id,item,metrado,es_titulo,es_subanalisis,metrado_redondeo FROM partidas WHERE id=?',(i,)).fetchone()
        a=_recalcular(g['filas'])
        if (p is None or p[0]!=pid or _ruta(p[1])!=g['posicion']
            or D(str(p[2]))!=D(a['total']) or p[3] or p[4] or p[5]!='fila'
            or conn.execute('SELECT 1 FROM metrados_detalle WHERE partida_id=?',(i,)).fetchone()
            or conn.execute('SELECT 1 FROM acero_detalle WHERE partida_id=?',(i,)).fetchone()):
            _error('Partida histórica persistida incompatible.')
        conn.execute(f'''INSERT INTO {TABLA}
            (partida_id,proyecto_id,precision,origen_json,actual_json,ids_json,en_edicion)
            VALUES (?,?,2,?,?,?,1)''',(i,pid,_json(g),_json(a),'[]'))
        ids=_escribir(conn,i,a)
        conn.execute(f'UPDATE {TABLA} SET ids_json=?,en_edicion=0 WHERE partida_id=?',(_json(ids),i))


def leer_planilla_historica(conn,partida):
    """Comprueba los bytes de procedencia, identidad, cálculo y materialización."""
    from core.bc3_importer import _parsear_bc3
    from core.bc3_precios_declarados import leer_fuente_declarada
    r=conn.execute(f'SELECT proyecto_id FROM {TABLA} WHERE partida_id=?',(partida,)).fetchone()
    if r is None:raise ValueError('Planilla histórica BC3 no disponible.')
    raw=leer_fuente_declarada(conn,r['proyecto_id'])
    grupos=preparar_planillas_historicas(raw,_parsear_bc3(raw,'fuente.bc3'))
    return _leer_planilla_historica(conn,partida,r['proyecto_id'],grupos)


def _leer_planilla_historica(conn,partida,pid,grupos):
    # Lector interno para una revisión de todo el presupuesto; las fuentes
    # y los grupos ya se verificaron dentro de la misma transacción.
    r=conn.execute(f'''SELECT n.*,p.item,p.proyecto_id AS proyecto_real
       FROM {TABLA} n JOIN partidas p ON p.id=n.partida_id WHERE n.partida_id=?''',(partida,)).fetchone()
    if (r is None or r['en_edicion'] or r['proyecto_id']!=pid or r['proyecto_real']!=pid
        or r['precision']!=2 or r['version']<0):
        raise ValueError('Planilla histórica BC3 no disponible.')
    o=json.loads(r['origen_json']);a=json.loads(r['actual_json'])
    if (grupos.get((o['padre'],o['hijo']))!=o or _ruta(r['item'])!=o['posicion']
        or _recalcular(a['filas'])!=a
        or [(f['identificador'],f['indicador'],f['estado']) for f in o['filas']] !=
           [(f['identificador'],f['indicador'],f['estado']) for f in a['filas']]):
        raise ValueError('Procedencia o cálculo de planilla histórica incoherente.')
    ids=_materializacion(conn,partida,a)
    if ids!=json.loads(r['ids_json']):
        raise ValueError('IDs de planilla histórica incoherentes.')
    return {'partida_id':partida,'precision':2,'version':r['version'],
            'origen':o,'actual':a,'ids':ids}


def guardar_ediciones_planilla_historica(conn,partida,ediciones,*,version):
    """Edita dimensiones/comentarios; nunca cambia marca ni orden de origen."""
    if not isinstance(ediciones,(tuple,list)) or not 1<=len(ediciones)<=10000:
        raise ValueError('Ediciones históricas no válidas.')
    with _transaccion(conn):
        g=leer_planilla_historica(conn,partida)
        if type(version) is not int or version!=g['version']:
            raise ValueError('Versión de planilla histórica distinta.')
        borrador=g['actual']['filas'];por_id={f['identificador']:f for f in borrador}
        vistos=set()
        for e in ediciones:
            if (not isinstance(e,dict) or set(e)-{'identificador','comentario','dimensiones'}
                or type(e.get('identificador')) is not int
                or e['identificador'] not in por_id or e['identificador'] in vistos or len(e)<2):
                raise ValueError('Edición histórica no válida.')
            i=e['identificador'];f=por_id[i];vistos.add(i)
            if 'comentario' in e:
                c=e['comentario']
                if not isinstance(c,str) or len(c)>65535 or '\x00' in c:
                    raise ValueError('Comentario no válido.')
                f['comentario_hex']=c.encode('cp1252').hex()
            if 'dimensiones' in e:
                dims=e['dimensiones']
                if not isinstance(dims,(tuple,list)) or len(dims)!=4:
                    raise ValueError('Se requieren cuatro dimensiones.')
                ds=[_decimal(x) for x in dims]
                if any(x is not None and x!=x.quantize(D('.01')) for x in ds):
                    raise ValueError('Dimensión fuera de la precisión histórica.')
                f['dimensiones']=[None if x is None else str(x) for x in ds]
        a=_recalcular(borrador)
        n=conn.execute(f'''UPDATE {TABLA} SET en_edicion=1
           WHERE partida_id=? AND version=? AND en_edicion=0''',(partida,version)).rowcount
        if n!=1:raise ValueError('Versión de planilla histórica distinta.')
        if _escribir(conn,partida,a,g['ids'])!=g['ids']:
            raise ValueError('IDs de planilla histórica modificados.')
        conn.execute(f'''UPDATE {TABLA} SET actual_json=?,version=version+1,en_edicion=0
           WHERE partida_id=?''',(_json(a),partida))
        return leer_planilla_historica(conn,partida)
