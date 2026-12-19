# SPDX-License-Identifier: GPL-3.0-or-later
"""Archivo transaccional de instantáneas y auditorías IC en SQLite.

Cada instantánea mantiene los registros binarios completos y la auditoría
exacta, sin proyectar automáticamente a partidas operativas. Las huellas
detectan alteraciones de almacenamiento, no autentican al proveedor.
"""
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import fields, is_dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
import hashlib
import json
import math
import struct
import uuid
import zlib

from core.auditoria_obra_nativa import auditar_estado_nativo
from core.certificacion_nativa_v6 import exigir, VarianteNoContrastada
from core.lectura_dbz import leer_dbz, _registros

_VERSION=1
_MAX=256*1024*1024
_MAX_JSON=256*1024*1024
_DDL=(
    """CREATE TABLE IF NOT EXISTS nativa_ic_blobs (
       huella TEXT PRIMARY KEY NOT NULL CHECK(length(huella)=64),
       contenido BLOB NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS nativa_ic_instantaneas (
       id INTEGER PRIMARY KEY,
       identidad TEXT UNIQUE NOT NULL CHECK(length(identidad)=64),
       version INTEGER NOT NULL,
       origen TEXT NOT NULL,
       revision INTEGER,
       tipo_fuente TEXT NOT NULL CHECK(tipo_fuente IN ('registros','componentes','dbz')),
       decimales INTEGER NOT NULL CHECK(decimales BETWEEN 0 AND 6),
       huella_registros TEXT NOT NULL,
       numero_registros INTEGER NOT NULL CHECK(numero_registros>0),
       metadatos BLOB NOT NULL,
       contraste_bc3 BLOB NOT NULL,
       huella_bc3 TEXT NOT NULL,
       auditoria BLOB NOT NULL,
       huella_auditoria TEXT NOT NULL,
       estado_presupuesto TEXT NOT NULL,
       estado_catalogo TEXT NOT NULL,
       estado_certificaciones TEXT NOT NULL,
       importacion_autorizada INTEGER NOT NULL DEFAULT 0 CHECK(importacion_autorizada=0))""",
    """CREATE TABLE IF NOT EXISTS nativa_ic_registros (
       instantanea_id INTEGER NOT NULL REFERENCES nativa_ic_instantaneas(id) ON DELETE CASCADE,
       clave BLOB NOT NULL,
       primario TEXT NOT NULL REFERENCES nativa_ic_blobs(huella),
       secundario TEXT NOT NULL REFERENCES nativa_ic_blobs(huella),
       PRIMARY KEY(instantanea_id,clave))""",
    """CREATE TABLE IF NOT EXISTS nativa_ic_fuentes (
       instantanea_id INTEGER NOT NULL REFERENCES nativa_ic_instantaneas(id) ON DELETE CASCADE,
       clase TEXT NOT NULL CHECK(clase IN ('idx','dat','dbd','dbz')),
       huella TEXT NOT NULL REFERENCES nativa_ic_blobs(huella),
       PRIMARY KEY(instantanea_id,clase))""",
)


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _json(obj):
    return json.dumps(obj,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')


def _codificar(x):
    # Etiquetas explícitas para no colisionar dicts, bytes, Decimal, listas
    # y tuplas. No serializa clases ejecutables ni usa pickle.
    if x is None or type(x) in (str,int,bool):return x
    if isinstance(x,float):
        exigir(math.isfinite(x),'Valor no finito en persistencia IC.')
        return ['float',repr(x)]
    if isinstance(x,Decimal):
        exigir(x.is_finite(),'Decimal no finito en persistencia IC.')
        return ['decimal',str(x)]
    if isinstance(x,(bytes,bytearray,memoryview)):return ['bytes',bytes(x).hex()]
    if isinstance(x,date):return ['fecha',x.isoformat()]
    if is_dataclass(x):
        return ['registro',type(x).__name__,[[f.name,_codificar(getattr(x,f.name))] for f in fields(x)]]
    if isinstance(x,Mapping):
        elementos=[(_codificar(k),_codificar(v)) for k,v in x.items()]
        elementos.sort(key=lambda kv:_json(kv[0]))
        return ['mapa',elementos]
    if isinstance(x,(set,frozenset)):
        return ['conjunto',sorted((_codificar(i) for i in x),key=_json)]
    if isinstance(x,(list,tuple)):
        return ['tupla' if isinstance(x,tuple) else 'lista',[_codificar(i) for i in x]]
    raise VarianteNoContrastada('Tipo de dato no contrastado en persistencia IC.')


def _serializar(x):
    b=_json(_codificar(x))
    exigir(len(b)<=_MAX_JSON,'Auditoría o contraste IC demasiado grande.')
    return b


def _decodificar(x):
    """Solo para datos de entrada BC3/metadatos; no instancia clases."""
    if x is None or type(x) in (str,int,bool):return x
    exigir(isinstance(x,list) and len(x)==2,'Dato persistido IC no contrastado.')
    tipo,v=x
    if tipo=='bytes':return bytes.fromhex(v)
    if tipo=='decimal':
        d=Decimal(v);exigir(d.is_finite(),'Decimal persistido no finito.');return d
    if tipo=='float':
        f=float(v);exigir(math.isfinite(f),'Float persistido no finito.');return f
    if tipo=='fecha':return date.fromisoformat(v)
    if tipo=='mapa':
        res={_decodificar(k):_decodificar(y) for k,y in v}
        exigir(len(res)==len(v),'Claves repetidas en mapa persistido IC.')
        return res
    if tipo in ('lista','tupla','conjunto'):
        vals=[_decodificar(i) for i in v]
        return vals if tipo=='lista' else tuple(vals) if tipo=='tupla' else set(vals)
    raise VarianteNoContrastada('Etiqueta de dato persistido IC desconocida.')


def _leer_json(b):
    try:return _decodificar(json.loads(b))
    except (ValueError,TypeError,ArithmeticError,RecursionError) as exc:
        raise VarianteNoContrastada('Dato JSON persistido IC inválido.') from exc


def _descomprimir(b):
    try:
        o=zlib.decompressobj();raw=o.decompress(b,_MAX_JSON+1)
        exigir(len(raw)<=_MAX_JSON and o.eof and not o.unconsumed_tail and not o.unused_data,
               'Auditoría comprimida IC truncada, concatenada o excesiva.')
        return raw
    except zlib.error as exc:
        raise VarianteNoContrastada('Auditoría comprimida IC inválida.') from exc


def _huella_registros(registros):
    h=hashlib.sha256(b'IC-REGISTROS-v1\0')
    h.update(struct.pack('<I',len(registros)))
    for k,(a,b) in sorted(registros.items()):
        h.update(struct.pack('<I',len(k)));h.update(k)
        h.update(hashlib.sha256(a).digest());h.update(hashlib.sha256(b).digest())
    return h.hexdigest()


def _normalizar(registros):
    exigir(isinstance(registros,Mapping) and 0<len(registros)<=1000000,
           'Inventario de registros IC inválido.')
    r={};total=0
    for k,par in registros.items():
        exigir(isinstance(k,bytes) and 0<len(k)<=4096 and
               isinstance(par,(tuple,list)) and len(par)==2 and
               all(isinstance(x,(bytes,bytearray,memoryview)) for x in par),
               'Clave o par de registros IC inválido.')
        a,b=(bytes(x) for x in par)
        total+=len(k)+len(a)+len(b)
        exigir(total<=_MAX,'Instantánea de registros IC demasiado grande.')
        r[k]=(a,b)
    # Orden determinista para que una relectura por clave produzca la
    # misma auditoría incluso si el mapa de entrada tenía otro orden.
    return dict(sorted(r.items()))


def _identidad(origen,revision,tipo,decimales,huella,meta,contraste,fuentes):
    return _sha(_json([_VERSION,origen,revision,tipo,decimales,huella,
                       _sha(meta),_sha(contraste),sorted(fuentes.items())]))


def crear_tablas_nativas_ic(conn):
    """DDL idempotente; evita executescript y su commit implícito."""
    conn.execute('PRAGMA foreign_keys=ON')
    exigir(conn.execute('PRAGMA foreign_keys').fetchone()[0]==1,
           'Persistencia IC requiere claves foráneas activas.')
    for ddl in _DDL:conn.execute(ddl)


@contextmanager
def _transaccion(conn):
    # El SAVEPOINT no confirma una transacción del llamador. Si la
    # conexión no tenía transacción, RELEASE confirma solo esta operación.
    conn.execute('PRAGMA foreign_keys=ON')
    exigir(conn.execute('PRAGMA foreign_keys').fetchone()[0]==1,
           'Persistencia IC requiere claves foráneas activas.')
    sp='nativa_ic_'+uuid.uuid4().hex
    conn.execute('SAVEPOINT '+sp)
    try:yield
    except BaseException:
        conn.execute('ROLLBACK TO '+sp)
        conn.execute('RELEASE '+sp)
        raise
    else:conn.execute('RELEASE '+sp)


def _blob(conn,b):
    h=_sha(b)
    c=conn.execute('INSERT OR IGNORE INTO nativa_ic_blobs VALUES (?,?)',(h,b))
    if not c.rowcount:
        v=conn.execute('SELECT contenido FROM nativa_ic_blobs WHERE huella=?',(h,)).fetchone()
        exigir(v is not None and v[0]==b,'Blob IC con huella incoherente.')
    return h


def _guardar(conn,registros,*,origen,revision,tipo,decimales,bc3,metadatos,fuentes):
    exigir(isinstance(origen,str) and bool(origen.strip()) and len(origen)<=4096,
           'Origen de instantánea IC inválido.')
    exigir(revision is None or type(revision) is int and revision>=0,
           'Número de revisión IC inválido.')
    exigir(type(decimales) is int and 0<=decimales<=6,'Precisión IC inválida.')
    r=_normalizar(registros);h=_huella_registros(r)
    meta=_serializar(metadatos);contraste=_serializar(bc3)
    fuentes_h={k:_sha(v) for k,v in fuentes.items()}
    ident=_identidad(origen,revision,tipo,decimales,h,meta,contraste,fuentes_h)
    existente=conn.execute('SELECT id FROM nativa_ic_instantaneas WHERE identidad=?',(ident,)).fetchone()
    if existente:
        # No reemplazar auditorías de una instantánea ya archivada.
        anterior=_leer(conn,existente[0],verificar_fuentes=True)
        exigir(anterior['registros']==r,'Instantánea IC duplicada incoherente.')
        return existente[0]
    a=auditar_estado_nativo(r,decimales=decimales,bc3=bc3)
    aud=_serializar(a)
    for k,v in fuentes.items():
        exigir(_blob(conn,v)==fuentes_h[k],'Huella de fuente IC incoherente.')
    iid=conn.execute("""INSERT INTO nativa_ic_instantaneas
        (identidad,version,origen,revision,tipo_fuente,decimales,huella_registros,
         numero_registros,metadatos,contraste_bc3,huella_bc3,auditoria,huella_auditoria,
         estado_presupuesto,estado_catalogo,estado_certificaciones)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (ident,_VERSION,origen,revision,tipo,decimales,h,len(r),meta,contraste,
         _sha(contraste),zlib.compress(aud,6),_sha(aud),a['presupuesto']['estado'],
         a['catalogo']['estado'],a['certificaciones']['estado'])).lastrowid
    for k,(p,s) in r.items():
        conn.execute('INSERT INTO nativa_ic_registros VALUES (?,?,?,?)',(iid,k,_blob(conn,p),_blob(conn,s)))
    conn.executemany('INSERT INTO nativa_ic_fuentes VALUES (?,?,?)',
                     [(iid,k,v) for k,v in fuentes_h.items()])
    return iid


def archivar_estado_nativo(conn,registros,*,origen,decimales,revision=None,bc3=None):
    """Archiva incluso estados parciales; no crea ni modifica proyectos."""
    with _transaccion(conn):
        crear_tablas_nativas_ic(conn)
        return _guardar(conn,registros,origen=origen,revision=revision,tipo='registros',
                        decimales=decimales,bc3=bc3,metadatos={},fuentes={})


def archivar_componentes_nativos(conn,idx,dat,*,origen,decimales,dbd=None,bc3=None):
    """Guarda el par completo y opcionalmente el DBD acompañante, sin mutarlo."""
    r,reserva=_registros(idx,dat)
    fuentes={'idx':idx,'dat':dat}
    if dbd is not None:
        exigir(isinstance(dbd,bytes) and len(dbd)<=_MAX,'Acompañante DBD inválido.')
        fuentes['dbd']=dbd
    with _transaccion(conn):
        crear_tablas_nativas_ic(conn)
        return _guardar(conn,r,origen=origen,revision=None,tipo='componentes',decimales=decimales,
                        bc3=bc3,metadatos={'reservas_externas':reserva},fuentes=fuentes)


def archivar_revisiones_nativas(conn,dbz,*,origen,decimales):
    """Una transacción para todas las revisiones; el DBZ exacto se guarda una vez."""
    lectura=leer_dbz(dbz);ids=[]
    with _transaccion(conn):
        crear_tablas_nativas_ic(conn)
        for v in lectura.revisiones:
            meta={'descripcion':v.descripcion,'marca_temporal':v.marca_temporal,
                  'valor':v.valor,'indicador':v.indicador,'identificador_version':v.identificador_version,
                  'metadatos_rvq':v.metadatos,'reservas_externas':v.reservas_externas}
            ids.append(_guardar(conn,v.registros,origen=origen,revision=v.indice,tipo='dbz',
                                decimales=decimales,bc3=None,metadatos=meta,fuentes={'dbz':dbz}))
    return tuple(ids)


def _leer(conn,iid,*,verificar_fuentes,esquema='main'):
    exigir(esquema in ('main','src'),'Esquema de procedencia IC inválido.')
    e=conn.execute(f"""SELECT identidad,version,origen,revision,tipo_fuente,decimales,
        huella_registros,numero_registros,metadatos,contraste_bc3,huella_bc3,auditoria,
        huella_auditoria,estado_presupuesto,estado_catalogo,estado_certificaciones,
        importacion_autorizada FROM {esquema}.nativa_ic_instantaneas WHERE id=?""",(iid,)).fetchone()
    exigir(e is not None,'Instantánea IC archivada no existe.')
    (ident,version,origen,revision,tipo,decimales,h,n,meta,contraste,hbc,aud,ha,ep,ec,es,aut)=e
    exigir(version==_VERSION and not aut,'Versión o autorización de archivo IC inválida.')
    exigir(_sha(contraste)==hbc,'Contraste BC3 archivado alterado.')
    raw_aud=_descomprimir(aud);exigir(_sha(raw_aud)==ha,'Auditoría IC archivada alterada.')
    r={}
    for k,hp,hs,p,s in conn.execute(f"""SELECT r.clave,r.primario,r.secundario,a.contenido,b.contenido
           FROM {esquema}.nativa_ic_registros r
           LEFT JOIN {esquema}.nativa_ic_blobs a ON a.huella=r.primario
           LEFT JOIN {esquema}.nativa_ic_blobs b ON b.huella=r.secundario
           WHERE r.instantanea_id=? ORDER BY r.clave""",(iid,)):
        exigir(isinstance(p,bytes) and isinstance(s,bytes) and _sha(p)==hp and _sha(s)==hs,
               'Registro IC archivado incompleto o alterado.')
        r[k]=(p,s)
    r=_normalizar(r)
    exigir(len(r)==n and _huella_registros(r)==h,'Manifiesto de registros IC alterado.')
    fuentes_h=dict(conn.execute(f'SELECT clase,huella FROM {esquema}.nativa_ic_fuentes WHERE instantanea_id=?',(iid,)).fetchall())
    esperado={'registros':set(),'componentes':{'idx','dat'},'dbz':{'dbz'}}[tipo]
    exigir(set(fuentes_h)==esperado or tipo=='componentes' and set(fuentes_h)==esperado|{'dbd'},
           'Manifiesto de fuentes IC incoherente.')
    exigir(_identidad(origen,revision,tipo,decimales,h,meta,contraste,fuentes_h)==ident,
           'Identidad de instantánea IC alterada.')
    fuentes={}
    if verificar_fuentes:
        for k,fh in fuentes_h.items():
            b=conn.execute(f'SELECT contenido FROM {esquema}.nativa_ic_blobs WHERE huella=?',(fh,)).fetchone()
            exigir(b is not None and isinstance(b[0],bytes) and _sha(b[0])==fh,
                   'Fuente original archivada incompleta o alterada.')
            fuentes[k]=b[0]
    return {'id':iid,'origen':origen,'revision':revision,'tipo_fuente':tipo,
            'decimales':decimales,'huella_registros':h,'registros':r,'metadatos':_leer_json(meta),
            'bc3':_leer_json(contraste),'auditoria_serializada':raw_aud,'huella_auditoria':ha,
            'huellas_fuentes':fuentes_h,'fuentes':fuentes,
            'estados_guardados':(ep,ec,es),'importacion_autorizada':False}


def releer_estado_nativo(conn,iid,*,incluir_fuentes=True,esquema='main'):
    """Verifica el archivo, reconstruye la auditoría desde los bytes y compara."""
    x=_leer(conn,iid,verificar_fuentes=incluir_fuentes,esquema=esquema)
    a=auditar_estado_nativo(x['registros'],decimales=x['decimales'],bc3=x['bc3'])
    x['auditoria']=a
    x['coincide_auditoria_archivada']=(_serializar(a)==x['auditoria_serializada'] and
       x['estados_guardados']==(a['presupuesto']['estado'],a['catalogo']['estado'],a['certificaciones']['estado']))
    return x

def _leer_archivo(ruta):
    with ruta.open('rb') as f:b=f.read(_MAX+1)
    exigir(len(b)<=_MAX,'Archivo nativo IC demasiado grande.')
    return b


def archivar_archivo_nativo(conn,ruta,*,decimales,bc3=None):
    """Entrada desde archivo: DBZ o triplete DBD/IDX/DAT de basename único."""
    p=Path(ruta).resolve(strict=True)
    exigir(p.is_file(),'Se requiere un archivo nativo IC.')
    ext=p.suffix.lower()
    if ext=='.dbz':
        exigir(bc3 is None,'No se asigna un BC3 único a todas las revisiones DBZ.')
        return archivar_revisiones_nativas(conn,_leer_archivo(p),origen=str(p),decimales=decimales)
    exigir(ext in ('.dbd','.idx','.dat'),'Extensión nativa IC no contrastada.')
    # No resolver rutas de archivos desde contenido nativo. Solo hermanos
    # de mismo nombre base, sin elecciones ambiguas de mayúsculas.
    encontrados={}
    for f in p.parent.iterdir():
        if f.stem.casefold()!=p.stem.casefold() or f.suffix.lower() not in ('.dbd','.idx','.dat'):
            continue
        tipo=f.suffix.lower()
        exigir(f.is_file() and tipo not in encontrados,'Triplete nativo IC ambiguo.')
        encontrados[tipo]=f
    exigir('.idx' in encontrados and '.dat' in encontrados,'Falta el IDX o DAT del presupuesto.')
    d=encontrados.get('.dbd')
    return (archivar_componentes_nativos(conn,_leer_archivo(encontrados['.idx']),
            _leer_archivo(encontrados['.dat']),origen=str(d or encontrados['.idx']),
            decimales=decimales,dbd=_leer_archivo(d) if d is not None else None,bc3=bc3),)


def archivar_archivo_nativo_en_aplicacion(ruta,*,decimales,bc3=None):
    """Entrada de aplicación: usa la base de datos configurada de la app.

    Todavía no crea partidas ni concede permisos para importar una obra;
    debe invocarse expresamente dentro del flujo de importación.
    """
    from core.database import get_db
    conn=get_db()
    try:
        with conn:
            return archivar_archivo_nativo(conn,ruta,decimales=decimales,bc3=bc3)
    finally:conn.close()
