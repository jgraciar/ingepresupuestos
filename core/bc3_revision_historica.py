# SPDX-License-Identifier: GPL-3.0-or-later
"""Revisión de mediciones BC3 históricas importadas sin PZH.

La plantilla y los descompuestos originales (también los no activados)
permanecen intactos. Una huella del estado económico no editable mediante
esta modalidad evita exportar silenciosamente cambios ajenos al metrado.
"""
from contextlib import contextmanager
from decimal import Decimal as D
from types import SimpleNamespace
import hashlib
import json
import os
from pathlib import Path
import tempfile

from core import database as db
from core.bc3_exporter import ErrorExportacionBC3
from core.bc3_importer import _parsear_bc3, Bc3Error
from core.bc3_precios_declarados import leer_fuente_declarada, _precio
from core.planilla_historica_bc3 import (preparar_planillas_historicas,
    _leer_planilla_historica, guardar_ediciones_planilla_historica)
# Reutilización del reescritor puro de C, D y M, sin lectura de PZH.
from core.bc3_revision_pzh import _reescribir, _red
from core.contraste_detalle_medicion_pzh import _mediciones_bc3
from core.contraste_factor_pzh import _descomposiciones

TABLA='bc3_huella_revision_historica'


def _error(m):
    raise ErrorExportacionBC3(m)


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _filas(conn,sql,pid):
    return [dict(r) for r in conn.execute(sql,(pid,))]


def _huella_estado(conn,pid,*,normalizar_acu=None):
    """Estado económico y de presupuesto, excepto medidas protegidas.

    Se incluyen análisis auxiliares, insumos y su naturaleza, archivos de
    ACU, textos, capítulos, pie y mediciones ajenas a las planillas. No se
    incluye el sello de modificación ni las preferencias de navegación.
    """
    p=conn.execute('SELECT * FROM proyectos WHERE id=?',(pid,)).fetchone()
    if p is None:_error('Proyecto histórico inexistente.')
    proy=dict(p)
    for k in ('modificado_en','favorito','color','gantt_plegado','tema_reporte'):
        proy.pop(k,None)
    partes=_filas(conn,'SELECT * FROM partidas WHERE proyecto_id=? ORDER BY id',pid)
    nativas={r[0] for r in conn.execute('SELECT partida_id FROM planillas_historicas_bc3 WHERE proyecto_id=?',(pid,))}
    for p in partes:
        if p['id'] in nativas:p.pop('metrado')
    estado={'proyecto':proy,'partidas':partes,'planillas':sorted(nativas)}
    for t in ('pie_presupuesto','pie_rubros','gastos_generales','sub_presupuestos'):
        estado[t]=_filas(conn,f'SELECT * FROM {t} WHERE proyecto_id=? ORDER BY id',pid)
    for t in ('acu_items','acero_detalle','spec_imagenes'):
        estado[t]=_filas(conn,f'''SELECT x.* FROM {t} x JOIN partidas p ON p.id=x.partida_id
                          WHERE p.proyecto_id=? ORDER BY x.id''',pid)
    estado['otros_metrados']=_filas(conn,'''SELECT m.* FROM metrados_detalle m JOIN partidas p ON p.id=m.partida_id
        WHERE p.proyecto_id=? AND NOT EXISTS(SELECT 1 FROM planillas_historicas_bc3 n WHERE n.partida_id=m.partida_id)
        ORDER BY m.id''',pid)
    estado['recursos']=_filas(conn,'''SELECT r.* FROM recursos r WHERE EXISTS
        (SELECT 1 FROM acu_items a JOIN partidas p ON p.id=a.partida_id WHERE p.proyecto_id=? AND a.recurso_id=r.id)
        ORDER BY r.id''',pid)
    estado['archivos_acu']=_filas(conn,'''SELECT * FROM bc3_analisis_archivados WHERE proyecto_id=? ORDER BY partida_id''',pid)
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bc3_acu_historicos'").fetchone():
        traza=_filas(conn,'SELECT * FROM bc3_acu_historicos WHERE proyecto_id=? ORDER BY partida_id',pid)
        if traza:estado['traza_acu_historicos']=traza
    if normalizar_acu is not None:
        # Solo restaura los tres valores modificables a los originales
        # archivados. Todos los demás campos e identidades siguen entrando
        # en la huella registrada al importar.
        for p in estado['partidas']:
            if p['id'] in normalizar_acu['precios_partida']:
                p['precio_unitario']=normalizar_acu['precios_partida'][p['id']]
        for a in estado['acu_items']:
            if a['id'] in normalizar_acu['filas']:
                original=normalizar_acu['filas'][a['id']]
                a['cantidad']=original['cantidad'];a['precio']=original['precio']
    return _sha(json.dumps(estado,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii'))


def registrar_huella_revision_historica(conn,pid,raw):
    """Solo durante una importación contrastada, antes de confirmar la BD."""
    if leer_fuente_declarada(conn,pid)!=raw:
        _error('Fuente histórica diferente al registrar el estado.')
    conn.execute(f'''CREATE TABLE IF NOT EXISTS {TABLA} (
        proyecto_id INTEGER PRIMARY KEY REFERENCES bc3_fuentes_precios_declarados(proyecto_id) ON DELETE CASCADE,
        sha256_fuente TEXT NOT NULL, huella_estado TEXT NOT NULL,
        version INTEGER NOT NULL CHECK(version=1))''')
    conn.execute(f'INSERT INTO {TABLA} VALUES (?,?,?,1)',(pid,_sha(raw),_huella_estado(conn,pid)))


@contextmanager
def _transaccion(conn):
    conn.execute('SAVEPOINT revision_bc3_historica')
    try:
        yield
        conn.execute('RELEASE revision_bc3_historica')
    except BaseException:
        conn.execute('ROLLBACK TO revision_bc3_historica')
        conn.execute('RELEASE revision_bc3_historica')
        raise


def _modelo_historico(raw,b,grupos):
    """Reconstruye rutas y precios directamente desde el BC3 original."""
    raiz=b['raiz'].encode('cp1252')
    caps={x.encode('cp1252') for x in b['capitulos']}
    descomp=_descomposiciones(raw)
    filas=[];vistos={raiz};medidas=set()
    def recorrer(padre,ruta):
        for i,(h,f,q) in enumerate(descomp.get(padre,()),1):
            r=ruta+(i,)
            if h in caps:
                if h in vistos or f!=1 or q!=1 or not descomp.get(h):
                    _error('Capítulo no unívoco, ponderado o sin desglose.')
                vistos.add(h)
                filas.append(SimpleNamespace(ruta=r,codigo=h,padre=padre,titulo=True,precio=D(0)))
                recorrer(h,r)
            else:
                clave=(padre.decode('cp1252'),h.decode('cp1252'))
                g=grupos.get(clave)
                if g is None or clave in medidas or g['posicion']!=list(r) or f!=1:
                    _error('Medición histórica no unívoca en la jerarquía.')
                medidas.add(clave)
                _,precio=_precio(b,clave[1])
                filas.append(SimpleNamespace(ruta=r,codigo=h,padre=padre,titulo=False,precio=precio))
    recorrer(raiz,())
    if medidas!=set(grupos) or not filas:
        _error('El alcance de la jerarquía no coincide con las mediciones.')
    # Un capítulo original con más precisión monetaria requeriría una
    # conversión de dialecto incluso sin edición. No alterarlo tácitamente.
    for k in vistos:
        texto,redondeado=_precio(b,k.decode('cp1252'))
        if D(texto)!=redondeado:
            _error('Precio jerárquico no representable exactamente a dos decimales.')
    return SimpleNamespace(raiz=raiz,filas=tuple(filas))


def _leer_proyecto(conn,pid,*,normalizar_acu=None,precios_actuales=None):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(TABLA,)).fetchone():
        _error('Falta el estado de importación; reimporte el BC3 original en un proyecto nuevo.')
    h=conn.execute(f'SELECT sha256_fuente,huella_estado,version FROM {TABLA} WHERE proyecto_id=?',(pid,)).fetchone()
    if h is None or h[2]!=1:
        _error('Falta el estado de importación; reimporte el BC3 original en un proyecto nuevo.')
    if db.get_decimales_ppto()!=2:
        _error('La revisión requiere importes de dos decimales.')
    try:
        raw=leer_fuente_declarada(conn,pid)
        if _sha(raw)!=h[0] or _huella_estado(conn,pid,normalizar_acu=normalizar_acu)!=h[1]:
            _error('Cambios fuera de las mediciones (precios, ACU, estructura o pie); no se exportarán.')
        b=_parsear_bc3(raw,'fuente.bc3')
        grupos=preparar_planillas_historicas(raw,b)
        v=_modelo_historico(raw,b,grupos)
        partidas=conn.execute('SELECT * FROM partidas WHERE proyecto_id=? AND es_subanalisis=0',(pid,)).fetchall()
        por_ruta={tuple(int(k) for k in p['item'].split('.')):p for p in partidas}
        if len(por_ruta)!=len(partidas) or set(por_ruta)!={f.ruta for f in v.filas}:
            _error('Jerarquía de destino diferente de la fuente.')
        mediciones={};ids={};por_id={}
        for f in v.filas:
            p=por_ruta[f.ruta];i=p['id']
            if bool(p['es_titulo'])!=f.titulo or p['sub_presupuesto_id'] is not None:
                _error('Tipo de partida o subpresupuesto distinto de la fuente.')
            por_id[i]=f
            if f.titulo:continue
            if precios_actuales is not None and f.codigo in precios_actuales:
                f.precio=precios_actuales[f.codigo]
            if D(str(p['precio_unitario']))!=f.precio:
                _error('Precio declarado distinto de la fuente.')
            g=_leer_planilla_historica(conn,i,pid,grupos)
            clave=(f.padre,f.codigo)
            if (g['origen']['padre'].encode('cp1252'),g['origen']['hijo'].encode('cp1252'))!=clave:
                _error('Identidad del grupo de mediciones diferente.')
            filas=tuple((b'1' if x['indicador']==2 else b'',bytes.fromhex(x['comentario_hex']),
                        tuple(None if n is None else D(n) for n in x['dimensiones']))
                         for x in g['actual']['filas'])
            mediciones[clave]=(D(g['actual']['total']),filas)
            ids[clave]=i
        n=conn.execute('SELECT COUNT(*) FROM planillas_historicas_bc3 WHERE proyecto_id=?',(pid,)).fetchone()[0]
        if n!=len(ids):_error('Planillas adicionales o ausentes.')
        return v,raw,mediciones,ids,por_id
    except (Bc3Error, ValueError, ArithmeticError, KeyError) as e:
        if isinstance(e,ErrorExportacionBC3):raise
        raise ErrorExportacionBC3(f'Proyecto BC3 histórico no conciliado: {e}') from e


def _verificar_importes(conn,pid,v,mediciones,por_id,tot):
    filas,real=db.calcular_totales(pid,conn=conn)
    if (_red(D(str(real['cd'])))!=tot[v.raiz]
        or _red(D(str(real['total'])))!=tot[v.raiz]
        or {r['partida']['id'] for r in filas}!=set(por_id)):
        _error('PEM, pie o jerarquía persistida distinta de la revisión.')
    for r in filas:
        f=por_id[r['partida']['id']]
        esperado=tot[f.codigo] if f.titulo else _red(mediciones[f.padre,f.codigo][0]*f.precio)
        if _red(D(str(r['total'])))!=esperado:
            _error('Importe de partida o capítulo distinto de la revisión.')


def generar_revision_bc3_historica(conn,pid):
    """Lectura consistente; no modifica ni el proyecto ni la fuente."""
    with _transaccion(conn):
        v,raw,mediciones,_,por_id=_leer_proyecto(conn,pid)
        datos,tot=_reescribir(v,raw,mediciones)
        _verificar_importes(conn,pid,v,mediciones,por_id,tot)
        # Comprobar también que el nuevo archivo conserva el dialecto y
        # puede ser leído autónomamente por el importador protegido.
        preparar_planillas_historicas(datos,_parsear_bc3(datos,'revision.bc3'))
        return datos


def exportar_revision_bc3_historica(conn,pid,destino,*,confirmar=False):
    if confirmar is not True:_error('Confirme la exportación de la revisión histórica.')
    destino=Path(destino)
    if os.path.lexists(destino):_error('La salida ya existe; no se sobrescribirá.')
    datos=generar_revision_bc3_historica(conn,pid)
    fd,tmp=tempfile.mkstemp(prefix='.revision-bc3-',dir=destino.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(datos);f.flush();os.fsync(f.fileno())
        os.link(tmp,destino)
    finally:
        os.unlink(tmp)
    return {'sha256':_sha(datos),'bytes':len(datos)}


def aplicar_revision_bc3_historica(conn,pid,datos,*,sha256_actual,confirmar=False):
    """Aplica en sitio revisiones de la misma fuente; mantiene IDs y versiones."""
    if confirmar is not True:_error('Confirme la reimportación de la revisión histórica.')
    if not isinstance(datos,bytes) or not datos or len(datos)>256*1024*1024:
        _error('Revisión BC3 fuera de alcance.')
    with _transaccion(conn):
        v,raw,actual,ids,por_id=_leer_proyecto(conn,pid)
        previa,tot=_reescribir(v,raw,actual)
        _verificar_importes(conn,pid,v,actual,por_id,tot)
        if _sha(previa)!=sha256_actual:
            _error('La revisión actual ha cambiado; vuelva a leer su huella.')
        nueva=_mediciones_bc3(datos)
        reconstruida,_=_reescribir(v,raw,nueva)
        if reconstruida!=datos:
            _error('Revisión ajena o cambios fuera de las mediciones.')
        modificadas=0;filas_modificadas=0
        grupos=preparar_planillas_historicas(raw,_parsear_bc3(raw,'fuente.bc3'))
        for clave,(q,ls) in nueva.items():
            if (q,ls)==actual[clave]:continue
            i=ids[clave];g=_leer_planilla_historica(conn,i,pid,grupos)
            edits=[]
            for f,antes,despues in zip(g['actual']['filas'],actual[clave][1],ls):
                if antes!=despues:
                    edits.append({'identificador':f['identificador'],
                                  'comentario':despues[1].decode('cp1252'),
                                  'dimensiones':[None if x is None else str(x) for x in despues[2]]})
            if not edits:_error('Cambio de cantidad sin líneas correspondientes.')
            res=guardar_ediciones_planilla_historica(conn,i,edits,version=g['version'])
            if D(res['actual']['total'])!=q or res['ids']!=g['ids']:
                _error('La revisión cambia identidades o importes de medición.')
            modificadas+=1;filas_modificadas+=len(edits)
        if generar_revision_bc3_historica(conn,pid)!=datos:
            _error('La reexportación difiere de la revisión.')
        return {'planillas_modificadas':modificadas,'filas_modificadas':filas_modificadas,'sha256':_sha(datos)}
