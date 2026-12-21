# SPDX-License-Identifier: GPL-3.0-or-later
"""ACU de la variante histórica BC3 contrastada, sin fuente PZH.

Para un porcentaje, la base la forman las líneas anteriores (incluidos
porcentajes) cuyos códigos empiezan por la máscara. El coeficiente base/100
se redondea a tres decimales antes de aplicar la tasa. Se comprueba cada
parcial con Decimal y con el motor de edición, nunca se ajusta un rendimiento
para forzar la conciliación.
"""
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import json

from core import database as db
from core.contraste_factor_pzh import _descomposiciones
from core.contraste_precios_pzh import _conceptos_bc3
from core.proyecto_pzh_declarado import _tipos_bc3, _comprobar_intercambio

TABLA='bc3_acu_historicos'


def _red(x,n=2):
    return x.quantize(D(1).scaleb(-n),rounding=ROUND_HALF_UP)


def _error(texto):
    from core.bc3_importer import Bc3Error
    raise Bc3Error(texto)


def _precision():
    if (db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=2
        or any(db.get_decimales_cant_acu(t)!=4 for t in ('MO','EQ','MAT','SC'))):
        _error('Los análisis históricos requieren precisión 2/2/4.')


def _float_exacto(v):
    f=float(v)
    if D(str(f))!=v or abs(v)>D('1e12'):
        raise ValueError('Número no representable en el motor.')
    return f


def _calcular(codigo,ls,cs,tipos,descomp,*,ordinaria=None):
    """Calcula el análisis de hojas; si ordinaria está presente, contrasta
    la interpretación alternativa de una única unidad UD porcentual."""
    if len({h for h,_,_ in ls})!=len(ls):
        raise ValueError('relaciones_repetidas')
    prev=[];anomalias=[]
    for h,f,q in ls:
        if h in descomp:raise ValueError('auxiliar_anidado')
        if f!=1:raise ValueError('factor_no_contrastado')
        if h not in cs:raise ValueError('concepto_ausente')
        u,desc,p=cs[h];t=tipos[h]
        if p is None or p!=_red(p):raise ValueError('precio_no_representable')
        if q!=_red(q,3):raise ValueError('cantidad_no_representable')
        cod=h.decode('cp1252');unidad=u.decode('cp1252')
        des=desc.decode('cp1252').strip() or cod
        notas=[];base=None;coef=None
        if b'%' in h and h!=ordinaria:
            mascara=h.split(b'%',1)[0]
            if (h.count(b'%')!=1 or mascara not in (b'',b'F',b'U',b'D')
                or t!=b'0' or q!=p/100):
                raise ValueError('tasa_o_mascara_no_contrastada')
            if u!=b'%':
                if u.lower()!=b'ud':raise ValueError('unidad_porcentual_no_contrastada')
                anomalias.append(h);notas.append('unidad_ud_porcentual_contrastada')
            base=sum((x[1] for x in prev if x[0].startswith(mascara)),D(0))
            coef=_red(base/100,3);parcial=_red(coef*p)
            cantidad=p  # El motor guarda la tasa en %, no el cociente base/100.
            tipo='SC'
            unidad_app=('%prev3:'+mascara.decode('ascii') if mascara else
                        '%ci_prev3' if h==b'%CI' else '%prev3')
        else:
            if b'&' in h:raise ValueError('codigo_porcentual_no_contrastado')
            tipo={b'1':'MO',b'2':'EQ',b'3':'MAT',b'0':'MAT'}.get(t)
            if tipo is None:raise ValueError('naturaleza_no_contrastada')
            if t==b'0':
                notas.append('tipo0_hoja_material_convencion_bc3')
                des+=' [BC3 tipo 0 sin clasificar]'
            unidad_app=unidad
            if unidad_app.startswith('%'):
                unidad_app=f'ud ({unidad})'
                notas.append('unidad_porcentual_ordinaria_bc3')
            cantidad=q;parcial=_red(q*p)
        it={'codigo_bc3':cod,'codigo_recurso':cod,'codigo':cod,'descripcion':des,
            'tipo':tipo,'unidad':unidad_app,'precio':_float_exacto(p),
            'cantidad':_float_exacto(cantidad),'cuadrilla':0.0,
            'parcial_esperado':str(parcial),'unidad_origen':unidad,
            'tipo_origen':t.decode('ascii'),'cantidad_origen':str(q),
            'factor_origen':str(f),'precio_origen':str(p),
            'base_esperada':None if base is None else str(base),
            'coeficiente_esperado':None if coef is None else str(coef),
            'proyeccion':notas}
        prev.append((h,parcial,it))
    return sum((x[1] for x in prev),D(0)),[x[2] for x in prev],anomalias


def preparar_acus_historicos(raw,bc3,grupos):
    """Clasifica todos los ACU por código hoja. No requiere archivos PZH."""
    _precision()
    raiz=bc3['raiz'].encode('cp1252')
    try:
        _comprobar_intercambio(raw,raiz)
        cs=_conceptos_bc3(raw);tipos=_tipos_bc3(raw);descomp=_descomposiciones(raw)
    except ValueError as exc:
        _error(f'Variante económica BC3 no contrastada: {exc}')
    resultados={}
    with localcontext() as ctx:
        ctx.prec=64
        for padre,hijo in grupos:
            h=hijo.encode('cp1252')
            if h in resultados: # códigos de partida repetidos entre capítulos
                continue
            if h not in cs or cs[h][2] is None:
                _error('Precio declarado de partida ausente.')
            precio=_red(cs[h][2])
            if h not in descomp:
                resultados[h]={'estado':'directo','motivo':'sin_descomposicion_original',
                               'precio_declarado':str(precio),'total_hipotesis':None,'items':[]}
                continue
            total=None
            try:
                total,items,anomalias=_calcular(h,descomp[h],cs,tipos,descomp)
                if precio!=total:raise ValueError('precio_padre_distinto_de_suma')
                if anomalias:
                    # No inventar una interpretación si una unidad anómala
                    # admite un cálculo ordinario económicamente equivalente.
                    if len(anomalias)!=1:raise ValueError('unidades_porcentuales_ambiguas')
                    alt,_,_=_calcular(h,descomp[h],cs,tipos,descomp,ordinaria=anomalias[0])
                    if alt==total:raise ValueError('unidad_ud_porcentual_ambigua')
                motor=[dict(it) for it in items]
                for it in motor:
                    it['parcial']=(0.0 if it['unidad'].startswith('%') else
                        db._rn(db.cantidad_efectiva(it['cantidad'],0,it['tipo'])*it['precio'],2))
                if (D(str(db._pu_desde_items(motor)))!=total
                    or D(str(db.porcentajes_encadenados(motor,0)))!=total
                    or [D(str(it['parcial'])) for it in motor]!=[D(it['parcial_esperado']) for it in items]):
                    raise ValueError('calculo_destino_no_equivalente')
                resultados[h]={'estado':'editable','motivo':None,'precio_declarado':str(precio),
                               'total_hipotesis':str(total),'items':items}
            except (ValueError, KeyError, ArithmeticError) as exc:
                # Dejar intactos los bytes de origen y el PU declarado.
                resultados[h]={'estado':'archivado','motivo':str(exc),
                               'precio_declarado':str(precio),
                               'total_hipotesis':None if total is None else str(total),'items':[]}
    return {k.decode('cp1252'):v for k,v in resultados.items()}


def persistir_acus_historicos(conn,pid,mapa,acus,proyecciones):
    """Materializa códigos de origen con sufijo de colisión, sin fusionarlos.

    Las máscaras dependen del código, no de la descripción ni de un código
    numérico asignado por el catálogo. Las filas se insertan en orden D.
    Devuelve la evidencia de identidad y parciales para archivar después.
    """
    _precision();rec={};traza={}
    for item,acu in acus.items():
        i=mapa[item];filas=[]
        for orden,it in enumerate(acu['items']):
            cod=it['codigo_bc3']
            if cod not in rec:
                nom=cod;n=0
                while conn.execute('SELECT 1 FROM recursos WHERE codigo=?',(nom,)).fetchone():
                    n+=1;nom=f'{cod}-H{n}'
                rec[cod]=(conn.execute('''INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio,indice_inei)
                           VALUES (?,?,?,?,?,'')''',(nom,it['descripcion'],it['tipo'],it['unidad'],it['precio'])).lastrowid,nom)
            rid,nom=rec[cod]
            r=conn.execute('SELECT descripcion,tipo,unidad FROM recursos WHERE id=?',(rid,)).fetchone()
            if tuple(r)!=(it['descripcion'],it['tipo'],it['unidad']):
                _error('Código histórico con dos representaciones incompatibles.')
            aid=conn.execute('''INSERT INTO acu_items(partida_id,recurso_id,cuadrilla,cantidad,precio,orden)
                           VALUES (?,?,0,?,?,?)''',(i,rid,it['cantidad'],it['precio'],orden)).lastrowid
            filas.append({**it,'id':aid,'recurso_id':rid,'codigo_destino':nom})
        esperado=D(proyecciones[item]['precio_declarado'])
        if D(str(db._recalcular_pu(conn,i)))!=esperado:
            _error(f'{item}: PU histórico persistido distinto.')
        reales,_=db.get_acu_items(conn,i)
        if ({r['id']:D(str(r['parcial'])) for r in reales}!=
            {r['id']:D(r['parcial_esperado']) for r in filas}):
            _error(f'{item}: parciales históricos persistidos distintos.')
        traza[i]={'codigo':proyecciones[item]['codigo'],'estado':'editable','filas':filas}
    return traza


def guardar_traza_acus_historicos(conn,pid,traza):
    conn.execute(f'''CREATE TABLE IF NOT EXISTS {TABLA} (
        partida_id INTEGER PRIMARY KEY REFERENCES partidas(id) ON DELETE CASCADE,
        proyecto_id INTEGER NOT NULL REFERENCES bc3_fuentes_precios_declarados(proyecto_id) ON DELETE CASCADE,
        detalle_json TEXT NOT NULL)''')
    for i,datos in traza.items():
        conn.execute(f'INSERT INTO {TABLA} VALUES (?,?,?)',
                     (i,pid,json.dumps(datos,ensure_ascii=True,sort_keys=True,allow_nan=False)))
