# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección editable PZH de precios declarados, con contraste documental.

Variante experimental de presupuesto sin certificación activa. No sustituye
la vía estricta: exige identidad, cantidades, jerarquía, fases de presupuesto
y toda la planilla contrastadas. Solo se activa una descomposición que puede
reproducir el motor editable; los otros grupos y el PZH/BC3 íntegro se archivan.
"""
from collections import defaultdict
import hashlib
from dataclasses import asdict
from decimal import Decimal as D

from core.auditoria_patrones_presto import auditar_tabla_fases_pzh
from core.contraste_bases_porcentuales_pzh import contrastar_bases_porcentuales
from core.contraste_detalle_medicion_pzh import contrastar_detalle_medicion
from core.contraste_precios_pzh import _conceptos_bc3
from core.importes_certificados_pzh import auditar_conceptos_economicos_pzh
from core.mediciones_pzh import auditar_mediciones_pzh, leer_certificaciones_pzh
from core.pie_pzh_auditoria import auditar_pie_pzh
from core.relaciones_pzh import auditar_relaciones_pzh
from core.proyecto_pzh_ampliado import (FilaPZH, InsumoPZH, VistaPZHAmpliada,
    _red, _clase, _texto, _jsonable, _linea_medicion_simple)


def _precision():
    from core import database as db
    if (db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=2
            or any(db.get_decimales_cant_acu(t)!=4 for t in ('MO','EQ','MAT','SC'))):
        raise ValueError('Precisión activa incompatible (2/2/4).')


def _comprobar_intercambio(bc3,raiz):
    # Alcance documental de la variante histórica ensayada: no aplicar
    # estas precisiones ni moneda a otro dialecto por similitud.
    ks=[l.split(b'|') for l in bc3.splitlines() if l.startswith(b'~K|')]
    if ks!=[[b'~K', b'\\2\\2\\3\\2\\2\\2\\2\\EUR\\', b'0', b'']]:
        raise ValueError('Registro K no contrastado en modalidad declarada.')
    roots=[l.split(b'|')[1] for l in bc3.splitlines() if l.startswith(b'~C|')
           and l.split(b'|')[1].endswith(b'##')]
    if roots!=[raiz+b'##']:
        raise ValueError('Raíz BC3 distinta o no unívoca.')


def _tipos_bc3(bc3):
    """Campo de naturaleza explícito; no inferirlo del código o texto."""
    tipos={}
    for l in bc3.splitlines():
        if not l.startswith(b'~C|'):
            continue
        p=l.split(b'|')
        if len(p)<8 or p[6] not in (b'0',b'1',b'2',b'3'):
            raise ValueError('Naturaleza BC3 no contrastada.')
        tipos[p[1].rstrip(b'#')]=p[6]
    return tipos


_CONDICIONES_CERO={
    'cantidad_porcentual_ausente_base_cero',
    'cantidad_nativa_ausente_bc3_cero',
    'precio_nativo_ausente_bc3_cero',
}


def _acu_editable(k, grupos_nativos, filas_contrastadas, por_hijo, cs, contraste,
                  *, tipos_bc3=None):
    """Proyección conservadora. La ampliación documental es voluntaria."""
    ampliado=tipos_bc3 is not None
    if (contraste.estado!='conciliada' and not
        (ampliado and contraste.estado=='conciliada_condicionada'
         and set(contraste.condiciones)<=_CONDICIONES_CERO
         and cs[k].precio is not None)):
        return (),contraste.estado
    tipos={b'\x06':'MO',b'\x07':'EQ',b'\x08':'MAT'}
    naturalezas={b'\x06':b'1',b'\x07':b'2',b'\x08':b'3'}
    ls=[]
    for x in filas_contrastadas:
        r=por_hijo[x.hijo];c=cs[x.hijo]
        proyeccion=[]
        if x.condiciones or x.precio_nativo is None or x.cantidad_nativa is None:
            if not ampliado or set(x.condiciones)-_CONDICIONES_CERO:
                return (),'datos_nativos_ausentes'
            if (x.precio_nativo is None and (x.precio_bc3!=0 or
                'precio_nativo_ausente_bc3_cero' not in x.condiciones)):
                return (),'precio_ausente_no_contrastado'
            if x.cantidad_nativa is None:
                if x.mascara is None:
                    if x.cantidad_bc3!=0 or x.estado!='cantidad_ausente_bc3_cero':
                        return (),'cantidad_ausente_no_contrastada'
                elif x.base!=0 or x.estado!='porcentaje_base_cero_cantidad_ausente':
                    return (),'base_ausente_no_contrastada'
            proyeccion.extend(x.condiciones)
        if x.hijo in grupos_nativos:
            return (),'auxiliar_anidado'
        if x.mascara is not None:
            if (x.mascara not in (b'',b'D') or x.precio_nativo is None
                or x.precio_nativo!=_red(x.precio_nativo)
                or (ampliado and tipos_bc3.get(x.hijo)!=b'0')):
                return (),'mascara_o_tasa_no_representable'
            unidad=('%prev3:D' if x.mascara==b'D' else
                    '%ci_prev3' if x.hijo==b'%CI' else '%prev3')
            tipo='SC';cantidad=_red(x.precio_nativo)
        else:
            clase=_clase(c);tipo=tipos.get(clase);unidad=_texto(c.unidad)
            if ampliado:
                if tipo and tipos_bc3.get(x.hijo)!=naturalezas[clase]:
                    return (),'naturaleza_bc3_discrepante'
                if tipo is None and clase in (b'\x05',b'\x09') and tipos_bc3.get(x.hijo)==b'0':
                    # Mismo destino que una hoja BC3 de tipo 0: MAT como
                    # categoría provisional, jamás inferencia de naturaleza.
                    tipo='MAT'
                    proyeccion.append('tipo0_hoja_material_convencion_bc3')
                if unidad.startswith('%') and tipo and b'%' not in x.hijo:
                    # Unidad ordinaria de un recurso con precio propio.
                    # Evitar que el motor la interprete como porcentaje.
                    unidad=f'ud ({unidad})'
                    proyeccion.append('unidad_porcentual_ordinaria_bc3')
            if tipo is None or unidad.startswith('%'):
                return (),'recurso_no_representable'
            cantidad=_red(x.cantidad_hipotesis,3)
        precio=_red(x.precio_nativo) if x.precio_nativo is not None else D('0.00')
        ls.append(InsumoPZH(r.identificador,x.hijo,tipo,unidad,cantidad,
                            precio,x.parcial_hipotesis,tuple(proyeccion)))
    # Ejecutar la misma aritmética que al guardar, con el código nativo.
    # No basta con copiar parciales de la evidencia.
    from core import database as db
    items=[{'unidad':x.unidad,'tipo':x.tipo,'cantidad':float(x.cantidad),
            'precio':float(x.precio),'codigo_recurso':_texto(x.codigo)}
           for x in ls]
    for it in items:
        it['parcial']=(0.0 if it['unidad'].startswith('%') else
            db._rn(db.cantidad_efectiva(it['cantidad'],0,it['tipo'])*it['precio'],2))
    parcial=[x.parcial for x in ls]
    if (_red(D(str(db._pu_desde_items(items))))!=_red(cs[k].precio)
            or _red(D(str(db.porcentajes_encadenados(items,0))))!=_red(cs[k].precio)
            or [_red(D(str(it['parcial']))) for it in items]!=parcial):
        return (),'calculo_destino_no_equivalente'
    return tuple(ls),None


def modelo_declarado(datos,bc3,*,habilitar_acu_documentados=False,habilitar_planillas_pzh=False):
    _precision()
    pie=auditar_pie_pzh(datos);raiz=pie.raiz
    _comprobar_intercambio(bc3,raiz)
    conceptos=auditar_conceptos_economicos_pzh(datos)
    cs={c.codigo:c for c in conceptos}
    ref=_conceptos_bc3(bc3)
    tipos_bc3=_tipos_bc3(bc3) if habilitar_acu_documentados else None
    if len(cs)!=len(conceptos) or set(cs)!=set(ref) or raiz not in cs or _clase(cs[raiz])!=b'\x04':
        raise ValueError('Identidad PZH/BC3 no unívoca.')
    for k,c in cs.items():
        p=ref[k][2]
        if (ref[k][:2]!=(c.unidad or b'',c.resumen or b'') or p is None
                or (p!=0 if c.precio is None else _red(c.precio)!=_red(p))):
            raise ValueError('Identidad o precio PZH/BC3 no conciliado.')
    auditadas=auditar_relaciones_pzh(datos)
    if any(tag not in (29,31) for a in auditadas for tag,_ in a.campos_opacos):
        raise ValueError('Anotación de relación fuera de la variante declarada probada.')
    rs=tuple(a.relacion for a in auditadas)
    calculo=contrastar_bases_porcentuales(conceptos,rs,bc3,decimales_cantidad=3)
    permitidos={'conciliada','conciliada_condicionada','precio_padre_distinto_de_suma'}
    if (calculo['grupos_no_univocos'] or calculo['grupos_solo_bc3']
            or set(calculo['estados_grupos'])-permitidos
            or any(x.parcial_hipotesis is None for x in calculo['relaciones'])):
        raise ValueError('Relaciones o bases PZH/BC3 no conciliadas.')
    grupos=defaultdict(list); calc_por_padre=defaultdict(list)
    for r in rs:grupos[r.padre].append(r)
    for x in calculo['relaciones']:calc_por_padre[x.padre].append(x)
    cg={g.padre:g for g in calculo['grupos']}
    cr={(x.padre,x.hijo):x for x in calculo['relaciones']}
    medidas=auditar_mediciones_pzh(datos)
    fases=auditar_tabla_fases_pzh(datos)
    certificados=leer_certificaciones_pzh(datos)
    if certificados or any(f.fase not in (1,97) for f in fases):
        raise ValueError('Fases de ejecución fuera de la variante declarada probada.')
    detalle=contrastar_detalle_medicion(conceptos,rs,medidas,fases,bc3)
    c=detalle['conteos'];n=detalle['grupos_pzh']
    if (n!=detalle['grupos_bc3'] or c.get('detalle_exacto',0)!=n
            or c.get('total_hipotesis_conciliado',0)!=n
            or c.get('cantidad_relacion_conciliada',0)+c.get('cantidad_ausente_frente_a_cero_sin_dimensiones',0)!=n
            or c.get('fase_presupuesto_corroborada',0)+c.get('fase_sin_cantidad_corroborada',0)!=n):
        raise ValueError('Medición o fase de presupuesto no conciliada.')
    por_parte=defaultdict(list)
    for a in medidas:por_parte[a.medicion.padre,a.medicion.hijo].append(a)
    if set(por_parte)!={(f.padre,f.hijo) for f in fases if f.fase==1}:
        raise ValueError('Fase de presupuesto ajena a una medición.')
    detalle_por_parte={g[0]:g for g in detalle['grupos']}

    filas=[];capitulos={raiz};condiciones=[]
    def recorrer(padre,ruta):
        if (len(ruta)>=8 or padre not in grupos or cg[padre].estado not in
                ('conciliada','conciliada_condicionada')):
            raise ValueError('Capítulo vacío, profundo o no conciliado.')
        total=D(0)
        for i,r in enumerate(sorted(grupos[padre],key=lambda x:x.orden),1):
            k=(padre,r.hijo);x=cr[k];c=cs[r.hijo];titulo=_clase(c)==b'\x04'
            if (_clase(c) not in (b'\x04',b'\x05') or x.mascara is not None
                    or x.cantidad_hipotesis is None or x.cantidad_hipotesis!=_red(x.cantidad_hipotesis)):
                raise ValueError('Partida no representable a dos decimales.')
            q=x.cantidad_hipotesis
            if (r.cantidad_presupuesto is None and (titulo or q!=0 or k not in detalle_por_parte
                    or detalle_por_parte[k][1] is not None or detalle_por_parte[k][2]!=0
                    or any(a.medicion.parcial is not None for a in por_parte[k]))):
                raise ValueError('Cantidad ausente sin contraste de medición a cero.')
            if r.cantidad_presupuesto is not None and r.cantidad_presupuesto!=q:
                raise ValueError('Cantidad de presupuesto requiere otro redondeo.')
            if c.precio is None and (titulo or q!=0 or ref[r.hijo][2]!=0):
                raise ValueError('Precio de presupuesto ausente sin contraste a cero.')
            p=_red(c.precio) if c.precio is not None else D('0.00')
            sub=ruta+(i,);pos=len(filas);filas.append(None)
            if titulo:
                if r.hijo in capitulos or q!=1:
                    raise ValueError('Capítulo repetido, cíclico o ponderado.')
                capitulos.add(r.hijo)
                importe=recorrer(r.hijo,sub)
                if importe!=p:raise ValueError('Capítulo no conciliado.')
            else:importe=_red(q*p)
            if importe!=x.parcial_hipotesis:
                raise ValueError('Importe jerárquico no conciliado.')
            filas[pos]=FilaPZH(sub,r.identificador,padre,r.hijo,titulo,q,p,importe)
            if x.condiciones:
                condiciones.append({'relacion':r.identificador,'codigo':r.hijo,
                    'cantidad_nativa':r.cantidad_presupuesto,'precio_nativo':c.precio,
                    'cantidad_proyectada':q,'precio_proyectado':p,'condiciones':x.condiciones})
            total+=importe
        return total
    pem=recorrer(raiz,())
    if (cs[raiz].precio is None or pem!=_red(cs[raiz].precio)
            or capitulos!={k for k in cs if _clase(cs[k])==b'\x04'}):
        raise ValueError('PEM o alcance jerárquico no conciliado.')
    partes={(f.padre,f.codigo):f for f in filas if not f.titulo}
    if len(partes)!=sum(not f.titulo for f in filas) or set(por_parte)!=set(partes):
        raise ValueError('Ocurrencia de medición ambigua o fuera del presupuesto.')

    if any((f.padre,f.hijo) not in partes for f in fases if f.fase==97):
        raise ValueError('Fase auxiliar ajena a una partida del presupuesto.')

    acus=[];archivados=[]
    for k in sorted({f.codigo for f in partes.values()}):
        if k not in grupos:continue
        ls,motivo=_acu_editable(k,grupos,calc_por_padre[k],{r.hijo:r for r in grupos[k]},cs,cg[k],tipos_bc3=tipos_bc3)
        if motivo:archivados.append((k,motivo))
        else:acus.append((k,ls))
    from core.partidas_ops import CAMPOS_PLANILLA, parcial_fila, total_planilla
    editables=[];med_arch=[];planillas_pzh=[]
    for k,ls in sorted(por_parte.items()):
        vals=[];motivo=None
        for a in ls:
            m=a.medicion
            if m.unidades is None and m.parcial is not None:
                motivo='unidades_ausentes_con_dimensiones';break
            linea,motivo=_linea_medicion_simple(a)
            if motivo:break
            vals.append(linea)
        if motivo is None:
            planilla=[dict(zip(CAMPOS_PLANILLA,(None,
                None if dims[0] is None else float(dims[0]),None,
                *(None if x is None else float(x) for x in dims[1:]))))
                for _,_,dims,_ in vals]
            if ([D(str(parcial_fila(x))) for x in planilla]!=[v[3] for v in vals]
                    or D(str(total_planilla(planilla)))!=partes[k].cantidad):
                motivo='calculo_planilla_destino_no_equivalente'
        if motivo and habilitar_planillas_pzh:
            from core.planilla_nativa_pzh import preparar_planilla_pzh
            try:
                planilla=preparar_planilla_pzh(ls,partes[k].cantidad)
            except ValueError:
                pass # Mantener archivado cualquier grupo no representable.
            else:
                planillas_pzh.append((k,planilla));continue
        if motivo:med_arch.extend((a.medicion.identificador,motivo) for a in ls)
        else:editables.append((k,tuple(vals)))
    v=VistaPZHAmpliada(datos,bc3,raiz,pem,tuple(filas),tuple(acus),
       tuple(archivados),tuple(editables),tuple(med_arch),pie,0,
       politica_precios='declarados',habilitar_acu_documentados=habilitar_acu_documentados,
       habilitar_planillas_pzh=habilitar_planillas_pzh,planillas_pzh=tuple(planillas_pzh))
    traza={'conceptos_pzh':_jsonable([asdict(c) for c in conceptos]),
        'relaciones_pzh':_jsonable([{'padre':r.padre,'hijo':r.hijo,
            'identificador':r.identificador,'orden':r.orden,'secundario':r.identificador_secundario,
            'seleccionada':r.seleccionada,'campos':dict(r.campos),
            'sufijo_opaco':a.sufijo_opaco,'campos_opacos':a.campos_opacos} for r,a in zip(rs,auditadas)]),
        'mediciones_pzh':_jsonable([asdict(a) for a in medidas]),
        'fases_pzh':_jsonable([asdict(f) for f in fases]),
        'certificaciones_pzh':[],
        'condiciones_presupuesto':_jsonable(condiciones),
        'contraste_bases':_jsonable([asdict(x) for x in calculo['relaciones']]),
        'contraste_grupos':_jsonable([asdict(g) for g in calculo['grupos']]),
        'contraste_mediciones':_jsonable(detalle),
        'anotaciones_no_activadas':True,
        'tipos_bc3_documentados':_jsonable([{'codigo':k,'tipo':tipo} for k,tipo in sorted(tipos_bc3.items())]) if tipos_bc3 is not None else []}
    return v,cs,traza

def recuperar_fuentes_pzh_declarado(conn, proyecto):
    """Recuperar los dos originales verificados y su mapa de procedencia."""
    from core.proyecto_moderno_simple import recuperar_fuente_moderno
    original, mapa = recuperar_fuente_moderno(conn, proyecto)
    if (mapa.get('formato_origen') != 'PZH'
            or mapa.get('politica_precios') != 'declarados'):
        raise ValueError('El proyecto no corresponde a la modalidad declarada PZH.')
    r = conn.execute('SELECT bc3,sha256 FROM proyectos_nativos_contrastes WHERE proyecto_id=?',
                     (proyecto,)).fetchone()
    if (r is None or hashlib.sha256(r[0]).hexdigest() != r[1]
            or r[1] != mapa.get('sha256_bc3_contraste')):
        raise ValueError('BC3 de contraste inexistente o alterado.')
    return original, r[0], mapa
