# SPDX-License-Identifier: GPL-3.0-or-later
"""Registro operativo, cerrado y trazable de certificaciones IC conciliadas.

No se atribuyen fechas iniciales, aprobación, pago ni condiciones de
adjudicación. El incremento monetario exacto procede de los acumulados
originales, no de volver a multiplicar la cantidad por el PU.
"""
from datetime import date
from decimal import Decimal as D
import hashlib
import json
from core.certificacion_nativa_v6 import exigir
from core.historial_nativo_ic import consultar_historial_nativo
from core.persistencia_nativa_ic import _transaccion


def _jsonable(x):
    if isinstance(x,D):return str(x)
    if isinstance(x,bytes):return x.hex()
    if isinstance(x,date):return x.isoformat()
    if isinstance(x,dict):return {k:_jsonable(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [_jsonable(v) for v in x]
    return x


def _documento(h,p):
    return _jsonable({'version':1,'huella_registros':h['huella_registros'],
        'modo':h['certificaciones']['modo'],
        **{k:v for k,v in p.items() if k!='partidas'},
        'partidas':[{k:v for k,v in f.items() if k not in ('partida_id','estado_vinculo')}
                    for f in p['partidas']]})


def _serie(h):
    c=h['certificaciones']
    exigir(c.get('conciliada') and c.get('periodos'),
           'No existe una serie de certificaciones completa y conciliada.')
    return c['periodos']


def _texto(d):
    return json.dumps(d,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False)


def _sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def verificar_valorizaciones_nativas(conn,pid,*,contra_archivo=False):
    """Verifica documentos, enlaces, valores y acumulados; no modifica datos.

    En una consulta ordinaria se comprueba la huella y contenido de las
    filas. En importaciones/exportaciones también se reconstruye la serie
    desde los binarios archivados. Devuelve los documentos por id local.
    """
    filas=conn.execute("""SELECT * FROM valorizaciones WHERE proyecto_id=?
        AND (nativa_ic_documento IS NOT NULL OR nativa_ic_huella IS NOT NULL)
        ORDER BY numero""",(pid,)).fetchall()
    marcador=conn.execute('SELECT nativa_ic_ejecucion_huella FROM proyectos WHERE id=?',(pid,)).fetchone()
    huella_serie=marcador[0] if marcador else None
    if not filas:
        exigir(huella_serie is None,'Falta la serie de certificaciones nativas incorporada.')
        exigir(not conn.execute("""SELECT 1 FROM valorizacion_detalle d JOIN valorizaciones v
            ON v.id=d.valorizacion_id WHERE v.proyecto_id=? AND (d.importe_nativo IS NOT NULL
            OR d.origen='nativo_ic')""",(pid,)).fetchone(),'Detalle nativo sin cabecera de origen.')
        return {}
    exigir(huella_serie==_sha(_texto([r['nativa_ic_huella'] for r in filas])),
           'Manifiesto de certificaciones nativas alterado o incompleto.')
    origen=conn.execute('SELECT huella_registros FROM nativa_ic_proyectos WHERE proyecto_id=?',(pid,)).fetchone()
    exigir(origen is not None,'Certificación IC sin procedencia del proyecto.')
    esperados=None
    if contra_archivo:
        h=consultar_historial_nativo(conn,pid)
        esperados=[_documento(h,p) for p in _serie(h)]
        exigir(len(esperados)==len(filas),'La serie de certificación trasladada está incompleta.')
    salida={};acumulado=D(0);fecha_ant='';previo={}
    for i,r in enumerate(filas,1):
        texto=r['nativa_ic_documento'];huella=r['nativa_ic_huella']
        exigir(isinstance(texto,str) and _sha(texto)==huella,'Documento de certificación IC alterado.')
        doc=json.loads(texto)
        exigir(doc['version']==1 and doc['huella_registros']==origen[0]
               and r['numero']==doc['ordinal']==i and r['estado']=='cerrada'
               and r['periodo_desde']=='' and r['periodo_hasta']==doc['fecha']
               and doc['fecha']>fecha_ant,'Cabecera de certificación IC incoherente.')
        if esperados is not None:
            exigir(doc==esperados[i-1],'La certificación no coincide con la fuente archivada.')
        # Cada referencia nativa se identifica inequívocamente dentro del
        # proyecto, sin depender de números de fila de otra instalación.
        operativas=conn.execute("""SELECT d.*, o.codigo,o.referencia_medicion,o.item_original,
                   p.proyecto_id,p.es_titulo,p.es_subanalisis
             FROM valorizacion_detalle d JOIN partidas p ON p.id=d.partida_id
             LEFT JOIN nativa_ic_partidas_origen o ON o.partida_id=p.id
             WHERE d.valorizacion_id=?""",(r['id'],)).fetchall()
        por_ref={}
        for d in operativas:
            exigir(d['proyecto_id']==pid and not d['es_titulo'] and not d['es_subanalisis']
                   and d['codigo'] is not None and d['referencia_medicion'] is not None,
                   'Partida de certificación IC no vinculada.')
            k=(d['codigo'].hex(),d['referencia_medicion'].hex())
            exigir(k not in por_ref,'Identidad de certificación IC duplicada.')
            por_ref[k]=d
        exigir(len(por_ref)==len(doc['partidas']),'Faltan líneas de certificación IC.')
        actuales={};inc=D(0)
        for f in doc['partidas']:
            k=(f['hijo'],f['medicion']);d=por_ref.pop(k,None)
            exigir(d is not None and d['item_original']==f['item_original']
                   and d['origen']=='nativo_ic' and d['importe_nativo']==f['incremento_importe']
                   and d['metrado_periodo']==float(f['incremento_cantidad'])
                   and d['pu_cerrado']==float(f['precio']),
                   'Detalle de certificación IC distinto del original.')
            ant=previo.get(k,D(0))
            imp=D(f['importe_acumulado']);delta=D(f['incremento_importe'])
            exigir(imp-ant==delta,'Incremento histórico IC incoherente.')
            actuales[k]=imp;inc+=delta
        exigir(set(previo)<=set(actuales) and not por_ref,
               'Partidas históricas de certificación desaparecidas.')
        acumulado+=inc
        exigir(inc==D(doc['incremento_nativo'])==D(doc['incremento_calculado'])
               and acumulado==D(doc['acumulado_nativo'])==D(doc['acumulado_calculado']),
               'Importes de certificación IC no conciliados.')
        salida[r['id']]=doc;fecha_ant=doc['fecha'];previo=actuales
    # Ninguna línea con importes congelados puede existir en períodos libres.
    exigir(not conn.execute("""SELECT 1 FROM valorizacion_detalle d JOIN valorizaciones v
        ON v.id=d.valorizacion_id WHERE v.proyecto_id=? AND v.nativa_ic_documento IS NULL
        AND (d.importe_nativo IS NOT NULL OR d.origen='nativo_ic')""",(pid,)).fetchone(),
           'Detalle nativo sin cabecera de origen.')
    return salida


def incorporar_certificaciones_nativas(conn,pid,*,propietario_id):
    """Incorpora explícitamente la serie completa a una obra sin ejecución.

    API interna para el usuario propietario activo, en una sola transacción.
    Se rechazan reimportaciones parciales o mezclas con periodos existentes.
    """
    from core.valorizacion import get_valorizacion_detalle
    with _transaccion(conn):
        exigir(type(propietario_id) is int and conn.execute("""SELECT 1
            FROM proyectos p JOIN nativa_ic_proyectos n ON n.proyecto_id=p.id
            JOIN usuarios u ON u.id=p.usuario_id
            WHERE p.id=? AND p.usuario_id=? AND n.propietario_id=u.id AND u.activo=1 AND p.estado='ejecutado'""",
            (pid,propietario_id)).fetchone() is not None,'Se requiere propietario local activo y obra en ejecución.')
        exigir(not conn.execute('SELECT 1 FROM valorizaciones WHERE proyecto_id=?',(pid,)).fetchone()
               and not conn.execute('SELECT 1 FROM parte_diario WHERE proyecto_id=?',(pid,)).fetchone(),
               'La obra ya tiene datos de ejecución; no se mezclan series.')
        from core.precision_proyecto import leer_precision
        precision=leer_precision(conn,pid)
        exigir(precision is not None and precision.monto==2,'La serie nativa requiere la precisión monetaria a céntimos.')
        h=consultar_historial_nativo(conn,pid);periodos=_serie(h)
        ids=[];huellas=[]
        for i,p in enumerate(periodos,1):
            doc=_documento(h,p);texto=_texto(doc)
            exigir(i==p['ordinal'],'Ordinales de certificación no consecutivos.')
            vid=conn.execute("""INSERT INTO valorizaciones
                (proyecto_id,numero,periodo_desde,periodo_hasta,estado,notas,nativa_ic_documento,nativa_ic_huella)
                VALUES (?,?,'',?,'cerrada',?,?,?)""",(pid,i,doc['fecha'],
                'Certificación original IC. Fecha inicial, aprobación y pago no acreditados.',
                texto,_sha(texto))).lastrowid
            for f in p['partidas']:
                exigir(f['estado_vinculo']=='vinculada' and f['incremento_cantidad'] is not None
                       and f['precio'] is not None,'Certificación nativa sin partida o precio.')
                conn.execute("""INSERT INTO valorizacion_detalle
                    (valorizacion_id,partida_id,metrado_periodo,origen,pu_cerrado,importe_nativo)
                    VALUES (?,?,?,'nativo_ic',?,?)""",(vid,f['partida_id'],
                    float(f['incremento_cantidad']),float(f['precio']),str(f['incremento_importe'])))
            ids.append(vid);huellas.append(_sha(texto))
        conn.execute('UPDATE proyectos SET nativa_ic_ejecucion_huella=? WHERE id=?',
                     (_sha(_texto(huellas)),pid))
        verificar_valorizaciones_nativas(conn,pid,contra_archivo=True)
        for vid,p in zip(ids,periodos):
            filas,res=get_valorizacion_detalle(vid,incluir_reajuste=False,conn=conn)
            exigir(D(str(res['act_val']))==p['incremento_nativo']
                   and D(str(res['acu_val']))==p['acumulado_nativo'],
                   'El motor operativo no reproduce los importes históricos.')
            por_id={f['id']:f for f in filas}
            for f in p['partidas']:
                of=por_id[f['partida_id']]
                exigir(D(str(of['act_val']))==f['incremento_importe']
                       and D(str(of['acu_val']))==f['importe_acumulado'],
                       'El motor operativo no reproduce una línea histórica.')
        return tuple(ids)


def instalar_protecciones(conn):
    """Bloquea actualización o borrado parcial del histórico importado.

    El borrado de la obra entera mediante su FK continúa posible. El
    mecanismo interno de deshacer usa foreign_keys=OFF y reconstruye filas;
    no se bloquea esa restauración transaccional.
    """
    for tabla,condicion,consulta in (
        ('valorizaciones',"OLD.nativa_ic_documento IS NOT NULL",
         "EXISTS(SELECT 1 FROM proyectos WHERE id=OLD.proyecto_id)"),
        ('valorizacion_detalle',"OLD.importe_nativo IS NOT NULL OR OLD.origen='nativo_ic'",
         "EXISTS(SELECT 1 FROM valorizaciones v JOIN proyectos p ON p.id=v.proyecto_id WHERE v.id=OLD.valorizacion_id)")
    ):
        for accion in ('UPDATE','DELETE'):
            conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_nativa_ic_{tabla}_{accion.lower()}
                BEFORE {accion} ON {tabla}
                WHEN ({condicion}) AND ({consulta}) AND (SELECT * FROM pragma_foreign_keys)=1
                BEGIN SELECT RAISE(ABORT,'Certificación nativa congelada: modificación no permitida.'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_nativa_ic_partida_clase
        BEFORE UPDATE OF proyecto_id,es_titulo,es_subanalisis ON partidas
        WHEN (NEW.proyecto_id IS NOT OLD.proyecto_id OR NEW.es_titulo IS NOT OLD.es_titulo
              OR NEW.es_subanalisis IS NOT OLD.es_subanalisis)
        AND EXISTS(SELECT 1 FROM valorizacion_detalle WHERE partida_id=OLD.id
                   AND importe_nativo IS NOT NULL)
        AND (SELECT * FROM pragma_foreign_keys)=1
        BEGIN SELECT RAISE(ABORT,'La partida tiene certificaciones nativas congeladas.'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_nativa_ic_manifiesto
        BEFORE UPDATE OF nativa_ic_ejecucion_huella ON proyectos
        WHEN OLD.nativa_ic_ejecucion_huella IS NOT NULL AND NEW.nativa_ic_ejecucion_huella IS NOT OLD.nativa_ic_ejecucion_huella
        AND (SELECT * FROM pragma_foreign_keys)=1
        BEGIN SELECT RAISE(ABORT,'Manifiesto de certificaciones nativas congelado.'); END""")
