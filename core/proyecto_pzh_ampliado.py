# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación PZH ampliada, voluntaria y limitada a partidas conciliadas.

No sustituye el lector estricto. Conserva el PZH/BC3 íntegro y el mapa de
campos originales. Solo activa grupos cuyo cálculo es reproducible; las
certificaciones y los auxiliares anidados siguen fuera del modelo activo.
"""
from collections import defaultdict
from dataclasses import dataclass, asdict
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json

from core.contraste_factor_pzh import (_descomposiciones,
    contrastar_factores_y_cantidades)
from core.contraste_precios_pzh import _conceptos_bc3
from core.importes_certificados_pzh import auditar_conceptos_economicos_pzh
from core.mediciones_pzh import auditar_mediciones_pzh, leer_certificaciones_pzh
from core.pie_pzh_auditoria import auditar_pie_pzh
from core.relaciones_pzh import auditar_relaciones_pzh


def _red(v, n=2):
    return v.quantize(D(1).scaleb(-n), rounding=ROUND_HALF_UP)


def _jsonable(v):
    if isinstance(v, bytes): return v.hex()
    if isinstance(v, D): return str(v)
    if isinstance(v, dict): return {str(k): _jsonable(x) for k,x in v.items()}
    if isinstance(v, (list, tuple)): return [_jsonable(x) for x in v]
    return v


@dataclass(frozen=True)
class FilaPZH:
    ruta: tuple
    relacion: int
    padre: bytes
    codigo: bytes
    titulo: bool
    cantidad: D
    precio: D
    importe: D


@dataclass(frozen=True)
class InsumoPZH:
    relacion: int
    codigo: bytes
    tipo: str
    unidad: str
    cantidad: D
    precio: D
    parcial: D
    proyeccion: tuple = ()


@dataclass(frozen=True)
class VistaPZHAmpliada:
    original: bytes
    bc3: bytes
    raiz: bytes
    pem: D
    filas: tuple
    acus: tuple
    acus_archivados: tuple
    mediciones: tuple
    mediciones_archivadas: tuple
    pie: object
    certificaciones_archivadas: int
    habilitar_redondeo_final: bool = False
    redondeo_final: tuple = ()
    marcas_medicion_incluidas: tuple = ()
    politica_precios: str = "estrictos"
    habilitar_acu_documentados: bool = False
    habilitar_planillas_pzh: bool = False
    planillas_pzh: tuple = ()


def _clase(c):
    return dict(c.campos_previos).get(2)


def _texto(x):
    return (x or b'').decode('cp1252')


def _dim_editable(v):
    """La Hoja de Metrados muestra hasta 10 decimales en las dimensiones,
    independientemente de los decimales del parcial. La representación
    debe sobrevivir también al parseo de la celda en euros.
    """
    if v is None:
        return True
    from utils.formatting import fmt_doc, parse_num_opt
    if not v.is_finite() or abs(v)>D('1e15'):
        return False
    f=float(v)
    dec=2
    while dec<10 and round(f,dec)!=f:
        dec+=1
    return (v==_red(v,dec) and D(str(f))==v
            and parse_num_opt(fmt_doc(f,dec,moneda='Euros'), 'Euros')==f)


def _linea_medicion_simple(a, *, admitir_marca=False):
    """Proyección de una línea sin fórmula; la marca exige contraste del grupo. None en el estado se
    conserva en la procedencia. No se convierte en estado 1. La aceptación
    definitiva de la línea exige grupo y detalle BC3 completos.
    """
    m=a.medicion
    dims=(m.unidades,m.longitud,m.anchura,m.altura)
    if a.marca not in ((0,1) if admitir_marca else (0,)) or a.referencia is not None:
        return None,'marca_o_referencia'
    if (m.fase!=1 or m.estado not in (None,1) or m.indicador is not None
            or m.valor_auxiliar is not None or m.texto_auxiliar is not None):
        return None,'campo_medicion_no_contrastado'
    comentario=_texto(m.comentario)
    if comentario.strip()!=comentario:
        return None,'comentario_no_representable'
    if m.parcial is None:
        # El destino guarda cero únicamente como contribución de una línea
        # de comentario. Las cuatro dimensiones siguen siendo NULL.
        if not comentario:
            return None,'linea_vacia'
        parcial=D('0.00')
    else:
        if not all(_dim_editable(d) for d in dims):
            return None,'precision_dimensional'
        parcial=_red(m.parcial)
    return (m.identificador,comentario,dims,parcial),None


def _modelo(datos, bc3, *, habilitar_redondeo_final=False, politica_precios="estrictos",
            habilitar_acu_documentados=False,habilitar_planillas_pzh=False):
    with localcontext() as ctx:
        ctx.prec = 64
        if politica_precios=="declarados":
            if habilitar_redondeo_final:
                raise ValueError('La modalidad declarada no activa redondeo final.')
            from core.proyecto_pzh_declarado import modelo_declarado
            return modelo_declarado(datos,bc3,habilitar_acu_documentados=habilitar_acu_documentados,
                                    habilitar_planillas_pzh=habilitar_planillas_pzh)
        if habilitar_acu_documentados or habilitar_planillas_pzh:
            raise ValueError('Las ampliaciones documentales requieren precios declarados.')
        if politica_precios!="estrictos":
            raise ValueError('Política de precios PZH no válida.')
        return _modelo_preciso(datos, bc3, habilitar_redondeo_final=habilitar_redondeo_final)


def _modelo_preciso(datos, bc3, *, habilitar_redondeo_final=False):
    pie = auditar_pie_pzh(datos)
    raiz = pie.raiz
    conceptos = auditar_conceptos_economicos_pzh(datos)
    cs = {c.codigo:c for c in conceptos}
    auditadas = auditar_relaciones_pzh(datos)
    # Las anotaciones terminales de revisión se han contrastado como
    # bytes, pero aún no se conoce su posible efecto en la activación
    # de partidas. No habilitar esa variante por un cierre monetario.
    if any(tag in (29,31) for a in auditadas for tag,_ in a.campos_opacos):
        raise ValueError('Anotaciones de relación pendientes de contraste económico.')
    rs = [a.relacion for a in auditadas]
    ref = _conceptos_bc3(bc3)
    if len(cs)!=len(conceptos) or _clase(cs[raiz])!=b'\x04' or set(cs)!=set(ref):
        raise ValueError('Identidad PZH/BC3 no unívoca.')
    if any(ref[k][:2]!=(c.unidad or b'',c.resumen or b'') or
           c.precio is None or ref[k][2] is None or
           _red(c.precio)!=_red(ref[k][2]) for k,c in cs.items()):
        raise ValueError('Precio PZH/BC3 no conciliado.')
    contraste = contrastar_factores_y_cantidades(conceptos,rs,bc3,
                                                decimales_cantidad_bc3=3)
    permitidos = {'conciliado','cantidad_redondeada_bc3',
                  'porcentaje_base_precedente_conciliada'}
    if set(contraste['estados'])-permitidos or contraste['padres_solo_bc3']:
        raise ValueError('Descomposición PZH/BC3 no conciliada.')
    grupos = defaultdict(list)
    for r in rs: grupos[r.padre].append(r)
    filas = []
    capitulos = {raiz}
    def recorrer(padre, ruta):
        if len(ruta)>=8 or not grupos[padre]:
            raise ValueError('Capítulo vacío o profundo.')
        total = D(0)
        for i,r in enumerate(sorted(grupos[padre],key=lambda x:x.orden),1):
            c = cs[r.hijo]; titulo = _clase(c)==b'\x04'
            q = r.cantidad_presupuesto; p = _red(c.precio)
            if (q is None or q!=_red(q) or r.campos.get(13,D(1))!=1 or
                    _clase(c) not in (b'\x04',b'\x05')):
                raise ValueError('Partida no representable a dos decimales.')
            sub = ruta+(i,); pos=len(filas); filas.append(None)
            if titulo:
                if r.hijo in capitulos or q!=1:
                    raise ValueError('Capítulo repetido, cíclico o ponderado.')
                capitulos.add(r.hijo)
                importe = recorrer(r.hijo,sub)
                if importe!=p: raise ValueError('Capítulo no conciliado.')
            else:
                importe = _red(q*p)
            filas[pos] = FilaPZH(sub,r.identificador,padre,r.hijo,titulo,q,p,importe)
            total += importe
        return total
    pem = recorrer(raiz,())
    if pem!=_red(cs[raiz].precio):
        raise ValueError('PEM no conciliado.')
    partes={(f.padre,f.codigo):f for f in filas if not f.titulo}
    if len(partes)!=sum(not f.titulo for f in filas):
        raise ValueError('Ocurrencia de medición ambigua.')

    # Orden del intercambio exclusivamente para la base porcentual.
    # No se inventan los recursos de auxiliares anidados.
    ref_d = _descomposiciones(bc3)
    acus = []; archivados = []
    tipos = {b'\x06':'MO',b'\x07':'EQ',b'\x08':'MAT'}
    for k in sorted({f.codigo for f in partes.values()}):
        if not grupos[k]: continue
        por_hijo = {r.hijo:r for r in grupos[k]}
        base = D(0); ls = []; motivo = None
        for h,_,_ in ref_d[k]:
            r = por_hijo[h]; c = cs[h]
            factor = r.campos.get(13,D(1)); q = r.cantidad_presupuesto
            p = _red(c.precio); parcial = _red(factor*q*c.precio)
            if grupos[h]:
                motivo = 'auxiliar_anidado'; break
            if h.startswith(b'%') and c.unidad==b'%':
                if c.precio!=p or _red(base*p/100)!=parcial:
                    motivo = 'base_porcentual_no_equivalente'; break
                tipo,unidad,cantidad = 'SC','%prev',p
            else:
                tipo = tipos.get(_clase(c))
                unidad = _texto(c.unidad)
                cantidad = factor*q
                if (tipo is None or unidad.startswith('%') or
                        _red(_red(cantidad,4)*p)!=parcial):
                    motivo = 'recurso_o_precision_no_representable'; break
            ls.append(InsumoPZH(r.identificador,h,tipo,unidad,cantidad,p,parcial))
            base += parcial
        if motivo or base!=_red(cs[k].precio):
            archivados.append((k,motivo or 'pu_no_conciliado'))
        else:
            acus.append((k,tuple(ls)))

    # Además de la suma interna, las líneas editables deben corresponder
    # al intercambio (dimensiones, comentario, total y ausencia de fórmula).
    from core.bc3_importer import leer_bc3
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'contraste.bc3'; path.write_bytes(bc3)
        medidas_bc3=leer_bc3(str(path))['mediciones']
    ref_m=defaultdict(list)
    for m in medidas_bc3:
        ref_m[m['padre'].encode('cp1252'),m['hijo'].encode('cp1252')].append(m)
    medidas = auditar_mediciones_pzh(datos)
    por_parte = defaultdict(list)
    for a in medidas:
        m=a.medicion; por_parte[m.padre,m.hijo].append(a)
    editables=[]; med_arch=[]; redondeo_final=[]; marcas_incluidas=[]
    for k,ls in sorted(por_parte.items()):
        vals=[]; motivo=None
        if k not in partes: motivo='fuera_presupuesto'
        for a in ls:
            linea,error=_linea_medicion_simple(a,admitir_marca=True)
            if error:
                motivo=motivo or error
                break
            vals.append(linea)
        modo_final=False
        if motivo is None and sum((x[3] for x in vals),D(0))!=partes[k].cantidad:
            # La planilla debe acreditar un modo distinto: productos brutos
            # completos, redondeo único al final y correspondencia BC3.
            # No se escoge esta política si la modalidad ordinaria concilia.
            brutos=[a.medicion.parcial if a.medicion.parcial is not None else D(0) for a in ls]
            if (habilitar_redondeo_final and _red(sum(brutos,D(0)))==partes[k].cantidad
                    and all(b==_red(b,10) and b==D(str(float(b))) for b in brutos)):
                vals=[(*x[:3],b) for x,b in zip(vals,brutos)]
                modo_final=True
            else:
                motivo='suma_no_equivalente'
        # No se interpreta la función del indicador 1. Se puede proyectar
        # su contribución económica solo cuando el total documentado exige
        # incluirla: si omitir las líneas marcadas da el mismo total, la
        # semántica de la marca no queda corroborada.
        marcadas=[a for a in ls if a.marca==1]
        if motivo is None and marcadas:
            sin_marca=sum((x[3] for x,a in zip(vals,ls) if not a.marca),D(0))
            if modo_final:sin_marca=_red(sin_marca)
            if sin_marca==partes[k].cantidad:
                motivo='marca_sin_contribucion_distinguible'
        if motivo is None:
            refs=ref_m[k]
            if len(refs)!=1 or D(str(refs[0]['total']))!=partes[k].cantidad:
                motivo='medicion_bc3_no_equivalente'
            else:
                try:
                    lineas=refs[0]['lineas']
                    if any(len(x)!=6 or x[0] for x in lineas):
                        raise ValueError('Fórmula de contraste.')
                    ref_vals=[(x[1],tuple(D(z.replace(',','.')) if z else None
                                         for z in x[2:])) for x in lineas]
                    if ref_vals!=[(x[1],x[2]) for x in vals]:
                        motivo='medicion_bc3_no_equivalente'
                except (ValueError,InvalidOperation):
                    motivo='medicion_bc3_no_equivalente'
        if motivo: med_arch.extend((a.medicion.identificador,motivo) for a in ls)
        else:
            editables.append((k,tuple(vals)))
            if modo_final:redondeo_final.append(k)
            marcas_incluidas.extend(a.medicion.identificador for a in marcadas)
    certificados=leer_certificaciones_pzh(datos)
    vista=VistaPZHAmpliada(datos,bc3,raiz,pem,tuple(filas),tuple(acus),
       tuple(archivados),tuple(editables),tuple(med_arch),pie,len(certificados),
       habilitar_redondeo_final,tuple(redondeo_final),tuple(marcas_incluidas))
    traza = {'conceptos_pzh':_jsonable([asdict(c) for c in conceptos]),
        'relaciones_pzh':_jsonable([{'padre':r.padre,'hijo':r.hijo,
            'identificador':r.identificador,'orden':r.orden,
            'secundario':r.identificador_secundario,'seleccionada':r.seleccionada,
            'campos':dict(r.campos),'sufijo_opaco':a.sufijo_opaco,
            'campos_opacos':a.campos_opacos} for r,a in zip(rs,auditadas)]),
        'contraste_factores':_jsonable(contraste['estados']),
        'mediciones_pzh':_jsonable([asdict(a) for a in medidas]),
        'certificaciones_pzh':_jsonable([asdict(m) for m in certificados])}
    return vista,cs,traza


def preparar_proyecto_pzh_ampliado(datos,bc3,*,habilitar_redondeo_final=False,
                                   politica_precios="estrictos",habilitar_acu_documentados=False,
                                   habilitar_planillas_pzh=False):
    """Vista previa; el modo final es voluntario mientras la interfaz no
    permita seleccionar y editar expresamente esa política de cálculo."""
    if any(type(x) is not bool for x in (habilitar_redondeo_final,habilitar_acu_documentados,habilitar_planillas_pzh)):
        raise ValueError('Opción de importación no válida.')
    return _modelo(datos,bc3,habilitar_redondeo_final=habilitar_redondeo_final,
                   politica_precios=politica_precios,
                   habilitar_acu_documentados=habilitar_acu_documentados,
                   habilitar_planillas_pzh=habilitar_planillas_pzh)[0]


def importar_proyecto_pzh_ampliado(conn,v,*,confirmar=False,
        aceptar_parciales=False,pie_documental=None,aceptar_redondeo_final=False,
        aceptar_precios_declarados=False,aceptar_acu_documentados=False,
        aceptar_planillas_pzh=False):
    """Importa un proyecto nuevo. El pie requiere importes de contraste
    independientes (GG, BI, IVA y total); de otro modo queda archivado.
    """
    from core import database as db
    from core.pie_nativo_moderno import PieNativo, calcular_pie_nativo, configurar_pie_nativo
    if confirmar is not True: raise ValueError('Confirme la importación.')
    if v.politica_precios=="declarados" and aceptar_precios_declarados is not True:
        raise ValueError('Confirme precios declarados, ausencias documentadas y anotaciones archivadas.')
    if v.habilitar_acu_documentados and aceptar_acu_documentados is not True:
        raise ValueError('Confirme tipo 0 BC3 en materiales como clasificación provisional y ausencias documentadas.')
    if v.habilitar_planillas_pzh and aceptar_planillas_pzh is not True:
        raise ValueError('Confirme la edición especializada de planillas nativas PZH.')
    nuevo,cs,traza=_modelo(v.original,v.bc3,habilitar_redondeo_final=v.habilitar_redondeo_final,
                           politica_precios=v.politica_precios,
                           habilitar_acu_documentados=v.habilitar_acu_documentados,
                           habilitar_planillas_pzh=v.habilitar_planillas_pzh)
    if nuevo!=v: raise ValueError('Vista previa alterada.')
    if v.redondeo_final and aceptar_redondeo_final is not True:
        raise ValueError('Confirme la modalidad experimental de redondeo al final.')
    if (v.acus_archivados or v.mediciones_archivadas or v.certificaciones_archivadas) and aceptar_parciales is not True:
        raise ValueError('Confirme los grupos archivados y la ausencia de certificaciones activas.')
    if (db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=2 or
            any(db.get_decimales_cant_acu(t)!=4 for t in ('MO','EQ','MAT','SC'))):
        raise ValueError('Precisión activa incompatible (2/2/4).')
    pie=PieNativo(v.pie.gg,v.pie.bi,v.pie.iva_ejecucion,None)
    if pie_documental is not None:
        esperado=calcular_pie_nativo(v.pem,pie)
        if tuple(pie_documental)!=(esperado.gg,esperado.bi,esperado.iva,esperado.total):
            raise ValueError('Pie documental diferente.')
    conn.execute('SAVEPOINT importar_pzh_ampliado')
    try:
        pid=conn.execute('INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct) VALUES (?,\'Euros\',0,0,0)',
          (_texto(cs[v.raiz].resumen) or _texto(v.raiz),)).lastrowid
        acus=dict(v.acus); meds=dict(v.mediciones); esperados={}; mapa=[]; acu_map={}; med_map={}
        recursos={};nativas=dict(v.planillas_pzh);nativas_map={}
        for f in v.filas:
            c=cs[f.codigo]
            i=conn.execute('''INSERT INTO partidas
                (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo)
                VALUES (?,?,?,?,?,?,?,?)''',(pid,'.'.join(str(n).zfill(3) for n in f.ruta),
                _texto(c.resumen) or _texto(c.codigo),'' if f.titulo else _texto(c.unidad),
                0 if f.titulo else float(f.cantidad),0 if f.titulo else float(f.precio),
                len(f.ruta),int(f.titulo))).lastrowid
            esperados[i]=f.importe
            mapa.append({'id':i,'codigo':f.codigo.hex(),'padre':f.padre.hex(),
                         'ruta':f.ruta,'relacion':f.relacion})
            if f.titulo: continue
            clave=(f.padre,f.codigo)
            if clave in nativas:
                from core.planilla_nativa_pzh import _activar_planilla_pzh
                pn=nativas[clave]
                mids=_activar_planilla_pzh(conn,i,f.relacion,f.padre,f.codigo,pn,f.cantidad)
                nativas_map[str(i)]=[{'id':mid,'origen':l.identificador} for mid,l in zip(mids,pn)]
            ls=meds.get(clave,())
            if ls:
                modo='final' if (f.padre,f.codigo) in v.redondeo_final else 'fila'
                if modo=='final':
                    conn.execute("UPDATE partidas SET metrado_redondeo='final' WHERE id=?",(i,))
                num=lambda x:None if x is None else float(x)
                vals=[(None,j,comentario,None,num(dims[0]),None,
                       *[num(x) for x in dims[1:]],num(parcial))
                      for j,(_,comentario,dims,parcial) in enumerate(ls)]
                # Verificar con la misma operación de planilla empleada por
                # la edición normal: no basta con copiar parciales.
                from core.partidas_ops import CAMPOS_PLANILLA, parcial_fila, total_planilla
                planilla=[dict(zip(CAMPOS_PLANILLA,val[3:9])) for val in vals]
                calculados=[D(str(parcial_fila(fila,modo))) for fila in planilla]
                if (calculados!=[l[3] for l in ls]
                        or D(str(total_planilla(planilla,modo)))!=f.cantidad):
                    raise ValueError('Medición no reproducible por la edición.')
                mids=db.guardar_filas_metrado(conn,i,vals)
                reales=tuple(tuple(r) for r in conn.execute(
                    'SELECT id,orden,descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(i,)))
                if reales!=tuple((mid,*val[1:]) for mid,val in zip(mids,vals)):
                    raise ValueError('Medición de destino diferente.')
                med_map[str(i)]=[{'id':mid,'origen':l[0]} for mid,l in zip(mids,ls)]
            if f.codigo in acus:
                lines=[]
                for orden,x in enumerate(acus[f.codigo]):
                    if x.codigo not in recursos:
                        cod=_texto(x.codigo); nom=cod; n=0
                        while conn.execute('SELECT 1 FROM recursos WHERE codigo=?',(nom,)).fetchone():
                            n+=1; nom=f'{cod}-N{n}'
                        descripcion=_texto(cs[x.codigo].resumen) or cod
                        if 'tipo0_hoja_material_convencion_bc3' in x.proyeccion:
                            descripcion+=' [BC3 tipo 0 sin clasificar]'
                        recursos[x.codigo]=conn.execute(
                           'INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio) VALUES (?,?,?,?,?)',
                           (nom,descripcion,x.tipo,x.unidad,float(x.precio))).lastrowid
                    aid=conn.execute('INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio,orden) VALUES (?,?,?,?,?)',
                         (i,recursos[x.codigo],float(x.cantidad),float(x.precio),orden)).lastrowid
                    lines.append((aid,x))
                if _red(D(str(db._recalcular_pu(conn,i))))!=f.precio:
                    raise ValueError('PU de destino diferente.')
                reales,_=db.get_acu_items(conn,i)
                parciales={r['id']:_red(D(str(r['parcial']))) for r in reales}
                if parciales!={aid:x.parcial for aid,x in lines}:
                    raise ValueError('Parciales de destino diferentes.')
                acu_map[str(i)]=[{'id':aid,'relacion':x.relacion,
                    **({'proyeccion':list(x.proyeccion)} if x.proyeccion else {})} for aid,x in lines]
        filas,tot=db.calcular_totales(pid,conn=conn)
        if ({r['partida']['id']:_red(D(str(r['total']))) for r in filas}!=esperados or
                _red(D(str(tot['cd'])))!=v.pem):
            raise ValueError('Presupuesto de destino diferente.')
        if pie_documental is not None:
            configurar_pie_nativo(conn,pid,v.pem,pie,confirmar=True)
        for tabla,campos in (
            ('proyectos_nativos_modernos','original BLOB NOT NULL, sha256 TEXT NOT NULL, mapa_json TEXT NOT NULL'),
            ('proyectos_nativos_contrastes','bc3 BLOB NOT NULL, sha256 TEXT NOT NULL')):
            conn.execute(f'CREATE TABLE IF NOT EXISTS {tabla} (proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,{campos})')
        sha=lambda b:hashlib.sha256(b).hexdigest()
        modelo={**traza,'version':2,'formato_origen':'PZH','raiz':v.raiz.hex(),
           'alcance':('pzh_declarado_presupuesto_acu_mediciones_parciales'
                      if v.politica_precios=='declarados' else 'pzh_ampliado_presupuesto_acu_mediciones_parciales'),
           'politica_precios':v.politica_precios,
           'habilitar_acu_documentados':v.habilitar_acu_documentados,
           'pie_nativo_importado':pie_documental is not None,
           'pie_origen':_jsonable(asdict(pie)) if pie_documental is not None else None,
           'pie_pzh_auditado':_jsonable(asdict(v.pie)),
           'certificaciones_activas_importadas':False,'partidas':mapa,
           'acus_editables':acu_map,'acus_archivados':_jsonable(v.acus_archivados),
           'mediciones_editables':med_map,'mediciones_archivadas':_jsonable(v.mediciones_archivadas),
           'habilitar_planillas_pzh':v.habilitar_planillas_pzh,'planillas_pzh_nativas':nativas_map,
           'mediciones_redondeo_final':_jsonable(v.redondeo_final),
           'marcas_medicion_incluidas':_jsonable(v.marcas_medicion_incluidas),
           'sha256_bc3_contraste':sha(v.bc3)}
        conn.execute('INSERT INTO proyectos_nativos_modernos VALUES (?,?,?,?)',
                     (pid,v.original,sha(v.original),json.dumps(modelo,sort_keys=True)))
        conn.execute('INSERT INTO proyectos_nativos_contrastes VALUES (?,?,?)',
                     (pid,v.bc3,sha(v.bc3)))
        origen=conn.execute('SELECT original,sha256,mapa_json FROM proyectos_nativos_modernos WHERE proyecto_id=?',(pid,)).fetchone()
        contraste=conn.execute('SELECT bc3,sha256 FROM proyectos_nativos_contrastes WHERE proyecto_id=?',(pid,)).fetchone()
        if (origen[0]!=v.original or origen[1]!=sha(v.original)
                or json.loads(origen[2])!=json.loads(json.dumps(modelo))
                or tuple(contraste)!=(v.bc3,sha(v.bc3))):
            raise ValueError('Procedencia de destino diferente.')
        if nativas_map:
            from core.planilla_nativa_pzh import leer_planilla_pzh
            for i in nativas_map:leer_planilla_pzh(conn,int(i))
        conn.execute('RELEASE importar_pzh_ampliado')
        return {'proyecto_id':pid,'pem':str(v.pem),'capitulos':sum(f.titulo for f in v.filas),
                'partidas':sum(not f.titulo for f in v.filas),
                'acu_ocurrencias_editables':len(acu_map),
                'mediciones_editables':sum(map(len,med_map.values()))+sum(map(len,nativas_map.values())),
                'mediciones_edicion_nativa':sum(map(len,nativas_map.values())),
                'planillas_pzh_nativas':len(nativas_map),
                'pie_aplicado':pie_documental is not None,
                'planillas_redondeo_final':len(v.redondeo_final),
                'mediciones_marcadas_incluidas':len(v.marcas_medicion_incluidas),
                'politica_precios':v.politica_precios,
           'habilitar_acu_documentados':v.habilitar_acu_documentados,
                'acu_relaciones_proyectadas':sum(bool(x.proyeccion) for _,ls in v.acus for x in ls),
                'acus_archivados':len(v.acus_archivados),
                'mediciones_archivadas':len(v.mediciones_archivadas)}
    except BaseException:
        conn.execute('ROLLBACK TO importar_pzh_ampliado')
        conn.execute('RELEASE importar_pzh_ampliado')
        raise
