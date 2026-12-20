# SPDX-License-Identifier: GPL-3.0-or-later
"""Revisión editable de mediciones OLE recuperadas, separada del presupuesto.

No modifica las preferencias globales, no interpreta certificaciones ni
activa tasas económicas. El original y las filas iniciales no se editan.
"""
from contextlib import contextmanager
from decimal import Decimal as D, DecimalException
import hashlib
import io
import json

from core.auditoria_menfis_ole import REQUERIDOS, leer_tablas_menfis
from core.auditoria_mediciones_menfis import auditar_mediciones_menfis
from core.mediciones_ole_41000 import calcular_filas_41000


def _json(v):
    return json.dumps(v, ensure_ascii=True, sort_keys=True, separators=(',', ':'))


def _sha(b):
    return hashlib.sha256(b).hexdigest()


@contextmanager
def _transaccion(conn):
    conn.execute('SAVEPOINT revision_mediciones_ole')
    try:
        yield
        conn.execute('RELEASE revision_mediciones_ole')
    except BaseException:
        conn.execute('ROLLBACK TO revision_mediciones_ole')
        conn.execute('RELEASE revision_mediciones_ole')
        raise


def _recalcular(mascara, decimales, filas):
    try:
        entradas = [(f['marca'], tuple(D(v) if v is not None else None
                     for v in f['dimensiones']), bytes.fromhex(f['comentario_hex']))
                    for f in filas]
        calculadas, grupos, total, _ = calcular_filas_41000(mascara, entradas, decimales)
    except (DecimalException, KeyError, TypeError) as exc:
        raise ValueError('Detalle de revisión incoherente.') from exc
    return {'filas': calculadas, 'grupos_formula': grupos, 'total': str(total)}


def preparar_revision_ole(datos):
    a = auditar_mediciones_menfis(datos)
    if a is None:
        raise ValueError('Fuente sin mediciones de esta variante.')
    cabecera = a['cabecera_50000'] or {}
    precision = cabecera.get('precision_medicion_candidata')
    if type(precision) is not int or not 0 <= precision <= 6:
        raise ValueError('Precisión nativa no contrastada.')
    # La identificación de partida es por relación, nunca por cantidad.
    from xlrd.compdoc import CompDoc
    c = CompDoc(datos, logfile=io.StringIO())
    t = leer_tablas_menfis({k: c.get_named_stream(k) for k in REQUERIDOS})
    rs = {r.id: r for r in t['relaciones']}
    cs = {r.id: r for r in t['conceptos']}
    grupos = []
    for f in a['filas']:
        detalle = f.get('detalle', {})
        if (f.get('contraste_precision', {}).get('estado') != 'exacto'
                or 'filas' not in detalle):
            raise ValueError('Existe un grupo no conciliado a la precisión de origen.')
        r = rs[f['relacion']]
        h = cs[abs(r.hijo)]
        calculado = _recalcular(detalle['mascara'], precision, detalle['filas'])
        if D(calculado['total']) != D(f['contraste_precision']['suma_por_fila']):
            raise ValueError('Revisión no reproducible.')
        grupos.append({
            'relacion': r.id, 'padre': r.padre, 'hijo': r.hijo,
            'codigo_padre_hex': cs[r.padre].codigo.hex(),
            'codigo_hijo_hex': r.codigo_hijo.hex(), 'variante_parametrica': r.variante_parametrica,
            'unidad_hex': h.unidad.hex(), 'resumen_hex': h.resumen.hex(),
            'mascara': detalle['mascara'], 'cantidad_relacion': f['cantidad_relacion'],
            'cantidad_bloque': detalle['cantidad_total'], 'compresion': f['compresion'],
            'offset': f['offset'], 'original': calculado,
        })
    return {'sha256': _sha(datos), 'precision': precision, 'grupos': grupos,
            'importacion_presupuesto_autorizada': False}


def crear_revision_ole(conn, datos, *, confirmar=False):
    if confirmar is not True:
        raise ValueError('Confirme la creación de la revisión de mediciones.')
    m = preparar_revision_ole(datos)
    with _transaccion(conn):
        conn.execute('''CREATE TABLE IF NOT EXISTS revisiones_mediciones_ole (
            id INTEGER PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE,
            original BLOB NOT NULL, precision INTEGER NOT NULL CHECK(precision BETWEEN 0 AND 6))''')
        conn.execute('''CREATE TABLE IF NOT EXISTS grupos_revision_mediciones_ole (
            revision_id INTEGER NOT NULL REFERENCES revisiones_mediciones_ole(id) ON DELETE CASCADE,
            relacion INTEGER NOT NULL, origen_json TEXT NOT NULL, actual_json TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 0 CHECK(version >= 0),
            PRIMARY KEY(revision_id,relacion))''')
        existente = conn.execute('SELECT id,original,precision FROM revisiones_mediciones_ole WHERE sha256=?',
                                  (m['sha256'],)).fetchone()
        if existente is not None:
            if existente[1]!=datos or existente[2]!=m['precision']:
                raise ValueError('Original persistido diferente.')
            previos = {r[0]:r[1] for r in conn.execute(
                'SELECT relacion,origen_json FROM grupos_revision_mediciones_ole WHERE revision_id=?',
                (existente[0],))}
            if previos != {g['relacion']:_json(g) for g in m['grupos']}:
                raise ValueError('Procedencia persistida diferente.')
            return existente[0]
        rid = conn.execute('INSERT INTO revisiones_mediciones_ole(sha256,original,precision) VALUES (?,?,?)',
                           (m['sha256'],datos,m['precision'])).lastrowid
        conn.executemany('''INSERT INTO grupos_revision_mediciones_ole
             (revision_id,relacion,origen_json,actual_json) VALUES (?,?,?,?)''',
             [(rid,g['relacion'],_json(g),_json(g['original'])) for g in m['grupos']])
        return rid


def obtener_original_ole(conn, revision):
    r = conn.execute('SELECT original,sha256 FROM revisiones_mediciones_ole WHERE id=?',(revision,)).fetchone()
    if r is None or _sha(r[0]) != r[1]:
        raise ValueError('Original ausente o alterado.')
    return r[0]


def leer_grupo_revision_ole(conn, revision, relacion):
    r = conn.execute('''SELECT g.origen_json,g.actual_json,g.version,a.precision FROM
         grupos_revision_mediciones_ole g JOIN revisiones_mediciones_ole a ON a.id=g.revision_id
         WHERE g.revision_id=? AND g.relacion=?''',(revision,relacion)).fetchone()
    if r is None:
        raise ValueError('Grupo de revisión inexistente.')
    origen, actual = json.loads(r[0]), json.loads(r[1])
    if (origen['relacion'] != relacion or
            _recalcular(origen['mascara'],r[3],origen['original']['filas'])!=origen['original'] or
            _recalcular(origen['mascara'],r[3],actual['filas'])!=actual or
            [x['marca'] for x in actual['filas']] != [x['marca'] for x in origen['original']['filas']]):
        raise ValueError('Grupo persistido incoherente.')
    return {'origen':origen,'actual':actual,'version':r[2],'precision':r[3]}


def editar_detalle_ole(g, fila, *, dimensiones=None, comentario=None):
    """Recalcula una copia del grupo sin modificar el original ni persistir."""
    filas = json.loads(_json(g['actual']['filas']))
    if (type(fila) is not int or not 1 <= fila <= len(filas)
            or (dimensiones is None and comentario is None)):
        raise ValueError('Fila o edición no válida.')
    f = filas[fila-1]
    if dimensiones is not None:
        if f['marca'] not in (0,ord('E')) or len(dimensiones)!=4:
            raise ValueError('Marca o dimensiones no editables.')
        # Evitar la conversión a float y la introducción de valores
        # desmesurados: hasta 24 caracteres por literal decimal.
        if any(x is not None and (not isinstance(x,(str,D,int)) or
               type(x) is bool or len(str(x))>24) for x in dimensiones):
            raise ValueError('Dimensión no representable.')
        try:
            valores=[D(str(x)) if x is not None else None for x in dimensiones]
            if any(not x.is_finite() or abs(x)>D('1e15') or x.as_tuple().exponent < -18
                   for x in valores if x is not None):
                raise ValueError('Dimensión fuera de alcance.')
        except DecimalException as exc:
            raise ValueError('Dimensión no representable.') from exc
        f['dimensiones'] = [str(x) if x is not None else None for x in valores]
    if comentario is not None:
        if not isinstance(comentario,str) or len(comentario)>4096 or '\0' in comentario:
            raise ValueError('Comentario no representable.')
        try:
            f['comentario_hex']=comentario.encode('cp1252').hex()
        except UnicodeError as exc:
            raise ValueError('Comentario fuera de CP1252.') from exc
    return _recalcular(g['origen']['mascara'],g['precision'],filas)


def editar_fila_revision_ole(conn, revision, relacion, fila, *, version,
                             dimensiones=None, comentario=None):
    """Edita dimensiones o texto CP1252. En la marca E, el texto es fórmula.

    La máscara y las marcas originales se mantienen; las fórmulas se
    recalculan en todas las filas de su grupo. No se toca el presupuesto.
    """
    with _transaccion(conn):
        g = leer_grupo_revision_ole(conn,revision,relacion)
        if type(version) is not int or version != g['version']:
            raise ValueError('Versión de revisión diferente.')
        actual = editar_detalle_ole(g,fila,dimensiones=dimensiones,comentario=comentario)
        n = conn.execute('''UPDATE grupos_revision_mediciones_ole SET actual_json=?,version=version+1
             WHERE revision_id=? AND relacion=? AND version=?''',
             (_json(actual),revision,relacion,version)).rowcount
        if n!=1:
            raise ValueError('La versión de revisión ha cambiado.')
        return leer_grupo_revision_ole(conn,revision,relacion)


def proyectar_grupo_ole(grupo):
    """Planilla ordinaria solo si conserva dimensiones y cálculo por fila.

    No se convierten los ceros neutros en ausencias ni se aplana una fórmula.
    Se usa el motor real de edición y su precisión global, sin cambiarla.
    """
    from core import database as db
    from core.partidas_ops import parcial_fila,total_planilla
    from utils.formatting import fmt_doc,parse_num_opt
    if grupo['precision']!=db.get_decimales_metrado():
        raise ValueError('Precisión activa incompatible.')
    if grupo['origen']['variante_parametrica']:
        raise ValueError('Variante paramétrica no instanciada.')
    filas=[]
    for f in grupo['actual']['filas']:
        if f['marca'] or f['formula_hex']:
            raise ValueError('Marcas o fórmulas no representables en la planilla ordinaria.')
        texto=bytes.fromhex(f['comentario_hex']).decode('cp1252')
        if texto.strip()!=texto:
            raise ValueError('Comentario no representable.')
        dims=[]
        for j,x in enumerate(f['dimensiones']):
            if x is None:
                dims.append(None);continue
            v=D(x);n=float(v)
            if j and v==0:
                raise ValueError('Cero dimensional neutro no representable.')
            dec=2
            while dec<10 and round(n,dec)!=n:
                dec+=1
            if (D(str(n))!=v or parse_num_opt(fmt_doc(n,dec,moneda='Euros'),'Euros')!=n):
                raise ValueError('Dimensión no representable.')
            dims.append(n)
        fila=dict(zip(('n_elementos','largo','ancho','alto'),dims),descripcion=texto)
        if D(str(parcial_fila(fila)))!=D(f['parcial_redondeado']):
            raise ValueError('Parcial no reproducible por la edición ordinaria.')
        filas.append(fila)
    if D(str(total_planilla(filas)))!=D(grupo['actual']['total']):
        raise ValueError('Total no reproducible por la edición ordinaria.')
    return filas


def trasladar_grupo_ole(conn, revision, relacion, partida, *, version, confirmar=False):
    """Traslada a una partida seleccionada expresamente, vacía y coincidente.

    No crea capítulos, no cambia cantidades presupuestadas ni sobrescribe
    una planilla existente. Conserva el origen y la versión trasladada.
    """
    from core.partidas_ops import guardar_planilla
    if confirmar is not True:
        raise ValueError('Confirme la correspondencia relación-partida.')
    with _transaccion(conn):
        obtener_original_ole(conn,revision)
        g=leer_grupo_revision_ole(conn,revision,relacion)
        if type(version) is not int or version!=g['version']:
            raise ValueError('Versión de revisión diferente.')
        filas=proyectar_grupo_ole(g)
        p=conn.execute('''SELECT descripcion,unidad,metrado,es_titulo,es_subanalisis,metrado_redondeo
                          FROM partidas WHERE id=?''',(partida,)).fetchone()
        o=g['origen']
        if (p is None or p[3] or p[4] or p[5]!='fila' or
                p[0]!=bytes.fromhex(o['resumen_hex']).decode('cp1252') or
                p[1]!=bytes.fromhex(o['unidad_hex']).decode('cp1252') or
                D(str(p[2]))!=D(g['actual']['total'])):
            raise ValueError('Partida de destino no equivalente.')
        if any(conn.execute(f'SELECT 1 FROM {t} WHERE partida_id=?',(partida,)).fetchone()
               for t in ('metrados_detalle','acero_detalle')):
            raise ValueError('La partida ya tiene detalle.')
        if D(str(guardar_planilla(conn,partida,filas)))!=D(g['actual']['total']):
            raise ValueError('Total de destino diferente.')
        from core.partidas_ops import CAMPOS_PLANILLA,parcial_fila
        esperadas=[(n,f['descripcion'],*(f.get(k) for k in CAMPOS_PLANILLA),parcial_fila(f))
                   for n,f in enumerate(filas,1)]
        reales=[tuple(r) for r in conn.execute(
            """SELECT orden,descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial
               FROM metrados_detalle WHERE partida_id=? ORDER BY orden""",(partida,))]
        if reales!=esperadas or D(str(conn.execute(
                'SELECT metrado FROM partidas WHERE id=?',(partida,)).fetchone()[0]))!=D(g['actual']['total']):
            raise ValueError('Planilla persistida diferente.')
        conn.execute("""CREATE TABLE IF NOT EXISTS traslados_mediciones_ole (
            partida_id INTEGER PRIMARY KEY REFERENCES partidas(id) ON DELETE CASCADE,
            revision_id INTEGER NOT NULL, relacion INTEGER NOT NULL, version INTEGER NOT NULL,
            detalle_json TEXT NOT NULL)""")
        conn.execute('INSERT INTO traslados_mediciones_ole VALUES (?,?,?,?,?)',
                     (partida,revision,relacion,version,_json(g)))
        return len(filas)
