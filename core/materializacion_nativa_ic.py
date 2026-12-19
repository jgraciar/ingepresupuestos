# SPDX-License-Identifier: GPL-3.0-or-later
"""Escritura transaccional de presupuestos IC conciliados.

API interna para un llamador de confianza que ya comprobó el acceso a la
instantánea archivada. No ofrece por sí sola una acción de interfaz.
"""
from collections import defaultdict
from decimal import Decimal as D, ROUND_HALF_UP
from core.certificacion_nativa_v6 import exigir
from core.persistencia_nativa_ic import _transaccion
from core.precision_proyecto import PrecisionProyecto, guardar_precision, usar_precision_proyecto
from core.proyeccion_presupuesto_nativo_ic import (
    proyectar_presupuesto_archivado, contrastar_motor_edicion,
)

_DDL=(
    """CREATE TABLE IF NOT EXISTS nativa_ic_proyectos (
       proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
       instantanea_id INTEGER NOT NULL REFERENCES nativa_ic_instantaneas(id) ON DELETE RESTRICT,
       propietario_id INTEGER NOT NULL REFERENCES usuarios(id),
       huella_registros TEXT NOT NULL CHECK(length(huella_registros)=64),
       escenario TEXT NOT NULL,
       procedencia_escenario TEXT NOT NULL,
       coste_candidato_pct TEXT NOT NULL,
       total_original TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS nativa_ic_partidas_origen (
       partida_id INTEGER PRIMARY KEY REFERENCES partidas(id) ON DELETE CASCADE,
       proyecto_id INTEGER NOT NULL REFERENCES nativa_ic_proyectos(proyecto_id) ON DELETE CASCADE,
       codigo BLOB NOT NULL,
       clase TEXT NOT NULL CHECK(clase IN ('titulo','partida','auxiliar')),
       item_original TEXT NOT NULL,
       referencia_medicion BLOB,
       precio_directo TEXT,
       precio_candidato TEXT,
       importe_original TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS nativa_ic_recursos_origen (
       proyecto_id INTEGER NOT NULL REFERENCES nativa_ic_proyectos(proyecto_id) ON DELETE CASCADE,
       recurso_id INTEGER NOT NULL REFERENCES recursos(id) ON DELETE CASCADE,
       codigo BLOB NOT NULL,
       clase TEXT NOT NULL CHECK(clase IN ('recurso','auxiliar','coste_candidato')),
       PRIMARY KEY(proyecto_id,recurso_id),
       UNIQUE(proyecto_id,codigo,clase)
    )""",
    """CREATE TABLE IF NOT EXISTS nativa_ic_lineas_origen (
       acu_item_id INTEGER PRIMARY KEY REFERENCES acu_items(id) ON DELETE CASCADE,
       partida_id INTEGER NOT NULL REFERENCES nativa_ic_partidas_origen(partida_id) ON DELETE CASCADE,
       codigo BLOB NOT NULL,
       orden_original INTEGER NOT NULL,
       tipo_relacion INTEGER,
       rendimiento_original TEXT NOT NULL,
       base_original TEXT,
       parcial_original TEXT NOT NULL
    )""",
)
_PREFIJOS={'MO':'01','MAT':'02','EQ':'03','SC':'04','OTRO':'05'}
_CI=b'\0CI'
_CENT=D('.01')


def _monto(n):
    return D(str(n)).quantize(_CENT,rounding=ROUND_HALF_UP)


def _texto(n):
    return None if n is None else str(n)


def _comprobar_monto(observado,esperado,motivo):
    exigir(_monto(observado)==esperado,motivo)


def materializar_presupuesto_archivado(conn,instantanea_id,*,propietario_id,
                                     precision,escenario_economico=None,nombre=None):
    """Crea un proyecto NUEVO, o revierte la operación entera.

    Requiere una elección explícita si el estado nativo no identifica los PU.
    Las preferencias de precisión se escriben solo en el nuevo proyecto.
    No reutiliza recursos del catálogo global (así sus precios no cambian).
    No crea planillas de medición ficticias ni aplica un pie no contrastado.
    """
    from core import database as motor
    exigir(type(propietario_id) is int and propietario_id>0,'Propietario explícito requerido.')
    exigir(isinstance(precision,PrecisionProyecto),'Precisión de proyecto explícita requerida.')
    exigir(precision.monto==2,'Solo se ha contrastado la moneda a céntimos.')
    exigir(conn.row_factory is not None,'Se requiere conexión de base de datos de la aplicación.')
    with _transaccion(conn):
        exigir(conn.execute('SELECT 1 FROM usuarios WHERE id=? AND activo=1',
                            (propietario_id,)).fetchone() is not None,'Propietario inexistente o inactivo.')
        x=proyectar_presupuesto_archivado(conn,instantanea_id,
            decimales_metrado=precision.metrado,decimales_pu=precision.pu,
            decimales_monto=precision.monto,
            decimales_acu={t:precision.cantidad(t) for t in _PREFIJOS},
            escenario_economico=escenario_economico)
        exigir(x['estado']=='proyeccion_conciliada',
               'La proyección no está conciliada: '+', '.join(sorted({z['clase'] for z in x.get('problemas',())})))
        for ddl in _DDL:conn.execute(ddl)
        cfg=x['pie_configurado_no_aplicado']
        titulo=(nombre if nombre is not None else x['nombre']).strip()
        titulo=titulo or 'Presupuesto nativo'
        pid=conn.execute("""INSERT INTO proyectos(nombre,usuario_id,moneda,gf_pct,utilidad_pct,igv_pct)
             VALUES (?,?,?,?,?,?)""",(titulo,propietario_id,x['moneda']['aplicacion'],
                         float(cfg.gastos_generales),float(cfg.beneficio_industrial),float(cfg.impuesto))).lastrowid
        guardar_precision(conn,pid,precision)
        conn.execute("""INSERT INTO nativa_ic_proyectos VALUES (?,?,?,?,?,?,?,?)""",
            (pid,instantanea_id,propietario_id,x['huella_registros'],x['escenario'],
             x['procedencia_escenario'],str(x['coste_candidato_pct']),str(x['total_declarado'])))
        # Guardar parámetros de origen, pero ninguna línea se aplica al PEM
        # por inferencia: el importe contrastado es la raíz presupuestaria.
        etiqueta=cfg.etiqueta_impuesto.decode('cp1252') or 'Impuesto'
        conn.executemany("""INSERT INTO pie_rubros(proyecto_id,codigo,nombre,pct,activo,orden,tipo,mostrar_pct)
                 VALUES (?,?,?,?,0,?,?,1)""",[
             (pid,'GG','Gastos generales',float(cfg.gastos_generales),0,'rubro'),
             (pid,'UTIL','Beneficio industrial',float(cfg.beneficio_industrial),1,'pct_cd'),
             (pid,'SUB','Subtotal',0,2,'subtotal'),
             (pid,'IGV',etiqueta,float(cfg.impuesto),3,'pct_sub')])
        with usar_precision_proyecto(conn,pid):
            contraste=contrastar_motor_edicion(x,motor)
            exigir(contraste['estado']=='conciliado','El motor no reproduce el presupuesto.')
            exigir(motor.get_decimales_pu()==precision.pu,'Precisión de PU no aplicada.')
        resultado=_insertar(conn,pid,x,motor)
        return {'proyecto_id':pid,'instantanea_id':instantanea_id,'total':x['total_declarado'],
                'escenario':x['escenario'],'procedencia':x['procedencia_escenario'],**resultado}


def _insertar(conn,pid,x,motor):
    partes={};por_codigo=defaultdict(list);auxiliares={};recursos={};lineas_esperadas={}
    cod_aux={l['subanalisis'] for a in x['acus'].values() for l in a['items'] if l['subanalisis'] is not None}
    cod_principales={f['codigo'] for f in x['partidas'] if not f['es_titulo']}
    exigir(not cod_aux & cod_principales,'Un concepto figura a la vez como partida y auxiliar: edición común pendiente.')
    exigir(not any(len(items)>1 and k not in x['acus'] for k,items in x['ocurrencias'].items()),
           'Precio simple compartido no soportado por el modelo de edición.')

    def insertar_partida(f,*,aux=False,item=None):
        it=f['item'] if item is None else item
        desc=f['descripcion'] or f['codigo_texto']
        pu=f['precio_directo'] if aux else f['precio_unitario']
        part=conn.execute("""INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,
            precio_unitario,nivel,es_titulo,especificaciones,rendimiento,es_subanalisis)
            VALUES (?,?,?,?,?,?,?,?,?,0,?)""",(pid,it,desc,f['unidad'],0 if aux else float(f['metrado']),
              float(pu),1 if aux else f['nivel'],0 if aux else int(f['es_titulo']),
              f['especificaciones'],int(aux))).lastrowid
        clase='auxiliar' if aux else 'titulo' if f['es_titulo'] else 'partida'
        conn.execute("INSERT INTO nativa_ic_partidas_origen VALUES (?,?,?,?,?,?,?,?,?)",
            (part,pid,f['codigo'],clase,it,f.get('referencia_medicion'),
             _texto(f.get('precio_directo')),_texto(f.get('precio_candidato')),_texto(f.get('importe'))))
        return part

    for f in x['partidas']:
        part=insertar_partida(f);partes[f['item']]=part
        if not f['es_titulo']:por_codigo[f['codigo']].append(part)
    for i,k in enumerate(sorted(cod_aux),1):
        auxiliares[k]=insertar_partida(x['acus'][k],aux=True,item=f'SP-{i:03d}')

    def recurso(k,clase,tipo,unidad,desc,precio):
        llave=(k,clase)
        if llave not in recursos:
            codigo=motor._siguiente_codigo_inei(conn,_PREFIJOS[tipo])
            exigir(len(codigo)==7 and conn.execute('SELECT 1 FROM recursos WHERE codigo=?',(codigo,)).fetchone() is None,
                   'No existe un código interno libre para el recurso.')
            # El prefijo es solo interno. No se asigna un índice económico oficial.
            rid=conn.execute("""INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio,indice_inei)
                                VALUES (?,?,?,?,?,'')""",(codigo,desc,tipo,unidad,float(precio))).lastrowid
            conn.execute('INSERT INTO nativa_ic_recursos_origen VALUES (?,?,?,?)',(pid,rid,k,clase))
            recursos[llave]=rid
        return recursos[llave]

    def insertar_linea(part,l):
        k=l['hijo'];sub=l['subanalisis']
        if sub is not None:
            ficha=x['acus'][sub];clase='auxiliar';sid=auxiliares[sub]
        elif k==_CI:
            ficha={'descripcion':'Coste de obra (escenario conciliado)','codigo_texto':''};clase='coste_candidato';sid=None
        else:
            ficha=x['recursos'][k];clase='recurso';sid=None
        rid=recurso(k,clase,l['tipo'],l['unidad'],ficha['descripcion'] or ficha['codigo_texto'],l['precio'])
        ai=conn.execute("""INSERT INTO acu_items(partida_id,recurso_id,cuadrilla,cantidad,precio,
                           orden,sub_partida_id,desperdicio) VALUES (?,?,0,?,?,?,?,0)""",
             (part,rid,float(l['cantidad']),float(l['precio']),l['orden'],sid)).lastrowid
        conn.execute('INSERT INTO nativa_ic_lineas_origen VALUES (?,?,?,?,?,?,?,?)',
            (ai,part,k,l['orden'],l.get('tipo_relacion'),str(l['rendimiento_original']),
             _texto(l['base_porcentaje']),str(l['parcial'])))
        lineas_esperadas[ai]=(part,l['parcial'],l['base_porcentaje'])

    for k,i in auxiliares.items():
        for l in x['acus'][k]['items']:insertar_linea(i,l)
    for f in x['partidas']:
        k=f.get('acu_codigo')
        if k is None:continue
        part=partes[f['item']];a=x['acus'][k]
        for l in a['items']:insertar_linea(part,l)
        if x['escenario']=='con_coste_candidato' and x['coste_candidato_pct']:
            insertar_linea(part,{'hijo':_CI,'tipo':'EQ','unidad':'%ci_prev','subanalisis':None,
                'cantidad':x['coste_candidato_pct'],'rendimiento_original':x['coste_candidato_pct']/100,
                'precio':D(0),'orden':len(a['items']),'base_porcentaje':f['precio_directo'],
                'parcial':f['coste_candidato_importe_unitario']})
    # Vincular ACU repetidos del presupuesto: misma identidad económica,
    # pero conservando metrado, descripción y posición por ocurrencia.
    for grupo,ids in enumerate(por_codigo.values(),1):
        if len(ids)>1:
            conn.executemany('UPDATE partidas SET acu_vinculo=? WHERE id=?',[(grupo,i) for i in ids])

    # Contrastar contra lecturas reales de tablas y recalcular sin depender
    # de la previsualización. La escritura aún no se ha confirmado.
    ids_acu=set(v[0] for v in lineas_esperadas.values())
    leidas=set()
    for part in ids_acu:
        items,_=motor.get_acu_items(conn,part)
        for it in items:
            id_item=it['id']
            exigir(id_item in lineas_esperadas,'Línea operativa sin procedencia.')
            p,parcial,base=lineas_esperadas[id_item]
            exigir(p==part,'Línea en partida incorrecta.')
            _comprobar_monto(it['parcial'],parcial,'Parcial de ACU distinto tras escritura.')
            if base is not None:
                _comprobar_monto(it['precio'],base,'Base porcentual distinta tras escritura.')
            leidas.add(id_item)
        esperado=D(str(conn.execute('SELECT precio_unitario FROM partidas WHERE id=?',(part,)).fetchone()[0]))
        _comprobar_monto(sum(it['parcial'] for it in items),esperado,'PU distinto tras escritura.')
    exigir(leidas==set(lineas_esperadas),'Faltan líneas operativas.')
    filas,totales=motor.calcular_totales(pid,conn)
    esperados={f['item']:f for f in x['partidas']}
    exigir(len(filas)==len(esperados),'Número de partidas operativas incorrecto.')
    for f in filas:
        esperado=esperados[f['partida']['item']]
        _comprobar_monto(f['total'],esperado['importe'],'Importe de partida o capítulo distinto tras escritura.')
        exigir(D(str(f['partida']['precio_unitario']))==esperado['precio_unitario'],
               'PU persistido distinto del seleccionado.')
    for campo in ('cd','total'):
        _comprobar_monto(totales[campo],x['total_declarado'],'Total operativo distinto del nativo.')
    exigir(not conn.execute('PRAGMA foreign_key_check').fetchall(),'Inconsistencia de claves foráneas.')
    return {'capitulos':sum(f['es_titulo'] for f in x['partidas']),
            'partidas':sum(not f['es_titulo'] for f in x['partidas']),
            'auxiliares':len(auxiliares),'recursos':len(recursos),'lineas_acu':len(lineas_esperadas)}
