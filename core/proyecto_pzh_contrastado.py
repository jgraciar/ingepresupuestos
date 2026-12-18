# SPDX-License-Identifier: GPL-3.0-or-later
"""Conversión editable PZH con contraste de identidad obligatorio.

Los códigos completos proceden del intercambio corroborado. Precios,
cantidades, orden, mediciones y RTF se obtienen del binario original.
No se convierten períodos ni se inventan los datos ausentes.
"""
from collections import defaultdict
from dataclasses import asdict
from decimal import Decimal as D
import hashlib
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from core.contraste_precios_pzh import contrastar_precios_pzh,auditar_relaciones_economicas_pzh
from core.contraste_relaciones_pzh import contrastar_relaciones_pzh
from core.importes_certificados_pzh import leer_conceptos_economicos_pzh
from core.relaciones_pzh import leer_relaciones_pzh
from core.relaciones_modernas import RelacionModerna
from core.proyeccion_revision_9_2 import proyectar_jerarquia
from core.descompuestos_revision_9_2 import proyectar_acus
from core.mediciones_pzh import leer_mediciones_pzh,leer_certificaciones_pzh
from core.mediciones_revision_9_2 import Linea92,Mediciones92
from core.proyeccion_derribo_moderno import red
from core.textos_pzh import contrastar_textos_pzh
from core.proyecto_moderno_9_2 import VistaPrevia92,seleccionar_acus,_jsonable,_validar_importacion,_persistir_proyecto_92


def _modelo(datos,bc3,raiz):
    precios=contrastar_precios_pzh(datos,bc3)
    if any(x.codigo_bc3 is None or x.estado not in ('conciliado','ausente_frente_a_cero','ausente_en_ambos') for x in precios.conceptos):
        raise ValueError('Conceptos o precios de contraste no conciliados.')
    ids={x.identificador:x.codigo_bc3 for x in precios.conceptos}
    if len(set(ids.values()))!=len(ids):raise ValueError('Identidad de concepto ambigua.')
    por_corto=defaultdict(list)
    for x in precios.conceptos:por_corto[x.codigo_nativo].append(x.codigo_bc3)
    unicos={k:v[0] for k,v in por_corto.items() if len(v)==1}
    identidad=contrastar_relaciones_pzh(datos,bc3)
    if identidad.pendientes:raise ValueError('Relaciones ambiguas sin resolver.')
    colisiones={x.identificador:x.hijo_contrastado for x in identidad.relaciones}
    audit=auditar_relaciones_economicas_pzh(datos,bc3)
    if audit['estados'].get('grupo_no_conciliado'):
        raise ValueError('Grupo de relaciones no conciliado.')
    cs={}
    for c in leer_conceptos_economicos_pzh(datos):
        k=ids[c.identificador];cl=dict(c.campos_previos).get(2)
        if not cl or len(cl)!=1:raise ValueError('Clase no corroborada.')
        clase=cl[0]
        if k==raiz:
            if clase!=4:raise ValueError('Raíz no corroborada.')
            clase=None
        cs[k]=SimpleNamespace(codigo=k,clase=clase,precio_0=c.precio,unidad=c.unidad,resumen=c.resumen)
    rr=[];traza=[]
    for r in leer_relaciones_pzh(datos):
        p=unicos.get(r.padre);h=colisiones.get(r.identificador,unicos.get(r.hijo))
        if p not in cs or h not in cs or h==raiz:raise ValueError('Relación de identidad no conciliada.')
        valores=tuple((tag-14,q) for tag,q in r.campos.items() if 14<=tag<=18)
        rr.append(RelacionModerna(r.identificador,(),p,h,valores,r.identificador,0,0,
            campos_adicionales=((3,(r.orden+1).to_bytes(4,'little')),)))
        traza.append({'id':r.identificador,'orden':r.orden,'id_secundario':r.identificador_secundario,
            'padre_nativo':r.padre.hex(),'hijo_nativo':r.hijo.hex(),'padre':p.hex(),'hijo':h.hex(),
            'campos':{str(k):_jsonable(v) for k,v in r.campos.items()},'seleccionada':r.seleccionada})
    # Reutilizar exclusivamente la regla monetaria de la variante histórica,
    # no atribuir al archivo el formato interno del adaptador.
    j=proyectar_jerarquia(tuple(cs.values()),rr,raiz=raiz,familia=10,revision=0,ampliar_f10=True)
    grupos=proyectar_acus(tuple(cs.values()),rr,raiz=raiz,familia=10,revision=0,ampliar_f10=True)
    # Una discrepancia ajena a una tasa sin base nativa bloquea la conversión.
    por_linea={x.posicion:x for g in grupos for x in g.lineas}
    for i,p,h,k,q,tasa in audit['discrepancias']:
        x=por_linea.get(i)
        if not (x and x.porcentaje and q is None and x.precio_nativo is not None and tasa==x.precio_nativo/100):
            raise ValueError('Cantidad de contraste no conciliada.')
    if leer_certificaciones_pzh(datos):
        raise ValueError('Esta modalidad no convierte líneas certificadas.')
    p=j.presupuesto;fs={(f.padre,f.codigo):f for f in p.filas if not f.titulo}
    if len(fs)!=sum(not f.titulo for f in p.filas):raise ValueError('Medición ambigua.')
    m=defaultdict(list);medidas=[]
    for l in leer_mediciones_pzh(datos):
        k=(unicos.get(l.padre),unicos.get(l.hijo))
        if k not in fs or l.fase!=1 or l.estado!=1 or l.indicador is not None or l.valor_auxiliar is not None or l.texto_auxiliar is not None:
            raise ValueError('Medición fuera del alcance contrastado.')
        dims=(l.unidades,l.longitud,l.anchura,l.altura)
        if l.parcial is None or any(x is not None and x!=red(x,2) for x in dims):
            raise ValueError('Precisión de medición no conciliada.')
        m[k].append(Linea92(l.identificador,l.comentario.decode('cp1252'),dims,None,red(l.parcial,2),None,((0,1),)))
        medidas.append(_jsonable(asdict(l)))
    for k,ls in m.items():
        if sum((l.parcial for l in ls),D(0))!=fs[k].cantidad_proyectada:
            raise ValueError('Medición de partida no conciliada.')
    if any(f.cantidad_proyectada!=red(f.cantidad_proyectada,2) for f in p.filas):raise ValueError('Precisión de medición incompatible.')
    # La misma revisión de intercambio debe confirmar dimensiones, orden,
    # comentarios y cada cantidad, no solamente el importe global.
    from core.bc3_importer import leer_bc3
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'contraste.bc3';path.write_bytes(bc3);ref=leer_bc3(str(path))
    ref_med={};vistos_med=set()
    for l in ref['mediciones']:
        k=(l['padre'].encode('cp1252'),l['hijo'].encode('cp1252'))
        if k not in fs or k in vistos_med or D(str(l['total']))!=fs[k].cantidad_proyectada:
            raise ValueError('Medición de contraste sin correspondencia.')
        vistos_med.add(k)
        if l['lineas']:
            ls=[]
            for x in l['lineas']:
                if len(x)!=6 or x[0]:raise ValueError('Fórmula de contraste no representable.')
                ls.append((x[1],tuple(D(v.replace(',','.')) if v else None for v in x[2:])))
            ref_med[k]=tuple(ls)
    if ref_med!={k:tuple((l.comentario,l.dimensiones) for l in ls) for k,ls in m.items()}:
        raise ValueError('Detalle de medición distinto del intercambio.')
    ms=Mediciones92(tuple((k,tuple(ls)) for k,ls in sorted(m.items())),())
    textos,tt=contrastar_textos_pzh(datos,bc3,cs)
    activos,auxs,arch=seleccionar_acus(grupos,j.con_descompuesto)
    incluidos=set(activos)|set(auxs)
    compartidos=tuple(sorted({x.codigo for g in grupos if g.codigo in incluidos for x in g.lineas if x.auxiliar and x.codigo in activos}))
    tc={t.codigo for t in textos}
    v=VistaPrevia92(datos,hashlib.sha256(datos).hexdigest(),raiz,None,None,p.declarado,None,
        sum(f.titulo for f in p.filas),sum(not f.titulo for f in p.filas),activos,auxs,compartidos,arch,
        len(p.conceptos_fuera_de_raiz),sum(f.cantidad_nativa is None or f.precio_nativo is None for f in p.filas),
        alcance='presupuesto_pzh_contrastado_textos_mediciones_y_acu_parciales',
        bc3_contraste=bc3,sha256_bc3=hashlib.sha256(bc3).hexdigest(),incluir_mediciones=True,
        mediciones_editables=sum(map(len,m.values())),textos_concepto=len(textos),textos_presupuesto=sum(f.codigo in tc for f in p.filas),
        formato_origen='PZH',aplicar_pie=False)
    extra={'identidades_pzh':_jsonable(asdict(precios)),'relaciones_pzh':traza,'contraste_relaciones_pzh':_jsonable(audit),
           'textos_pzh':tt,'mediciones_pzh':medidas}
    return v,j,grupos,cs,grupos,ms,textos,None,extra


def preparar_proyecto_pzh_contrastado(datos,bc3,*,raiz):
    return _modelo(datos,bc3,raiz)[0]


def importar_proyecto_pzh_contrastado(conn,v,*,moneda,confirmar=False,aceptar_acu_parciales=False,aceptar_ausencias_proyectadas=False):
    _validar_importacion(v,moneda,confirmar,aceptar_acu_parciales,aceptar_ausencias_proyectadas)
    nuevo,j,grupos,cs,fuente,ms,textos,fases,extra=_modelo(v.original,v.bc3_contraste,v.raiz)
    if nuevo!=v:raise ValueError('Vista previa alterada.')
    return _persistir_proyecto_92(conn,v,j,grupos,cs,fuente,ms,textos,fases,moneda=moneda,adicional=extra)
