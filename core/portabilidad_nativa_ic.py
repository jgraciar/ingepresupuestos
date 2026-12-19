# SPDX-License-Identifier: GPL-3.0-or-later
"""Traslado restringido de procedencia IC sin compartir los usuarios de origen.

Copia solo la instantánea referenciada por el proyecto y sus blobs. Los
identificadores de la base son locales; las huellas y los códigos nativos no
cambian. No vuelve a materializar un presupuesto que pudo haber sido editado.
El llamador controla las transacciones y la propiedad del nuevo proyecto.
"""
from core.certificacion_nativa_v6 import exigir
from core.persistencia_nativa_ic import (
    _DDL as _DDL_ARCHIVO, _blob, releer_estado_nativo,
)
from core.materializacion_nativa_ic import _DDL as _DDL_PROCEDENCIA

_COLS_INSTANTANEA = ('identidad','version','origen','revision','tipo_fuente',
    'decimales','huella_registros','numero_registros','metadatos','contraste_bc3',
    'huella_bc3','auditoria','huella_auditoria','estado_presupuesto',
    'estado_catalogo','estado_certificaciones','importacion_autorizada')
_COLS_PROYECTO = ('huella_registros','escenario','procedencia_escenario',
                  'coste_candidato_pct','total_original')
_COLS_PARTIDA = ('codigo','clase','item_original','referencia_medicion',
                 'precio_directo','precio_candidato','importe_original')
_COLS_RECURSO = ('codigo','clase')
_COLS_LINEA = ('codigo','orden_original','tipo_relacion','rendimiento_original',
               'base_original','parcial_original')


def _esquema(esquema):
    exigir(esquema in ('main','src'),'Esquema de procedencia no admitido.')
    return esquema


def procedencia_proyecto(conn,pid,*,esquema='main'):
    es=_esquema(esquema)
    if conn.execute(f"""SELECT 1 FROM {es}.sqlite_master WHERE type='table'
        AND name='nativa_ic_proyectos'""").fetchone() is None:
        return None
    r=conn.execute(f"""SELECT instantanea_id,{','.join(_COLS_PROYECTO)}
        FROM {es}.nativa_ic_proyectos WHERE proyecto_id=?""",(pid,)).fetchone()
    return tuple(r) if r is not None else None


def recursos_de_procedencia(conn,pid,*,esquema='main'):
    if procedencia_proyecto(conn,pid,esquema=esquema) is None:
        return set()
    return {r[0] for r in conn.execute(
        f'SELECT recurso_id FROM {esquema}.nativa_ic_recursos_origen WHERE proyecto_id=?',(pid,))}


def ddl_procedencia_portatil(ddl):
    """Solo en la copia exportada: la propiedad se elige al importarla."""
    if 'CREATE TABLE nativa_ic_proyectos ' in ddl or 'CREATE TABLE IF NOT EXISTS nativa_ic_proyectos ' in ddl:
        patron='propietario_id INTEGER NOT NULL REFERENCES usuarios(id)'
        exigir(patron in ddl,'Esquema de propietario IC desconocido.')
        return ddl.replace(patron,'propietario_id INTEGER REFERENCES usuarios(id)',1)
    return ddl


def copiar_instantanea(conn_src,conn_dst,iid,*,esquema='main'):
    es=_esquema(esquema)
    # Releer bytes y recomputar auditoría, no confiar solo en la fila/huella.
    datos=releer_estado_nativo(conn_src,iid,esquema=es)
    exigir(datos['coincide_auditoria_archivada'],'Auditoría de instantánea IC no conciliada.')
    cols=','.join(_COLS_INSTANTANEA)
    origen=tuple(conn_src.execute(f'SELECT {cols} FROM {es}.nativa_ic_instantaneas WHERE id=?',(iid,)).fetchone())
    for ddl in _DDL_ARCHIVO:conn_dst.execute(ddl)
    existente=conn_dst.execute('SELECT id,'+cols+' FROM nativa_ic_instantaneas WHERE identidad=?',(origen[0],)).fetchone()
    if existente:
        # Una identidad no autoriza a sustituir una auditoría ya archivada.
        exigir(tuple(existente[1:])==origen,'Identidad IC existente con metadatos o auditoría distintos.')
        otro=releer_estado_nativo(conn_dst,existente[0])
        exigir(otro['coincide_auditoria_archivada'] and otro['registros']==datos['registros']
               and otro['fuentes']==datos['fuentes'],'Instantánea IC existente incoherente.')
        return existente[0],datos
    nuevo=conn_dst.execute(
        f'INSERT INTO nativa_ic_instantaneas ({cols}) VALUES ({",".join("?" for _ in origen)})',
        origen).lastrowid
    for clave,(a,b) in datos['registros'].items():
        conn_dst.execute('INSERT INTO nativa_ic_registros VALUES (?,?,?,?)',
                         (nuevo,clave,_blob(conn_dst,a),_blob(conn_dst,b)))
    for clase,b in datos['fuentes'].items():
        conn_dst.execute('INSERT INTO nativa_ic_fuentes VALUES (?,?,?)',
                         (nuevo,clase,_blob(conn_dst,b)))
    copia=releer_estado_nativo(conn_dst,nuevo)
    exigir(copia['coincide_auditoria_archivada'] and copia['registros']==datos['registros']
           and copia['fuentes']==datos['fuentes'],'Copia IC incoherente.')
    return nuevo,datos


def copiar_procedencia(conn_src,conn_dst,pid_src,pid_dst,*,propietario_id,
                       map_partida,map_recurso,map_acu,esquema='main',portatil=False):
    es=_esquema(esquema)
    origen=procedencia_proyecto(conn_src,pid_src,esquema=es)
    if origen is None:return
    if portatil:
        exigir(propietario_id is None,'La copia portable no debe contener propietario local.')
    else:
        exigir(type(propietario_id) is int and conn_dst.execute(
            'SELECT 1 FROM usuarios WHERE id=? AND activo=1',(propietario_id,)).fetchone() is not None,
            'Se requiere un propietario local activo.')
    iid,datos=copiar_instantanea(conn_src,conn_dst,origen[0],esquema=es)
    exigir(origen[1]==datos['huella_registros'],'El proyecto no corresponde a su instantánea nativa.')
    for ddl in _DDL_PROCEDENCIA:
        conn_dst.execute(ddl_procedencia_portatil(ddl) if portatil else ddl)
    conn_dst.execute('INSERT INTO nativa_ic_proyectos VALUES (?,?,?,?,?,?,?,?)',
                     (pid_dst,iid,propietario_id,*origen[1:]))
    registros=set(datos['registros'])
    for row in conn_src.execute(f"""SELECT partida_id,{','.join(_COLS_PARTIDA)}
         FROM {es}.nativa_ic_partidas_origen WHERE proyecto_id=?""",(pid_src,)):
        exigir(row[0] in map_partida and row[1] in registros,'Partida de procedencia IC sin correspondencia.')
        conn_dst.execute('INSERT INTO nativa_ic_partidas_origen VALUES (?,?,?,?,?,?,?,?,?)',
                         (map_partida[row[0]],pid_dst,*row[1:]))
    for row in conn_src.execute(f"""SELECT recurso_id,{','.join(_COLS_RECURSO)}
         FROM {es}.nativa_ic_recursos_origen WHERE proyecto_id=?""",(pid_src,)):
        exigir(row[0] in map_recurso and (row[1] in registros or
            row[1]==b'\0CI' and row[2]=='coste_candidato'),'Recurso de procedencia IC sin correspondencia.')
        conn_dst.execute('INSERT INTO nativa_ic_recursos_origen VALUES (?,?,?,?)',
                         (pid_dst,map_recurso[row[0]],*row[1:]))
    # La procedencia se enlaza a las filas operativas que aún existen. Las
    # filas editadas/borradas no se regeneran a partir del original.
    for row in conn_src.execute(f"""SELECT l.acu_item_id,l.partida_id,{','.join('l.'+c for c in _COLS_LINEA)}
         FROM {es}.nativa_ic_lineas_origen l JOIN {es}.nativa_ic_partidas_origen p
         ON p.partida_id=l.partida_id WHERE p.proyecto_id=?""",(pid_src,)):
        exigir(row[0] in map_acu and row[1] in map_partida and
               (row[2] in registros or row[2]==b'\0CI'),'Línea de procedencia IC sin correspondencia.')
        aid,pid=map_acu[row[0]],map_partida[row[1]]
        exigir(conn_dst.execute('SELECT partida_id FROM acu_items WHERE id=?',(aid,)).fetchone()[0]==pid,
               'La línea de procedencia no corresponde a su partida.')
        conn_dst.execute('INSERT INTO nativa_ic_lineas_origen VALUES (?,?,?,?,?,?,?,?)',
                         (aid,pid,*row[2:]))
