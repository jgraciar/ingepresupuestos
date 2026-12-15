# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación transaccional de un grupo de proyectos e históricos.

El llamante selecciona explícitamente el propietario histórico en el archivo
y aporta la sesión autenticada receptora. No se copian cuentas de origen.
El archivo externo es una fuente de datos, no prueba de autenticidad.
"""
import hashlib
import json
from pathlib import Path

from core.database import get_db
from core import comparar_presupuestos as C
from core.ingepresupuestos_db_importer import _do_import, _tabla_existe
from core.intercambio_configuracion import comprobar_precision
from core.intercambio_historicos import preparar_comparacion, preparar_escenario


def _insertar(conn, tabla, fila):
    cols = list(fila)
    return conn.execute(
        f"INSERT INTO {tabla} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
        tuple(fila[c] for c in cols)).lastrowid


_PROCEDENCIA = 'procedencia_intercambio_historico'
_ANTECEDENTES = 'procedencia_intercambio_antecedentes'
_MAX_SALTOS = 64
_CAMPOS_PROCEDENCIA = ('id_origen','huella_archivo','documento_original',
                       'huella_original','huella_adaptada')


def _crear_procedencia(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS procedencia_intercambio_historico (
        clase TEXT NOT NULL CHECK(clase IN ('comparacion','escenario')),
        id_destino INTEGER NOT NULL,
        id_origen INTEGER NOT NULL,
        huella_archivo TEXT NOT NULL,
        documento_original TEXT NOT NULL,
        huella_original TEXT NOT NULL,
        huella_adaptada TEXT NOT NULL,
        PRIMARY KEY(clase,id_destino))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS procedencia_intercambio_antecedentes (
        clase TEXT NOT NULL CHECK(clase IN ('comparacion','escenario')),
        id_destino INTEGER NOT NULL,
        orden INTEGER NOT NULL CHECK(orden>=1),
        id_origen INTEGER NOT NULL,
        huella_archivo TEXT NOT NULL,
        documento_original TEXT NOT NULL,
        huella_original TEXT NOT NULL,
        huella_adaptada TEXT NOT NULL,
        PRIMARY KEY(clase,id_destino,orden))""")


def _cadena(conn, esquema, clase, fila):
    """Valida la continuidad de huellas y devuelve los saltos anteriores.

    No acredita la identidad del autor ni sustituye una firma electrónica.
    Los identificadores de origen son locales a cada salto.
    """
    anteriores = []
    if _tabla_existe(conn,esquema,_ANTECEDENTES):
        anteriores = [dict(r) for r in conn.execute(
            f"SELECT * FROM {esquema}.{_ANTECEDENTES} WHERE clase=? AND id_destino=? ORDER BY orden LIMIT ?",
            (clase,fila['id'],_MAX_SALTOS+1))]
        if [r['orden'] for r in anteriores] != list(range(1,len(anteriores)+1)):
            raise C.ComparacionInvalida("Orden de procedencia incorrecto")
    ultimo = None
    if _tabla_existe(conn,esquema,_PROCEDENCIA):
        ultimo = conn.execute(
            f"SELECT * FROM {esquema}.{_PROCEDENCIA} WHERE clase=? AND id_destino=?",
            (clase,fila['id'])).fetchone()
    if anteriores and ultimo is None:
        raise C.ComparacionInvalida("Cadena de procedencia incompleta")
    cadena = anteriores + ([dict(ultimo)] if ultimo is not None else [])
    if len(cadena)>_MAX_SALTOS:
        raise C.ComparacionInvalida("Cadena de procedencia demasiado extensa")
    anterior = None
    try:
        for salto in cadena:
            for k in ('huella_archivo','huella_original','huella_adaptada'):
                h = salto[k]
                if not isinstance(h,str) or len(h)!=64 or any(c not in '0123456789abcdef' for c in h):
                    raise ValueError()
            texto = salto['documento_original']
            if len(texto.encode('utf-8'))>64*1024*1024:
                raise ValueError()
            original = json.loads(texto)
            if (original['id']!=salto['id_origen'] or original['huella']!=salto['huella_original']
                    or hashlib.sha256(original['contenido'].encode('utf-8')).hexdigest()!=salto['huella_original']):
                raise ValueError()
            if anterior is not None and anterior!=salto['huella_original']:
                raise ValueError()
            anterior = salto['huella_adaptada']
        if anterior is not None and anterior!=fila['huella']:
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError) as e:
        raise C.ComparacionInvalida("Cadena de procedencia dañada") from e
    return cadena


def _guardar_antecedentes(conn,clase,nuevo,cadena):
    for orden,salto in enumerate(cadena,1):
        _insertar(conn,_ANTECEDENTES,dict(clase=clase,id_destino=nuevo,orden=orden,
                  **{k:salto[k] for k in _CAMPOS_PROCEDENCIA}))


def _copiar_procedencia(src,dst,clase,fila):
    cadena = _cadena(src,'main',clase,fila)
    if cadena:
        _crear_procedencia(dst)
        _guardar_antecedentes(dst,clase,fila['id'],cadena[:-1])
        _insertar(dst,_PROCEDENCIA,dict(clase=clase,id_destino=fila['id'],
                  **{k:cadena[-1][k] for k in _CAMPOS_PROCEDENCIA}))


def _procedencia(conn, clase, nuevo, preparado, huella_archivo):
    cadena = _cadena(conn,'src',clase,preparado['original'])
    if len(cadena)>=_MAX_SALTOS:
        raise C.ComparacionInvalida("Cadena de procedencia demasiado extensa")
    _guardar_antecedentes(conn,clase,nuevo,cadena)
    original = preparado['original']
    conn.execute(
        "INSERT INTO procedencia_intercambio_historico "
        "(clase,id_destino,id_origen,huella_archivo,documento_original,huella_original,huella_adaptada) "
        "VALUES (?,?,?,?,?,?,?)",
        (clase,nuevo,original['id'],huella_archivo,
         json.dumps(original,ensure_ascii=False,sort_keys=True,separators=(',',':')),
         original['huella'],preparado['adaptado']['huella']))


def _leer_marcador(conn, esquema):
    if not _tabla_existe(conn,esquema,'intercambio_grupo'):
        return None
    filas=conn.execute(f"SELECT version,propietario_origen FROM {esquema}.intercambio_grupo").fetchall()
    if (len(filas)!=1 or filas[0][0]!=1 or type(filas[0][1]) is not int
            or filas[0][1]<=0):
        raise C.ComparacionInvalida("Formato de grupo de intercambio no admitido")
    return filas[0][1]


def leer_grupo_db(filepath):
    """Identifica un paquete de grupo sin escribir en él ni cargar credenciales."""
    import sqlite3
    archivo=Path(filepath).resolve(strict=True)
    conn=sqlite3.connect(archivo.as_uri()+'?mode=ro',uri=True)
    try:
        propietario=_leer_marcador(conn,'main')
        if propietario is None:
            return None
        proyectos=conn.execute("SELECT id,nombre FROM proyectos ORDER BY id").fetchall()
        if not proyectos:
            raise C.ComparacionInvalida("El grupo no contiene proyectos")
        return {
            'propietario_origen': propietario,
            'proyectos': tuple((r[0],r[1]) for r in proyectos),
            'comparaciones': conn.execute("SELECT COUNT(*) FROM comparaciones_archivadas WHERE propietario_id=?",(propietario,)).fetchone()[0],
            'escenarios': conn.execute("SELECT COUNT(*) FROM escenarios_financieros WHERE propietario_id=?",(propietario,)).fetchone()[0],
        }
    finally:
        conn.close()


def importar_grupo_db(filepath, proyectos, propietario_origen, usuario):
    """Importa los proyectos elegidos y los históricos propios del propietario indicado.

    Si falta un proyecto de una comparación seleccionada, se revierte todo.
    La procedencia se conserva en una tabla separada de las filas adaptadas.
    """
    C._usuario_archivo(usuario, escritura=True)
    ids = tuple(proyectos)
    if not ids or any(type(p) is not int or p <= 0 for p in ids) or len(set(ids)) != len(ids):
        raise ValueError("Selección de proyectos inválida")
    if type(propietario_origen) is not int or propietario_origen <= 0:
        raise ValueError("Debe seleccionar el propietario histórico de origen")
    archivo = Path(filepath).resolve(strict=True)
    if not archivo.is_file():
        raise ValueError("El origen no es un archivo")
    with archivo.open('rb') as f:
        huella_archivo = hashlib.file_digest(f,'sha256').hexdigest()
    conn = get_db(uri=True)
    try:
        # El modo de solo lectura evita escribir en el paquete recibido.
        conn.execute("ATTACH DATABASE ? AS src", (archivo.as_uri()+'?mode=ro',))
        conn.execute("BEGIN")
        try:
            receptor = conn.execute(
                "SELECT rol,activo FROM usuarios WHERE id=?", (usuario.id,)).fetchone()
            if receptor is None or not receptor['activo'] or receptor['rol'] == 'invitado':
                raise C.ComparacionInvalida("El propietario receptor no está autorizado")
            comprobar_precision(conn)
            marcador = _leer_marcador(conn,'src')
            if marcador is not None:
                if marcador != propietario_origen:
                    raise C.ComparacionInvalida("Propietario de origen discordante con el paquete")
                if set(ids) != {r[0] for r in conn.execute("SELECT id FROM src.proyectos")}:
                    raise C.ComparacionInvalida("Debe importar todos los proyectos del paquete")
            _crear_procedencia(conn)
            mapa = {p:_do_import(conn,p,usuario_dst=usuario.id) for p in ids}
            C._autorizar_proyectos_archivo(conn,usuario,mapa.values())
            comparaciones = {}
            if _tabla_existe(conn,'src','comparaciones_archivadas'):
                for fila in conn.execute(
                    "SELECT * FROM src.comparaciones_archivadas WHERE propietario_id=? ORDER BY id",
                    (propietario_origen,)).fetchall():
                    if fila['proyecto_base_id'] not in mapa:
                        continue
                    preparado = preparar_comparacion(fila,mapa,usuario.id)
                    nuevo = _insertar(conn,'comparaciones_archivadas',preparado['adaptado'])
                    _procedencia(conn,'comparacion',nuevo,preparado,huella_archivo)
                    comparaciones[fila['id']] = (nuevo,fila['proyecto_base_id'],preparado['proyectos_oferta'])
            escenarios = {}
            if _tabla_existe(conn,'src','escenarios_financieros'):
                for fila in conn.execute(
                    "SELECT * FROM src.escenarios_financieros WHERE propietario_id=? ORDER BY id",
                    (propietario_origen,)).fetchall():
                    if fila['proyecto_id'] not in mapa:
                        continue
                    preparado = preparar_escenario(fila,mapa,usuario.id,comparaciones)
                    nuevo = _insertar(conn,'escenarios_financieros',preparado['adaptado'])
                    _procedencia(conn,'escenario',nuevo,preparado,huella_archivo)
                    escenarios[fila['id']] = nuevo
            with archivo.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest() != huella_archivo:
                    raise ValueError("El archivo de origen cambió durante la importación")
            conn.commit()
            return {'proyectos':mapa,
                    'comparaciones':{k:v[0] for k,v in comparaciones.items()},
                    'escenarios':escenarios}
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.execute("DETACH DATABASE src")
    finally:
        conn.close()


def exportar_grupo_db(proyectos, dest_path, usuario):
    """Exporta solo proyectos autorizados y los históricos propios de la sesión.

    Las referencias de origen y las huellas permanecen intactas. Si un
    comparativo requiere otro proyecto, se rechaza la selección incompleta.
    """
    from core import archivo_financiero as F
    from core.exporter import _exportar_db_atomico, _exportar_proyectos_db_temporal
    C._usuario_archivo(usuario, escritura=True)
    ids = tuple(proyectos)
    if not ids or any(type(p) is not int or p <= 0 for p in ids) or len(set(ids)) != len(ids):
        raise ValueError("Selección de proyectos inválida")
    mapa = dict.fromkeys(ids)
    mapa = {p:p for p in mapa}
    comparaciones = {}
    filas_c = []
    filas_f = []

    def preparar(conn):
        cuenta = conn.execute("SELECT rol,activo FROM usuarios WHERE id=?",(usuario.id,)).fetchone()
        if cuenta is None or not cuenta['activo'] or cuenta['rol']=='invitado':
            raise C.ComparacionInvalida("La cuenta exportadora no está autorizada")
        C._autorizar_proyectos_archivo(conn,usuario,ids)
        for fila in conn.execute(
                "SELECT * FROM comparaciones_archivadas WHERE propietario_id=? ORDER BY id",
                (usuario.id,)).fetchall():
            if fila['proyecto_base_id'] not in mapa:
                continue
            C._leer_archivo_comparacion(conn,fila,usuario)
            p = preparar_comparacion(fila,mapa,usuario.id)
            comparaciones[fila['id']] = (fila['id'],fila['proyecto_base_id'],p['proyectos_oferta'])
            filas_c.append(dict(fila))
        for fila in conn.execute(
                "SELECT * FROM escenarios_financieros WHERE propietario_id=? ORDER BY id",
                (usuario.id,)).fetchall():
            if fila['proyecto_id'] not in mapa:
                continue
            F._autorizar_fila(conn,fila,usuario)
            preparar_escenario(fila,mapa,usuario.id,comparaciones)
            filas_f.append(dict(fila))

    def finalizar(src,dst):
        for fila in filas_c:
            _insertar(dst,'comparaciones_archivadas',fila)
            _copiar_procedencia(src,dst,'comparacion',fila)
        for fila in filas_f:
            _insertar(dst,'escenarios_financieros',fila)
            _copiar_procedencia(src,dst,'escenario',fila)
        # Una huella identifica contenido, no acredita al propietario.
        dst.execute("CREATE TABLE intercambio_grupo (version INTEGER NOT NULL, propietario_origen INTEGER NOT NULL)")
        dst.execute("INSERT INTO intercambio_grupo VALUES (1,?)",(usuario.id,))

    return _exportar_db_atomico(dest_path,lambda temporal:
        _exportar_proyectos_db_temporal(ids,temporal,preparar,finalizar))
