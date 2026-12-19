# SPDX-License-Identifier: GPL-3.0-or-later
"""Consulta de mediciones y certificaciones originales de una obra IC.

Una vista histórica derivada de la instantánea verificada; nunca registra
valorizaciones editables, ni presume aprobaciones, pagos o fechas iniciales.
Los importes por diferencia de acumulados se mantienen independientes del
producto cantidad incremental por PU. API interna: el llamador debe haber
comprobado acceso al proyecto.
"""
from collections import defaultdict
from dataclasses import replace
from core.certificacion_nativa_v6 import VarianteNoContrastada, exigir
from core.lectura_dbz import leer_dbz
from core.persistencia_nativa_ic import releer_estado_nativo
from core.proyeccion_certificaciones_nativas import proyectar_certificaciones_revisiones


def consultar_historial_nativo(conn, proyecto_id):
    """Devuelve datos originales y su correspondencia operativa actual.

    Si el archivo solo contiene un estado v6 con varios períodos, se da
    el resumen declarado, no se inventan los PU de las revisiones anteriores.
    Una partida operativa suprimida o ambigua no pierde el dato histórico.
    """
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='nativa_ic_proyectos'").fetchone():
        return None
    origen=conn.execute("""SELECT instantanea_id,huella_registros
        FROM nativa_ic_proyectos WHERE proyecto_id=?""",(proyecto_id,)).fetchone()
    if origen is None:
        return None
    dato=releer_estado_nativo(conn,origen[0])
    exigir(dato['coincide_auditoria_archivada'] and dato['huella_registros']==origen[1],
           'Procedencia IC del proyecto no conciliada.')
    aud=dato['auditoria']
    mapa=defaultdict(list)
    for row in conn.execute("""SELECT partida_id,codigo,referencia_medicion,item_original
        FROM nativa_ic_partidas_origen WHERE proyecto_id=? AND clase='partida'""",(proyecto_id,)):
        if row[2] is not None:
            mapa[(row[1],row[2])].append((row[0],row[3]))
    ident=aud['vinculos']['vinculadas']

    def vincular(clave,padre=None,hijo=None):
        rel=ident.get(clave)
        if rel is None or (padre is not None and (rel.padre,rel.hijo)!=(padre,hijo)):
            return {'partida_id':None,'item_original':None,'estado_vinculo':'identidad_no_conciliada'}
        filas=mapa[(rel.hijo,clave)]
        if len(filas)!=1:
            return {'partida_id':None,'item_original':None,
                    'estado_vinculo':'ambigua' if filas else 'sin_partida_operativa'}
        return {'partida_id':filas[0][0],'item_original':filas[0][1],'estado_vinculo':'vinculada'}

    t=aud['tablas']
    mediciones=tuple({**p,**vincular(p['medicion'])} for p in t['puestos'])
    cert=aud['certificaciones']
    resumen={'estado':cert['estado'],'version':cert.get('version'),
             'periodos_declarados':cert['periodos'],'periodos':None}
    proyeccion=cert.get('proyeccion') if cert.get('version')==5 else None
    if cert.get('version')==6 and cert['estado'] in ('conciliada','diferencia'):
        if dato['tipo_fuente']=='dbz':
            l=leer_dbz(dato['fuentes']['dbz'])
            rev=dato['revision']
            exigir(type(rev) is int and 0<=rev<len(l.revisiones)
                   and l.revisiones[rev].registros==dato['registros'],
                   'La revisión DBZ no corresponde a la instantánea de la obra.')
            try:
                # Una obra abierta en una revisión anterior nunca verá
                # certificaciones posteriores aunque el contenedor las tenga.
                proyeccion=proyectar_certificaciones_revisiones(
                    replace(l,revisiones=l.revisiones[:rev+1]))
            except VarianteNoContrastada as exc:
                resumen.update(estado='resumen_sin_serie_conciliada',motivo=str(exc))
        else:
            resumen.update(estado='resumen_sin_revisiones',
                           motivo='No se archivaron las revisiones con sus precios históricos.')
    if cert['estado']=='sin_periodos':
        resumen['periodos']=()
    if proyeccion is not None and 'periodos' in proyeccion:
        resumen.update(modo=proyeccion['modo'],conciliada=proyeccion['conciliada'],
            periodos=tuple({**p,'partidas':tuple(
                {**f,**vincular(f['medicion'],f['padre'],f['hijo'])}
                for f in p['partidas'])} for p in proyeccion['periodos']))
    elif proyeccion is not None:
        resumen.update(estado='proyeccion_pendiente',motivo=proyeccion.get('motivo'))
    return {'proyecto_id':proyecto_id,'instantanea_id':origen[0],
            'huella_registros':origen[1],'origen':dato['origen'],'revision':dato['revision'],
            'decimales_medicion':dato['decimales'],'mediciones':mediciones,
            'tablas':t['tablas'],'lineas_compartidas':t['compartidas'],'enlaces':t['enlaces'],
            'errores_medicion':t['errores'],'certificaciones':resumen,
            'modo':'consulta_historica','importacion_autorizada':False}
