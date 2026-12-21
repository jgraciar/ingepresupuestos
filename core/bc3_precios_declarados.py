# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación BC3 por precio documentado, con contraste y procedencia.

La modalidad es explícita. Solo se admite si cada capítulo y toda la
obra cierran con los PU declarados redondeados a dos decimales. Un ACU
incompatible se archiva y la partida queda con precio directo editable,
sin recursos ni rendimientos inventados.
"""
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import json
import re

from core import database as db

_CENT = Decimal('.01')
_NUMERO = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z')


def _error(texto):
    from core.bc3_importer import Bc3Error
    raise Bc3Error(texto)


def _precio(bc3, codigo):
    texto = bc3.get('precios_declarados_texto',{}).get(codigo, '')
    if not isinstance(texto,str) or len(texto)>64 or not _NUMERO.fullmatch(texto):
        _error(f'{codigo}: precio declarado ausente o no contrastado.')
    try:
        bruto = Decimal(texto)
        if not bruto.is_finite() or abs(bruto)>10**12:
            raise ValueError
        if float(bruto)!=bc3['conceptos'][codigo]['precio']:
            raise ValueError
        return texto, bruto.quantize(_CENT,rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, OverflowError, KeyError):
        _error(f'{codigo}: precio declarado no representable.')


def _centimos(x):
    return int(Decimal(str(db._rn(x,2)))*100)


def _centimos_precio(p):
    return int(p*100)


def validar_estructura(bc3):
    """Descarta capítulos ponderados, ciclos y profundidades no representables."""
    raiz=bc3['raiz'];caps=bc3['capitulos'];descomp=bc3['descomp']
    if (raiz is None or raiz not in caps or not descomp.get(raiz)
            or bc3.get('raices_declaradas')!={raiz}):
        _error('La modalidad declarada requiere una raíz con desglose.')
    if bc3.get('relaciones_numericas_invalidas')!=0:
        _error('El BC3 contiene factores o rendimientos no contrastados.')
    def recorrer(cod,pila):
        if cod in pila or (len(pila)>=9 and descomp.get(cod)):
            _error('Jerarquía BC3 cíclica o demasiado profunda.')
        _precio(bc3,cod)
        for h,fa,ren,_ in descomp.get(cod,()):
            if h in caps and ren==0:
                continue
            if h in caps:
                if fa*ren!=1:
                    _error(f'{h}: capítulo ponderado no representable.')
                recorrer(h,pila+(cod,))
            else:
                _precio(bc3,h)
    recorrer(raiz,())
    return raiz


def conciliar_declarados(bc3,info,partidas,acus,metrados,*,proyecciones_historicas=None):
    """Modifica únicamente la proyección en memoria, sin guardar cambios."""
    from core.bc3_importer import _clave_recurso
    dm=bc3['decimales_medicion']
    if db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=dm:
        _error('La modalidad declarada requiere importes a dos decimales y '
               f'{dm} decimales de medición; no modifica la configuración.')
    raiz=bc3['raiz']
    if info.get('bc3_ci_implicito'):
        _error('El CI implícito requiere la modalidad de precios recalculados.')
    esperados={}; subtotales=defaultdict(int); archivados={}; directos={}
    fuente=bc3['descomp']
    for p in partidas:
        item=p['item'];cod=p['codigo_bc3']
        texto,pu=_precio(bc3,cod)
        if p['es_titulo']:
            esperados[item]={'titulo':True,'codigo':cod,'total':_centimos_precio(pu)}
            continue
        # guardar_importacion sustituye el metrado por la planilla conciliada
        # si su suma no es cero. Debe conservar la cantidad visible.
        cantidad=db._rn(p['metrado'],dm)
        suma=sum(f.get('parcial') or 0 for f in metrados.get(item,()))
        if suma and db._rn(suma,dm)!=cantidad:
            _error(f'{item}: las mediciones no concilian con el metrado declarado.')
        monetario=_centimos(db.parcial_wysiwyg(cantidad,float(pu)))
        esperados[item]={'titulo':False,'codigo':cod,'total':monetario,
                          'precio':_centimos_precio(pu),'cantidad':cantidad}
        prefijos=item.split('.')
        for n in range(1,len(prefijos)):
            subtotales['.'.join(prefijos[:n])]+=monetario
        subtotales['']+=monetario
        # El coste del motor y el del documento se conservan por separado.
        lineas=acus[item]['items']
        calculado=db._pu_desde_items(lineas)
        motivos=[]
        p['precio_unitario']=float(pu)
        if proyecciones_historicas is not None:
            proy=proyecciones_historicas[item]
            if proy['codigo']!=cod or Decimal(proy['precio_declarado'])!=pu:
                _error(f'{item}: proyección histórica incoherente.')
            if proy['estado']=='directo':
                directos[item]=cod
                continue
            if proy['estado']=='archivado':
                motivos.append(proy['motivo'])
                calculado=proy['total_hipotesis']
            elif proy['estado']!='editable' or _centimos(calculado)!=_centimos_precio(pu):
                _error(f'{item}: análisis histórico no conciliado.')
        else:
            if _centimos(calculado)!=_centimos_precio(pu):
                motivos.append('precio_no_conciliado')
            if any(it.get('precio_declarado') for it in lineas):
                motivos.append('desglose_no_utilizable')
        if motivos:
            archivados[item]={'codigo':cod,'precio_original':texto,
                'precio_declarado':str(pu),'precio_calculado':None if calculado is None else str(calculado),
                'motivos':motivos,'descomposicion':fuente.get(cod,[])}
    # La sumatoria exacta por capítulos se valida antes de descartar ACUs.
    for item,e in esperados.items():
        if e['titulo'] and subtotales[item]!=e['total']:
            _error(f"{item}: capítulo no conciliado con precios declarados "
                   f"({subtotales[item]/100:.2f} frente a {e['total']/100:.2f}).")
    total=_centimos_precio(_precio(bc3,raiz)[1])
    if subtotales['']!=total:
        _error('El presupuesto raíz no concilia con los precios declarados.')
    for item,a in archivados.items():
        del acus[item]
        info['bc3_especificaciones'][item]+=("\n\nBC3: precio directo declarado; análisis original archivado. "
            f"PU declarado: {a['precio_declarado']}; PU recalculado: {a['precio_calculado']}. "
            "No se incluyen sus insumos como análisis activo.")
    for item in directos:
        del acus[item]
        info['bc3_especificaciones'][item]+="\n\nBC3: precio directo; el archivo original no contiene descomposición."
    # Mantener solo los auxiliares alcanzables desde análisis activos.
    # No activar auxiliares cuyo desglose no es utilizable.
    candidatos=info['bc3_auxiliares'];auxiliares={}
    pendientes=[it['codigo_bc3'] for a in acus.values() for it in a['items']]
    descartados=set()
    while pendientes:
        cod=pendientes.pop()
        if cod in auxiliares or cod in descartados or cod not in candidatos:
            continue
        a=candidatos[cod]
        if (any(it.get('precio_declarado') for it in a['items'])
                or _centimos(db._pu_desde_items(a['items']))!=_centimos(a['precio_unitario'])):
            descartados.add(cod)
            continue
        auxiliares[cod]=a
        pendientes.extend(it['codigo_bc3'] for it in a['items'])
    info['bc3_auxiliares']=auxiliares
    info['bc3_politica_precios']='declarados'
    info['bc3_conciliacion_declarada']={'pem_centimos':total,
        'partidas':esperados,'archivados':archivados,'directos':directos}
    info['bc3_avisos'].insert(0,f'Precios declarados conciliados por capítulo. '
        f'{len(archivados)} análisis archivados, sin insumos activos.')
    if proyecciones_historicas is not None:
        info['bc3_avisos'].insert(1,f'{len(acus)} análisis históricos editables; '
            f'{len(directos)} partidas de precio directo sin descomposición de origen.')
    recursos={}
    for a in [*acus.values(),*auxiliares.values()]:
        for it in a['items']:
            recursos.setdefault(_clave_recurso(it),it)
    return list(recursos.values())


def persistir_y_verificar(conn,pid,mapa,info,acus,raw,nombre):
    """Contrasta las filas y archiva los bytes originales en la misma transacción."""
    plan=info['bc3_conciliacion_declarada']
    filas,tot=db.calcular_totales(pid,conn=conn)
    reales={e['partida']['id']:e for e in filas}
    if set(reales)!={mapa[i] for i in plan['partidas']}:
        _error('La jerarquía persistida no coincide con la proyección declarada.')
    for item,e in plan['partidas'].items():
        r=reales[mapa[item]];p=r['partida']
        if bool(p['es_titulo'])!=e['titulo'] or _centimos(r['total'])!=e['total']:
            _error(f'{item}: importe persistido distinto del declarado.')
        if e['titulo']:
            continue
        if (_centimos(p['precio_unitario'])!=e['precio']
                or db._rn(p['metrado'],db.get_decimales_metrado())!=e['cantidad']):
            _error(f'{item}: precio o cantidad persistido distinto del declarado.')
        insumos=conn.execute("""SELECT ai.id,ai.cantidad,ai.desperdicio,
           COALESCE(ai.precio,r.precio,0) precio,r.unidad,r.tipo,r.codigo codigo_recurso
           FROM acu_items ai JOIN recursos r ON r.id=ai.recurso_id
           WHERE ai.partida_id=? ORDER BY ai.orden,ai.id""",(p['id'],)).fetchall()
        if item in plan['archivados'] or item in plan.get('directos',{}):
            if insumos:
                _error(f'{item}: se activó un análisis archivado.')
        elif (item not in acus or not insumos or _centimos(db._pu_desde_items(insumos))!=e['precio']):
            _error(f'{item}: análisis persistido no conciliado.')
    if _centimos(tot['cd'])!=plan['pem_centimos']:
        _error('El PEM persistido no coincide con el documento.')
    # execute, no executescript: no confirmar implícitamente la transacción.
    conn.execute("""CREATE TABLE IF NOT EXISTS bc3_fuentes_precios_declarados (
        proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
        nombre TEXT NOT NULL, sha256 TEXT NOT NULL, fuente BLOB NOT NULL,
        pem_centimos INTEGER NOT NULL, version INTEGER NOT NULL CHECK(version=1))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS bc3_analisis_archivados (
        partida_id INTEGER PRIMARY KEY REFERENCES partidas(id) ON DELETE CASCADE,
        proyecto_id INTEGER NOT NULL REFERENCES bc3_fuentes_precios_declarados(proyecto_id) ON DELETE CASCADE,
        detalle_json TEXT NOT NULL)""")
    sha=hashlib.sha256(raw).hexdigest()
    conn.execute("""INSERT INTO bc3_fuentes_precios_declarados
        VALUES (?,?,?,?,?,1)""",(pid,nombre,sha,raw,plan['pem_centimos']))
    for item,a in plan['archivados'].items():
        conn.execute("INSERT INTO bc3_analisis_archivados VALUES (?,?,?)",
                     (mapa[item],pid,json.dumps(a,ensure_ascii=True,allow_nan=False)))
    if leer_fuente_declarada(conn,pid)!=raw:
        _error('Fuente BC3 persistida incoherente.')
    info['bc3_fuente_sha256']=sha


def leer_fuente_declarada(conn,pid):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='bc3_fuentes_precios_declarados'").fetchone():
        _error('Fuente BC3 inexistente.')
    r=conn.execute("SELECT fuente,sha256,version FROM bc3_fuentes_precios_declarados "
                   "WHERE proyecto_id=?",(pid,)).fetchone()
    if r is None or r['version']!=1 or hashlib.sha256(r['fuente']).hexdigest()!=r['sha256']:
        _error('Fuente BC3 inexistente o alterada.')
    return r['fuente']
