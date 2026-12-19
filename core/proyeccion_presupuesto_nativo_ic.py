# SPDX-License-Identifier: GPL-3.0-or-later
"""Preparación verificable de presupuestos IC para el modelo de edición.

No modifica la base operativa ni la configuración de decimales. Identifica
las incompatibilidades de edición que aún impedirían conservar cada parcial.
La proyección conserva claves y ocurrencias, no confunde código con ítem.
"""
from collections import defaultdict, deque
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import math

from core.certificacion_nativa_v6 import exigir, VarianteNoContrastada
from core.contraste_certificacion_v17 import leer_capitulo_v17
from core.presupuesto_historico_mixto import leer_capitulo_historico
from core.persistencia_nativa_ic import releer_estado_nativo

_RAIZ=b'IC\x01'
_MONEDAS_EUR=(b'\x01\x01\x03\x00EUR',
              b'\x00\x00\x00\x04\x00euro\x05\x00euros\x01\x00\x80'
              b'\x07\x00c\xe9ntimo\x08\x00c\xe9ntimos')
_TIPOS={16:'MO',32:'EQ',48:'MAT',64:'EQ'}


def _texto(b):
    # No sustituir bytes indescifrables por caracteres de reemplazo.
    try:return b.decode('cp1252')
    except UnicodeError as exc:
        raise VarianteNoContrastada('Texto de proyección IC no legible en CP1252.') from exc


def _red(n,p):
    return n.quantize(D(1).scaleb(-p),rounding=ROUND_HALF_UP)


def _equiv(a,b):
    # Solo tolerancia de representación binaria; no una tolerancia de céntimos.
    return abs(a-b)<=2*D(str(math.ulp(float(a))))


def _moneda(registros):
    r=registros.get(b'DG_MONEDA')
    if r is not None and r[0] in _MONEDAS_EUR:
        return {'iso':'EUR','aplicacion':'Euros','registro':r[0]}
    return {'iso':None,'aplicacion':None,'registro':None if r is None else r[0]}


def proyectar_presupuesto_nativo(registros,auditoria,*,decimales_metrado=2,
                                   decimales_acu=None,decimales_monto=2,decimales_pu=None,
                                   escenario_economico=None):
    """Devuelve estructura ordenada, ACU, recursos y diagnóstico de precisión.

    Trabaja sobre auditoría previamente contrastada de la MISMA instantánea.
    Para uso desde la aplicación, usar proyectar_presupuesto_archivado, que
    verifica la huella y vuelve a leer los originales. El coste candidato se
    usa cuando todos los capítulos lo exigen o tras elección explícita
    de un escenario compatible. Si ambos coinciden en totales pero no
    en PU, la ausencia de elección conserva el bloqueo. Un BC3 no
    sustituye el estado nativo. `decimales_pu` define la precisión de
    la previsualización independiente de los importes monetarios.
    """
    # La precisión del precio unitario no es necesariamente la del importe.
    # El motor actual sigue usando una sola preferencia para mostrarlos.
    pu=decimales_monto if decimales_pu is None else decimales_pu
    exigir(escenario_economico in (None,'directo','con_coste_candidato','directo_exportado_bc3'),
           'Escenario de edición no reconocido.')
    ac={'MO':4,'MAT':4,'EQ':4,'SC':4} if decimales_acu is None else dict(decimales_acu)
    exigir(set(ac)=={'MO','MAT','EQ','SC'} and
           all(type(x) is int and 0<=x<=6 for x in
               (decimales_metrado,decimales_monto,pu,*ac.values())),
           'Configuración de precisión de edición no válida.')
    with localcontext() as ctx:
        ctx.prec=60
        return _proyectar(registros,auditoria,decimales_metrado,ac,decimales_monto,pu,escenario_economico)


def _evidencia_bc3(p):
    # Contraste efectuado por el lector sobre una instantánea identificada.
    # Un cero del BC3 describe la exportación, no la activación del CI nativo.
    contraste=p.get('contraste_bc3',{})
    ci=contraste.get('configuracion',{}).get('porcentajes',{}).get('ci',{})
    if ('diferencias_estructura_y_precios' in contraste and
        not contraste['diferencias_estructura_y_precios'] and
        ci.get('bc3_declarado')==0 and ci.get('texto_bc3') not in (None,'')):
        return {'estado':'directo_exportado','ci_declarado':D(0),
                'ci_nativo_configurado':p['coste_candidato'],
                'aplicacion_nativa_demostrada':False}
    return {'estado':'sin_evidencia_directa_exportacion','aplicacion_nativa_demostrada':False}


def _escenario(p,eleccion):
    origen=p['estado'];evidencia=_evidencia_bc3(p)
    usar=origen=='coincide_con_coste_candidato'
    if origen!='indeterminado_ambos':
        exigir(eleccion is None or eleccion==('con_coste_candidato' if usar else 'directo'),
               'La elección contradice los capítulos nativos conciliados.')
        return usar,'conciliacion_nativa',evidencia
    if eleccion=='directo_exportado_bc3':
        exigir(evidencia['estado']=='directo_exportado',
               'No existe una exportación BC3 directa contrastada de esta instantánea.')
        return False,'eleccion_exportacion_bc3',evidencia
    if eleccion=='con_coste_candidato':
        exigir(all(f['precio_con_coste_candidato'] is not None for f in p['filas']),
               'El precio candidato no está determinado para todas las partidas.')
        return True,'eleccion_explicita',evidencia
    if eleccion=='directo':
        return False,'eleccion_explicita',evidencia
    return False,'nativo_indeterminado',evidencia


def _proyectar(r,a,dm,ac,dp,dpu,eleccion):
    p=a['presupuesto'];d=a['descompuestos_obra']
    base={'estado_origen':p['estado'],'moneda':_moneda(r),
          'decimales_medicion_origen':a['decimales_medicion'],
          'precisiones':{'metrado':dm,'acu':ac,'monto':dp,'pu':dpu},
          'importacion_autorizada':False}
    if p['estado'] not in ('coincide_directo','indeterminado_ambos','coincide_con_coste_candidato'):
        return {**base,'estado':'sin_presupuesto_conciliado','motivo':p.get('motivo')}
    if d['estado']!='conciliado_principal':
        return {**base,'estado':'sin_descompuestos_conciliados','motivo':d.get('motivo')}
    cs=d['conceptos'];ds=d['descompuestos'];caps={c['codigo']:c for c in p['capitulos']}
    usar_ci,procedencia_escenario,evidencia_bc3=_escenario(p,eleccion)
    problemas=[];filas=[];auxiliares={};recursos={};ocurrencias=defaultdict(list)
    colas=defaultdict(deque)
    for f in p['filas']:colas[(f['padre'],f['partida'],f['referencia'])].append(f)

    def problema(clase,codigo,**datos):
        problemas.append({'clase':clase,'codigo':codigo,**datos})

    if base['moneda']['iso'] is None:problema('moneda_no_identificada',_RAIZ)
    if dp!=2:problema('precision_monetaria_distinta',_RAIZ,origen=2,edicion=dp)

    def ficha(k):
        c=cs[k]
        return {'codigo':k,'codigo_texto':'' if k==_RAIZ else _texto(k[2:]),'descripcion':_texto(c.resumen),
                'unidad':_texto(c.unidad),'especificaciones':_texto(c.descripcion),
                'tipo_nativo':c.tipo,'precios_originales':c.precios}

    def recurso(k):
        if k not in recursos:
            f=ficha(k)
            recursos[k]={**f,'tipo':_TIPOS.get(cs[k].tipo),'precio':cs[k].precios[0],
                         'complemento_no_economico':cs[k].tipo in (112,128),
                         'naturaleza_nativa':None}
        return recursos[k]

    def acu(k):
        if k in auxiliares:return
        x=ds[k];c=cs[k];items=[];s=D(0);s_edicion=D(0)
        auxiliar={**ficha(k),'precio_directo':c.precios[0],'items':items,
                  'complementos':x['complementos']}
        auxiliares[k]=auxiliar
        for i,(l,rel) in enumerate(zip(x['filas'],c.relaciones)):
            h=rel.hijo;ch=cs[h];q=rel.rendimientos[0];pu=ch.precios[0]
            tipo=_TIPOS.get(ch.tipo)
            sub=None;unidad=_texto(ch.unidad);base_pct=None;naturaleza=None
            if ch.tipo==2:
                acu(h);sub=h;tipo='SC'
            else:
                insumo=recurso(h)
                # En la relación 2 con concepto simple tipo 0 se ha
                # corroborado una línea de naturaleza «otros»; no equivale
                # a material ni subcontrata. En otros contextos se conserva
                # el tipo desconocido sin extender esta correspondencia.
                if ch.tipo==0 and rel.tipo==2:
                    naturaleza='OTRO'
                    insumo['naturaleza_nativa']='OTRO'
                    insumo['procedencia_naturaleza']='tipo_0_en_relacion_2'
            if ch.tipo==64:
                base_pct=rel.bases_porcentaje[0]
                tipo='EQ';unidad='%prev';pu=D(0);cantidad=q*100
                if q and base_pct!=s:problema('base_porcentual_distinta',k,linea=i,hijo=h)
                calc=_red(cantidad/100*s_edicion,dp)
            else:
                cantidad=q
                if tipo is None:
                    problema('categoria_otro_no_soportada' if naturaleza=='OTRO' else
                             'tipo_recurso_sin_equivalencia',k,linea=i,hijo=h,tipo_nativo=ch.tipo)
                q_visible=_red(q,ac.get(tipo,ac['MAT']))
                if not _equiv(q,q_visible):
                    problema('precision_cantidad_acu',k,linea=i,hijo=h,origen=q,edicion=q_visible)
                pu_edicion=auxiliares[sub]['precio_edicion'] if sub is not None else pu
                calc=_red(q_visible*pu_edicion,dp)
            if calc!=l['importes'][0]:
                problema('parcial_acu_distinto',k,linea=i,hijo=h,origen=l['importes'][0],edicion=calc)
            s+=l['importes'][0];s_edicion+=calc
            items.append({'orden':i,'hijo':h,'tipo':tipo,'unidad':unidad,'subanalisis':sub,
                          'cantidad':cantidad,'rendimiento_original':q,'precio':pu,'naturaleza_nativa':naturaleza,
                          'base_porcentaje':base_pct,'parcial':l['importes'][0],
                          'parcial_edicion':calc,'tipo_relacion':rel.tipo})
        for h in x['complementos']:recurso(h)
        exigir(s==c.precios[0],'El ACU no reproduce su coste directo.')
        auxiliar['precio_edicion']=sum((l['parcial_edicion'] for l in items),D(0))
        if auxiliar['precio_edicion']!=c.precios[0]:
            problema('pu_acu_distinto',k,origen=c.precios[0],edicion=auxiliar['precio_edicion'])

    def recorrer(k,prefijo):
        cap=(leer_capitulo_historico(r[k][0]) if p.get('version_mixta') else
             leer_capitulo_v17(r[k][0],variantes_presupuesto=True))
        ancho=max(2,len(str(len(cap.relaciones))))
        for i,rel in enumerate(cap.relaciones,1):
            h=rel.hijo;item='.'.join((*prefijo,str(i).zfill(ancho)))
            if h in caps:
                filas.append({**ficha(h),'item':item,'nivel':len(prefijo)+1,'es_titulo':True,
                              'padre':k,'metrado':D(0),'precio_unitario':D(0),
                              'importe':caps[h]['declarado']})
                recorrer(h,(*prefijo,str(i).zfill(ancho)))
                continue
            cola=colas[(k,h,rel.medicion)]
            exigir(bool(cola),'Ocurrencia presupuestaria no correspondida.')
            f=cola.popleft()
            directa=f['precio_directo'];candidato=f['precio_con_coste_candidato']
            pu=candidato if usar_ci else directa
            imp=f['importe_con_coste_candidato' if usar_ci else 'importe_directo']
            exigir(pu is not None,'No consta el PU del escenario conciliado.')
            m=f['cantidad'];mv=_red(m,dm)
            if not _equiv(m,mv):problema('precision_metrado',h,item=item,origen=m,edicion=mv)
            if not _equiv(pu,_red(pu,dpu)):
                problema('precision_pu',h,item=item,origen=pu,edicion=_red(pu,dpu))
            calc=_red(mv*pu,dp)
            if calc!=imp:problema('importe_partida_distinto',h,item=item,origen=imp,edicion=calc)
            if p['estado']=='indeterminado_ambos' and candidato is not None and candidato!=directa and eleccion is None:
                problema('escenario_pu_ambiguo',h,item=item,directo=directa,candidato=candidato,
                         efecto_en_importe=f['importe_con_coste_candidato']-f['importe_directo'])
            if (p['estado']=='indeterminado_ambos' and candidato is None and
                p['coste_candidato'] and eleccion is None):
                problema('precio_candidato_no_determinado',h,item=item,directo=directa)
            ci=pu-directa
            if cs[h].tipo==2:
                acu(h)
                if ci and _red(directa*p['coste_candidato']/100,dp)!=ci:
                    problema('redondeo_coste_candidato',h,item=item,origen=ci)
                acu_edicion=auxiliares[h]['precio_edicion']
                pu_acu_edicion=acu_edicion+(_red(acu_edicion*p['coste_candidato']/100,dp) if usar_ci else D(0))
                if pu_acu_edicion!=pu:
                    problema('pu_partida_recalculado_distinto',h,item=item,origen=pu,edicion=pu_acu_edicion)
            else:
                pu_acu_edicion=pu
            ocurrencias[h].append(item)
            filas.append({**ficha(h),'item':item,'nivel':len(prefijo)+1,'es_titulo':False,
                          'padre':k,'metrado':m,'precio_unitario':pu,'importe':imp,
                          'importe_edicion':calc,'precio_unitario_recalculado':pu_acu_edicion,
                          'importe_recalculado':_red(mv*pu_acu_edicion,dp),'referencia_medicion':f['referencia'],
                          'factor_original':f['factor'],'rendimiento_original':f['rendimiento'],
                          'precio_directo':directa,'precio_candidato':candidato,
                          'coste_candidato_importe_unitario':ci,
                          'acu_codigo':h if cs[h].tipo==2 else None})
    recorrer(_RAIZ,())
    exigir(not any(colas.values()),'Quedan ocurrencias sin proyectar.')
    hojas=[f for f in filas if not f['es_titulo']]
    exigir(sum((f['importe'] for f in hojas),D(0))==p['total_declarado'],
           'La suma del presupuesto proyectado no reproduce la raíz.')
    for f in filas:
        if f['es_titulo']:
            subtotal=sum((x['importe'] for x in hojas if x['item'].startswith(f['item']+'.')),D(0))
            exigir(subtotal==f['importe'],'El subtotal proyectado no reproduce el capítulo.')
    # No incorporar descompuestos ajenos a la jerarquía como partidas nuevas.
    # Se encuentran íntegros en la instantánea, con sus referencias originales.
    return {**base,'estado':'proyeccion_con_bloqueos' if problemas else 'proyeccion_conciliada',
            'nombre':ficha(_RAIZ)['descripcion'],'raiz':ficha(_RAIZ),
            'escenario':'con_coste_candidato' if usar_ci else 'directo',
            'procedencia_escenario':procedencia_escenario,'evidencia_bc3':evidencia_bc3,
            'escenario_nativo_demostrado':p['estado']!='indeterminado_ambos',
            'coste_candidato_pct':p['coste_candidato'],
            'total_declarado':p['total_declarado'],'total_edicion':sum((f['importe_edicion'] for f in hojas),D(0)),
            'total_recalculado':sum((f['importe_recalculado'] for f in hojas),D(0)),
            'partidas':tuple(filas),'acus':auxiliares,'recursos':recursos,
            'ocurrencias':{k:tuple(v) for k,v in ocurrencias.items()},
            'descompuestos_no_proyectados':tuple(sorted(set(ds)-set(auxiliares))),
            'problemas':tuple(problemas),'pie_configurado_no_aplicado':p['configuracion']}


def proyectar_presupuesto_archivado(conn,iid,**precisiones):
    x=releer_estado_nativo(conn,iid)
    exigir(x['coincide_auditoria_archivada'],'La auditoría archivada no coincide.')
    return {'instantanea_id':iid,'huella_registros':x['huella_registros'],
            **proyectar_presupuesto_nativo(x['registros'],x['auditoria'],**precisiones)}


def contrastar_motor_edicion(proyeccion,motor):
    """Contrasta la proyección contra las funciones de cálculo de la app.

    El motor (core.database) usa su configuración ACTIVA. No se modifica
    ninguna precisión global. Tampoco se ignoran diferencias por tolerancia.
    """
    x=proyeccion
    exigir('partidas' in x,'No hay presupuesto proyectado.')
    conf=x['precisiones']
    exigir(motor.get_decimales_metrado()==conf['metrado'] and
           motor.get_decimales_ppto()==conf['monto'] and
           all(motor.get_decimales_cant_acu(t)==n for t,n in conf['acu'].items()),
           'La precisión activa cambió después de la proyección.')
    problemas=[];precios={};lineas={};otros=[]
    def diferencia(codigo,clase,origen,calculado,**datos):
        if origen!=calculado:
            problemas.append({'codigo':codigo,'clase':clase,'origen':origen,
                               'calculado':calculado,**datos})

    def calcular_acu(k):
        if k in precios:return precios[k]
        a=x['acus'][k]
        src=[]
        for l in a['items']:
            # No inventar el tipo desconocido; se descarta la prueba del
            # motor de ese ACU, y por dependencia la de los padres.
            tipo=l['tipo']
            if tipo is None:
                if l.get('naturaleza_nativa')!='OTRO':
                    precios[k]=None;return None
                # Solo cálculo de importes: el motor trata los tipos no
                # clasificados con la precisión de MAT. En esta proyección
                # las bases porcentuales son siempre encadenadas, no por
                # categoría; no se autoriza el alta del recurso como MAT.
                tipo='OTRO'
                otros.append((k,l['hijo'],l['orden']))
            pu=l['precio']
            if l['subanalisis'] is not None:
                pu=calcular_acu(l['subanalisis'])
                if pu is None:precios[k]=None;return None
            src.append({'tipo':tipo,'unidad':l['unidad'],'cantidad':float(l['cantidad']),
                        'precio':float(pu),'desperdicio':0})
        lineas[k]=src
        pu=D(str(motor._pu_desde_items(src)))
        precios[k]=pu
        diferencia(k,'motor_pu_directo',a['precio_directo'],pu)
        return pu

    for k in x['acus']:calcular_acu(k)
    total=D(0);total_comprobado=True;n=0
    for f in x['partidas']:
        if f['es_titulo']:continue
        k=f['acu_codigo'];pu=f['precio_unitario']
        if k is not None:
            pu=precios[k]
            if pu is None:total_comprobado=False;continue
            if x['escenario']=='con_coste_candidato':
                ci={'tipo':'EQ','unidad':'%ci_prev','precio':0,
                    'cantidad':float(x['coste_candidato_pct']),'desperdicio':0}
                pu=D(str(motor._pu_desde_items([*lineas[k],ci])))
            diferencia(f['codigo'],'motor_pu_partida',f['precio_unitario'],pu,item=f['item'])
        imp=D(str(motor.parcial_wysiwyg(float(f['metrado']),float(pu))))
        total+=imp;n+=1
        diferencia(f['codigo'],'motor_importe_partida',f['importe'],imp,item=f['item'])
    if total_comprobado:
        diferencia(_RAIZ,'motor_total_presupuesto',x['total_declarado'],total)
    return {'estado':('incompleto_tipo_nativo' if not total_comprobado else
                      'diferencia' if problemas else
                      'conciliado_con_otros_no_persistibles' if otros else 'conciliado'),
            'otros_no_persistibles':tuple(otros),
            'partidas_comprobadas':n,'acus_comprobados':sum(v is not None for v in precios.values()),
            'total':total if total_comprobado else None,'problemas':tuple(problemas),
            'importacion_autorizada':False}


def proyectar_presupuesto_archivado_en_aplicacion(iid,*,escenario_economico=None):
    """Previsualización de la importación con la precisión activa del programa."""
    from core import database as motor
    conn=motor.get_db()
    try:
        x=proyectar_presupuesto_archivado(conn,iid,
            decimales_metrado=motor.get_decimales_metrado(),
            decimales_monto=motor.get_decimales_ppto(),escenario_economico=escenario_economico,
            decimales_acu={t:motor.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC')})
        if 'partidas' in x:x['contraste_motor']=contrastar_motor_edicion(x,motor)
        return x
    finally:
        conn.close()
