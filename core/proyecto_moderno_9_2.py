# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación económica parcial 12/9 y 10/2.

Activa ACU con regla de cálculo representable, incluidos auxiliares
acíclicos exclusivamente de descompuestos. Las demás
líneas se archivan íntegras con su motivo de exclusión. Las cantidades y
precios ausentes no se transforman en datos nativos. No importa periodos
de certificación ni mediciones activas. No se expone aún en la interfaz.
"""
from collections import defaultdict
from dataclasses import dataclass, asdict
from decimal import Decimal as D
import hashlib
import json
from core.proyeccion_revision_9_2 import proyectar_revision_9_2
from core.descompuestos_revision_9_2 import leer_acus_revision_9_2
from core.proyeccion_derribo_moderno import red
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.pie_nativo_moderno import PieNativo, leer_pie_nativo, calcular_pie_nativo, configurar_pie_nativo


def _jsonable(x):
    if isinstance(x,bytes):return x.hex()
    if isinstance(x,D):return str(x)
    if isinstance(x,dict):return {k:_jsonable(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [_jsonable(v) for v in x]
    return x


def regla_prev3(x,base, *, primera=False):
    """Coeficiente a tres decimales; ausencia inicial con base vacía demostrable."""
    if not x.porcentaje or x.precio_nativo is None:
        return False
    if x.codigo.split(b'%',1)[0] not in (b'',b'F',b'U'):
        return False
    if x.cantidad_nativa is None:
        return primera and base==0 and x.base_anterior==0 and x.parcial==0
    return (x.base_observada==base and
            red(base/100,3)==red(x.cantidad_nativa,3) and
            red(red(base/100,3)*red(x.precio_nativo,2),2)==x.parcial)


def motivos_acu(g, *, permitir_auxiliares=False, permitir_porcentaje_derivado=False):
    """Prueba de representabilidad, no solamente de igualdad inicial."""
    motivos=set()
    if g.estado=='discrepancia':motivos.add('discrepancia')
    if g.declarado is None:motivos.update(('precio_grupo_ausente','incompleto'))
    if not g.lineas:motivos.add('vacio')
    if len({x.codigo for x in g.lineas})!=len(g.lineas):motivos.add('recurso_repetido')
    prev=[]
    for x in g.lineas:
        if x.auxiliar and (not permitir_auxiliares or x.porcentaje):motivos.add('auxiliar_anidado')
        mascara=x.codigo.split(b'%',1)[0] if x.porcentaje else b''
        base=sum((a.parcial for a in prev if a.codigo.startswith(mascara)),D(0))
        regla_directa=(permitir_porcentaje_derivado and x.porcentaje and x.clase==9
                       and not mascara and x.cantidad_nativa is None and not x.valores_nativos
                       and x.precio_nativo is not None and x.base_anterior==base
                       and red(base*red(x.precio_nativo,2)/100,2)==x.parcial)
        regla=regla_prev3(x,base,primera=not prev) or regla_directa
        # La base inicial vacía o la regla directa contrastada permiten
        # calcular sin convertir una ausencia en dato nativo.
        inicial=x.porcentaje and x.cantidad_nativa is None and regla
        if (x.cantidad_nativa is None and not inicial) or x.precio_nativo is None:
            motivos.update(('dato_ausente','incompleto'))
        if x.requiere_revision and not inicial:
            motivos.update(('regla_no_contrastada','incompleto'))
        if x.diferencia_redondeo and not regla:motivos.add('redondeo_porcentual')
        if x.porcentaje:
            if not regla:motivos.add('base_porcentual_no_equivalente')
            if mascara and any(a.auxiliar for a in prev):motivos.add('mascara_con_auxiliares')
            if x.precio_nativo is not None and x.precio_nativo!=red(x.precio_nativo,2):
                motivos.add('precision_tasa')
        else:
            if x.clase not in (5,6,7,8,9) or (x.clase==9 and b'%' in x.codigo):
                motivos.add('clase_no_contrastada')
            if (x.unidad or b'').startswith(b'%'):
                motivos.add('unidad_no_contrastada')
        prev.append(x)
    return tuple(sorted(motivos))


def seleccionar_acus(grupos, con_partida):
    """Seleccionar un subgrafo completo y acíclico, sin aplanar auxiliares.

    Los códigos compartidos con partidas se representan posteriormente
    mediante un subanálisis canónico y enlaces unitarios de presupuesto.
    """
    por_codigo={g.codigo:g for g in grupos}
    if len(por_codigo)!=len(grupos):raise ValueError('Descompuesto duplicado.')
    con_partida=set(con_partida)
    memoria={}
    def revisar(k,camino=frozenset()):
        if k in camino:return ('ciclo_auxiliares',)
        if k in memoria:return memoria[k]
        g=por_codigo.get(k)
        if g is None:return ('auxiliar_ausente',)
        m=set(motivos_acu(g,permitir_auxiliares=True))
        for x in g.lineas:
            if not x.auxiliar:continue
            hijo=por_codigo.get(x.codigo)
            if hijo is None or hijo.declarado is None or x.precio_nativo is None or red(hijo.declarado,2)!=red(x.precio_nativo,2):
                m.add('precio_auxiliar_no_conciliado');continue
            if revisar(x.codigo,camino|{k}):m.add('auxiliar_no_representable')
        memoria[k]=tuple(sorted(m))
        return memoria[k]
    activos=[];auxiliares=[];incluidos=set()
    def incluir(k):
        if k in incluidos:return
        for x in por_codigo[k].lineas:
            if x.auxiliar:incluir(x.codigo)
        incluidos.add(k)
        (activos if k in con_partida else auxiliares).append(k)
    for k in sorted(con_partida & por_codigo.keys()):
        if not revisar(k):incluir(k)
    archivados=[]
    for k in sorted(por_codigo.keys()-incluidos):
        m=set(revisar(k))
        if k not in con_partida:m.add('auxiliar_sin_enlace_editable')
        archivados.append((k,tuple(sorted(m))))
    return tuple(activos),tuple(auxiliares),tuple(archivados)


@dataclass(frozen=True)
class VistaPrevia92:
    original: bytes
    sha256: str
    raiz: bytes
    familia: int | None
    revision: int | None
    pem: D
    pie: PieNativo | None
    capitulos: int
    partidas: int
    acu_editables: tuple[bytes,...]
    auxiliares_editables: tuple[bytes,...]
    auxiliares_compartidos: tuple[bytes,...]
    acu_archivados: tuple[tuple[bytes,tuple[str,...]],...]
    conceptos_residuales: int
    ausencias_presupuesto: int
    alcance: str='presupuesto_pie_y_acu_parciales_sin_certificaciones_ni_mediciones'
    bc3_contraste: bytes | None = None
    sha256_bc3: str | None = None
    ausencias_proyectadas: tuple = ()
    incluir_mediciones: bool = False
    mediciones_editables: int = 0
    mediciones_archivadas: int = 0
    textos_concepto: int = 0
    textos_presupuesto: int = 0
    textos_exportados_diferentes: int = 0
    textos_no_exportados: int = 0
    fases_archivadas: int = 0
    formato_origen: str | None = None
    aplicar_pie: bool = True
    acumulado_conciliado: D | None = None


def _modelo(datos,raiz,bc3_contraste=None,incluir_mediciones=False,*,ampliar_f10=False,aplicar_pie=True):
    if ampliar_f10:
        from core.proyeccion_revision_9_2 import proyectar_lectura_f10
        from core.descompuestos_revision_9_2 import leer_acus_f10_ampliado
        j=proyectar_lectura_f10(datos,raiz=raiz)
        fuente=leer_acus_f10_ampliado(datos,raiz=raiz)
    else:
        j=proyectar_revision_9_2(datos,raiz=raiz)
        fuente=leer_acus_revision_9_2(datos,raiz=raiz)
    p=j.presupuesto
    grupos=fuente;ausencias=()
    if ampliar_f10 and bc3_contraste is not None:
        raise ValueError("El contraste externo requiere la lectura específica de identidades.")
    if bc3_contraste is not None:
        from core.contraste_ausencias_92 import proyectar_ausencias_con_bc3
        grupos,ausencias=proyectar_ausencias_con_bc3(j,fuente,bc3_contraste)
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
    pie=leer_pie_nativo(datos,ampliar_f10=ampliar_f10)
    if aplicar_pie:calcular_pie_nativo(p.declarado,pie)
    activos,auxiliares,archivados=seleccionar_acus(grupos,j.con_descompuesto)
    incluidos=set(activos)|set(auxiliares)
    compartidos=tuple(sorted({x.codigo for g in grupos if g.codigo in incluidos
        for x in g.lineas if x.auxiliar and x.codigo in activos}))
    from core.mediciones_revision_9_2 import leer_mediciones_92,leer_mediciones_f10_ampliado
    ms=(leer_mediciones_f10_ampliado if ampliar_f10 else leer_mediciones_92)(datos,j) if incluir_mediciones else None
    if ms is not None and any(f.cantidad_proyectada!=red(f.cantidad_proyectada,2) for f in p.filas):
        raise ValueError('La precisión de medición a dos decimales alteraría el presupuesto.')
    from core.textos_revision_9_2 import leer_textos_92
    textos=leer_textos_92(datos,bc3_contraste)
    tc={t.codigo:t for t in textos}
    acumulado=None
    if j.familia==10:
        from core.archivo_certificacion_f10 import preparar_archivo_f10, preparar_archivo_f10_ampliado, leer_archivo_f10
        fases=preparar_archivo_f10_ampliado(datos,raiz=raiz) if ampliar_f10 else preparar_archivo_f10(datos)
        if ampliar_f10:
            from core.acumulado_ejecucion_f10 import conciliar_acumulado_f10
            acumulado=conciliar_acumulado_f10(j,tuple(cs.values()))
        nf=len(leer_archivo_f10(fases)['auditoria']['fases'])
    else:
        from core.inventario_fases_f12 import inventariar_fases_f12
        fases=inventariar_fases_f12(datos)
        nf=sum(f.clase==5 for f in fases.fechas)
    v=VistaPrevia92(datos,hashlib.sha256(datos).hexdigest(),raiz,j.familia,j.revision,p.declarado,pie,
        sum(f.titulo for f in p.filas),sum(not f.titulo for f in p.filas),
        activos,auxiliares,compartidos,archivados,len(p.conceptos_fuera_de_raiz),
        sum(f.cantidad_nativa is None or f.precio_nativo is None for f in p.filas),
        bc3_contraste=bc3_contraste,sha256_bc3=None if bc3_contraste is None else hashlib.sha256(bc3_contraste).hexdigest(),
        ausencias_proyectadas=ausencias,incluir_mediciones=incluir_mediciones,
        mediciones_editables=0 if ms is None else sum(len(ls) for k,ls in ms.grupos),
        mediciones_archivadas=0 if ms is None else len(ms.archivados),
        alcance=('presupuesto_textos_acu_mediciones_parciales_sin_certificaciones_activas' if ampliar_f10 and not aplicar_pie
            else 'presupuesto_pie_textos_acu_mediciones_parciales_sin_certificaciones_activas' if ms is not None
            else 'presupuesto_pie_textos_y_acu_parciales_sin_certificaciones_activas_ni_mediciones'),
        textos_concepto=len(textos),textos_presupuesto=sum(f.codigo in tc for f in p.filas),
        textos_exportados_diferentes=sum(t.contraste=='texto_exportado_diferente' for t in textos),
        textos_no_exportados=sum(t.contraste=='no_exportado' for t in textos),fases_archivadas=nf,
        formato_origen="F10" if ampliar_f10 else None,aplicar_pie=aplicar_pie,
        acumulado_conciliado=None if acumulado is None else acumulado.calculado)
    return v,j,grupos,cs,fuente,ms,textos,fases


def preparar_proyecto_92(datos,*,raiz,bc3_contraste=None,incluir_mediciones=False):
    return _modelo(datos,raiz,bc3_contraste,incluir_mediciones)[0]


def preparar_proyecto_f10(datos,*,raiz,aplicar_pie=False):
    """Importación editable de variantes contrastadas; el pie exige opción explícita."""
    return _modelo(datos,raiz,incluir_mediciones=True,ampliar_f10=True,aplicar_pie=aplicar_pie)[0]


def importar_proyecto_92(conn,v,*,moneda,confirmar=False,aceptar_acu_parciales=False,
                         aceptar_ausencias_proyectadas=False):
    _validar_importacion(v,moneda,confirmar,aceptar_acu_parciales,aceptar_ausencias_proyectadas)
    nuevo,j,grupos,cs,fuente,ms,textos,fases=_modelo(v.original,v.raiz,v.bc3_contraste,v.incluir_mediciones,
        ampliar_f10=v.formato_origen=="F10",aplicar_pie=v.aplicar_pie)
    if nuevo!=v:raise ValueError("Vista previa alterada.")
    adicional={}
    if v.formato_origen=="F10":
        from core.acumulado_ejecucion_f10 import conciliar_acumulado_f10
        adicional["acumulado_obra"]=_jsonable(asdict(conciliar_acumulado_f10(j,tuple(cs.values()))))
    return _persistir_proyecto_92(conn,v,j,grupos,cs,fuente,ms,textos,fases,moneda=moneda,adicional=adicional)


def _validar_importacion(v,moneda,confirmar,aceptar_acu_parciales,aceptar_ausencias_proyectadas):
    from core import database as db
    from core.config import MONEDAS
    if confirmar is not True or aceptar_acu_parciales is not True:
        raise ValueError('Confirme alcance parcial, clasificación provisional y ACU no convertidos.')
    if moneda not in MONEDAS:raise ValueError('Moneda no reconocida.')
    if (db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=(2 if v.incluir_mediciones else 3) or
            any(db.get_decimales_cant_acu(t)!=3 for t in ('MO','EQ','MAT','SC'))):
        raise ValueError('Precisión activa incompatible.')
    if (v.ausencias_proyectadas or (v.formato_origen and v.ausencias_presupuesto)) and aceptar_ausencias_proyectadas is not True:
        raise ValueError('Confirme los ceros proyectados: los datos nativos siguen ausentes.')


def _persistir_proyecto_92(conn,v,j,grupos,cs,fuente,ms,textos,fases,*,moneda,adicional=None):
    from core import database as db
    p=j.presupuesto;editables=set(v.acu_editables)
    def txt(x):return x.decode('cp1252') if isinstance(x,bytes) else x or ''
    def r2(x):return red(D(str(x)),2)
    conn.execute('SAVEPOINT importar_92')
    try:
        pid=conn.execute("""INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct)
            VALUES (?,?,0,0,0)""",(txt(cs[p.raiz].resumen) or txt(p.raiz),moneda)).lastrowid
        ids=defaultdict(list);esperados={};traza=[];recursos={};acu_map={}
        por_medicion=dict(ms.grupos) if ms is not None else {};med_map={}
        tc={t.codigo:t for t in textos};text_map={};clas_map={}
        def escribir_texto(i,k):
            if k not in tc:return
            t=tc[k]
            conn.execute('UPDATE partidas SET especificaciones=? WHERE id=?',(t.texto,i))
            if conn.execute('SELECT especificaciones FROM partidas WHERE id=?',(i,)).fetchone()[0]!=t.texto:
                raise ValueError('Texto persistido diferente.')
            text_map[str(i)]=k.hex()
        def num(x):return None if x is None else float(x)
        for f,r in zip(p.filas,j.relaciones):
            if (f.ruta,f.codigo,f.padre)!=(r.ruta,r.hijo,r.padre):
                raise ValueError('Traza jerárquica incompatible.')
            c=cs[f.codigo]
            i=conn.execute("""INSERT INTO partidas
                (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo)
                VALUES (?,?,?,?,?,?,?,?)""",(pid,'.'.join(str(n).zfill(3) for n in f.ruta),
                txt(c.resumen) or txt(f.codigo),'' if f.titulo else txt(c.unidad),
                0 if f.titulo else float(f.cantidad_proyectada),0 if f.titulo else float(f.precio_proyectado),
                len(f.ruta),int(f.titulo))).lastrowid
            if not f.titulo:ids[f.codigo].append(i)
            esperados[i]=f.importe
            escribir_texto(i,f.codigo)
            lineas=por_medicion.get((f.padre,f.codigo),()) if not f.titulo else ()
            vals=[(None,orden,l.comentario or '',num(l.factor),num(l.dimensiones[0]),None,
                   *[num(x) for x in l.dimensiones[1:]],num(l.parcial)) for orden,l in enumerate(lineas)]
            if vals:
                mids=db.guardar_filas_metrado(conn,i,vals)
                reales=tuple(tuple(r) for r in conn.execute("""SELECT id,orden,descripcion,n_estructuras,n_elementos,
                    area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden""",(i,)))
                if reales!=tuple((mid,*val[1:]) for mid,val in zip(mids,vals)):
                    raise ValueError('Medición persistida diferente.')
                med_map[str(i)]=[{'id':mid,**_jsonable(asdict(l))} for mid,l in zip(mids,lineas)]
            traza.append({'id':i,'codigo':f.codigo.hex(),'padre':f.padre.hex(),'ruta':f.ruta,
                'cantidad_nativa':_jsonable(f.cantidad_nativa),'precio_nativo':_jsonable(f.precio_nativo),
                'relacion':_jsonable(asdict(r)),'acu_editable':not f.titulo and f.codigo in editables})
        from core import subpartidas
        por_codigo={g.codigo:g for g in grupos};subids={}
        # Un único subanálisis para cada auxiliar, incluso si además aparece
        # como partida. Los enlaces no añaden cantidades al presupuesto.
        for k in (*v.auxiliares_editables,*v.auxiliares_compartidos):
            c=cs[k];u=txt(c.unidad);nombre=subpartidas._nombre_libre(conn,pid,txt(c.resumen) or txt(k),u)
            subids[k]=subpartidas.crear(conn,pid,nombre,u)
            escribir_texto(subids[k],k)
        orden_topologico=[];visitados=set()
        def visitar(k):
            if k in visitados:return
            for x in por_codigo[k].lineas:
                if x.auxiliar:visitar(x.codigo)
            visitados.add(k);orden_topologico.append(k)
        for k in (*v.auxiliares_editables,*v.acu_editables):visitar(k)
        for k in orden_topologico:
            g=por_codigo[k]
            for i in ([subids[k]] if k in subids else ids[k]):
                lines=[]
                for orden,x in enumerate(g.lineas):
                    c=cs[x.codigo]
                    mascara=x.codigo.split(b'%',1)[0] if x.porcentaje else b''
                    unidad=(('%prev3:'+txt(mascara)) if mascara else ('%ci_prev3' if x.codigo==b'%CI' else '%prev3')) if x.porcentaje else txt(x.unidad)
                    tipo='SC' if x.porcentaje else 'MO' if x.clase==6 else 'EQ' if x.clase==7 else 'MAT'
                    key=(x.codigo,unidad,tipo)
                    if key not in recursos:
                        codigo=txt(x.codigo);candidato=codigo;sufijo=0
                        while conn.execute('SELECT 1 FROM recursos WHERE codigo=?',(candidato,)).fetchone():
                            sufijo+=1;candidato=f'{codigo}-N{sufijo}'
                        recursos[key]=conn.execute("""INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio)
                            VALUES (?,?,?,?,?)""",(candidato,txt(c.resumen) or codigo,tipo,unidad,
                            float(red(x.precio_nativo,2)))).lastrowid
                        clas_map[str(recursos[key])]={'codigo':x.codigo.hex(),'clase':x.clase,'tipo_destino':tipo,
                            'naturaleza':'porcentaje' if x.porcentaje else {6:'mano_de_obra',7:'maquinaria',8:'material'}.get(x.clase,'sin_naturaleza_asignada'),
                            'provisional':not x.porcentaje and x.clase not in (6,7,8)}
                    cantidad=red(x.precio_nativo,2) if x.porcentaje else red(x.cantidad_nativa,3)
                    if x.auxiliar:
                        aid=subpartidas.enlazar(conn,i,subids[x.codigo],float(cantidad),orden,recurso_id=recursos[key])
                    else:
                        aid=conn.execute("""INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio,orden)
                            VALUES (?,?,?,?,?)""",(i,recursos[key],float(cantidad),float(red(x.precio_nativo,2)),orden)).lastrowid
                    lines.append((aid,x))
                if r2(db._recalcular_pu(conn,i))!=red(g.declarado,2):
                    raise ValueError('PU de destino diferente: '+repr(g.codigo))
                reales,_=db.get_acu_items(conn,i);por_id={a['id']:a for a in reales}
                if len(reales)!=len(lines) or any(r2(por_id[k]['parcial'])!=x.parcial for k,x in lines):
                    raise ValueError('Parciales de destino diferentes: '+repr(g.codigo))
                acu_map[str(i)]=[{'id':k,'codigo':x.codigo.hex(),'parcial':str(x.parcial)} for k,x in lines]
        # Cada ocurrencia presupuestaria de un código compartido enlaza con
        # cantidad uno al mismo análisis; se conserva el desglose en él.
        for k in v.auxiliares_compartidos:
            g=por_codigo[k];c=cs[k];u=txt(c.unidad)
            tipo='MO' if c.clase==6 else 'EQ' if c.clase==7 else 'MAT'
            key=(k,u,tipo)
            if key not in recursos:raise ValueError('Recurso compartido no representado.')
            for i in ids[k]:
                aid=subpartidas.enlazar(conn,i,subids[k],1,0,recurso_id=recursos[key])
                if r2(db._recalcular_pu(conn,i))!=red(g.declarado,2):
                    raise ValueError('PU de partida compartida diferente.')
                acu_map[str(i)]=[{'id':aid,'codigo':k.hex(),'parcial':str(red(g.declarado,2)),
                    'subanalisis_compartido':subids[k]}]
        filas,tot=db.calcular_totales(pid,conn=conn)
        if {f['partida']['id']:r2(f['total']) for f in filas}!=esperados or r2(tot['cd'])!=v.pem:
            raise ValueError('Presupuesto de destino diferente.')
        pie=configurar_pie_nativo(conn,pid,v.pem,v.pie,confirmar=True) if v.aplicar_pie else None
        conn.execute("""CREATE TABLE IF NOT EXISTS proyectos_nativos_modernos (
            proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
            original BLOB NOT NULL, sha256 TEXT NOT NULL, mapa_json TEXT NOT NULL)""")
        if fases is None:
            fase_map={"importacion_autorizada":False,"certificaciones_archivadas":0}
        elif v.familia==10:
            from core.archivo_certificacion_f10 import archivar_certificacion_f10
            archivo_fases=archivar_certificacion_f10(conn,fases,confirmar=True)
            fase_map={'archivo_f10_id':archivo_fases,'modelo_sha256':fases.modelo_sha256,'importacion_autorizada':False}
        else:
            fase_map=_jsonable(asdict(fases))
        modelo={'version':2,'familia':v.familia,'revision':v.revision,'raiz':v.raiz.hex(),
            'alcance':v.alcance,'pie_nativo_importado':v.aplicar_pie,'certificaciones_activas_importadas':False,
            'pie_origen':_jsonable(asdict(v.pie)) if v.aplicar_pie else None,
            'pie_variables_no_aplicadas':_jsonable(asdict(v.pie)) if not v.aplicar_pie and v.pie is not None else None,
            'formato_origen':v.formato_origen,'partidas':traza,'acus_editables':acu_map,
            'clasificacion_provisional':any(c['provisional'] for c in clas_map.values()),
            'clasificacion_recursos':clas_map,'conceptos_residuales':[k.hex() for k in p.conceptos_fuera_de_raiz],
            'acus_archivados':_jsonable(v.acu_archivados),
            'conciliacion_acus_archivados':[{
                'codigo':g.codigo.hex(),'precio_declarado':_jsonable(g.declarado),'calculado_provisional':str(g.calculado),
                'diferencia_provisional':None if g.declarado is None else str(red(g.declarado,2)-g.calculado),
                'cantidades_ausentes':sum(x.cantidad_nativa is None for x in g.lineas),
                'precios_ausentes':sum(x.precio_nativo is None for x in g.lineas)
            } for g in fuente if g.codigo in dict(v.acu_archivados)],
            'auxiliares_editables':{k.hex():subids[k] for k in v.auxiliares_editables},
            'auxiliares_compartidos':{k.hex():subids[k] for k in v.auxiliares_compartidos},
            'acus_fuente':[_jsonable(asdict(g)) for g in fuente],
            'sha256_bc3_contraste':v.sha256_bc3,
            'ausencias_proyectadas':_jsonable(v.ausencias_proyectadas),
            'textos_fuente':[_jsonable(asdict(t)) for t in textos],
            'textos_editables':text_map,'fases_archivadas':fase_map,
            'mediciones_editables':med_map,
            'mediciones_archivadas':None if ms is None else _jsonable(ms.archivados)}
        if adicional:modelo.update(adicional)
        if v.bc3_contraste is not None:
            conn.execute('''CREATE TABLE IF NOT EXISTS proyectos_nativos_contrastes (
                proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
                bc3 BLOB NOT NULL, sha256 TEXT NOT NULL)''')
            conn.execute('INSERT INTO proyectos_nativos_contrastes VALUES (?,?,?)',
                (pid,v.bc3_contraste,v.sha256_bc3))
        conn.execute('INSERT INTO proyectos_nativos_modernos VALUES (?,?,?,?)',
            (pid,v.original,v.sha256,json.dumps(modelo,ensure_ascii=True,sort_keys=True)))
        from core.proyecto_moderno_simple import recuperar_fuente_moderno
        if recuperar_fuente_moderno(conn,pid)!=(v.original,json.loads(json.dumps(modelo))):
            raise ValueError('Fuente archivada diferente.')
        conn.execute('RELEASE importar_92')
        return {'proyecto_id':pid,'pem':str(v.pem),'total':str(pie.total if pie is not None else v.pem),'capitulos':v.capitulos,
            'partidas':v.partidas,'acu_editables':len(v.acu_editables),'acu_archivados':len(v.acu_archivados),
            'acu_ocurrencias_editables':len(acu_map)-len(subids),
            'auxiliares_editables':len(v.auxiliares_editables),
            'auxiliares_compartidos':len(v.auxiliares_compartidos),
            'acus_con_ausencias_proyectadas':len(v.ausencias_proyectadas),
            'mediciones_editables':v.mediciones_editables,'mediciones_archivadas':v.mediciones_archivadas,
            'textos_concepto':v.textos_concepto,'textos_presupuesto':v.textos_presupuesto,
            'textos_exportados_diferentes':v.textos_exportados_diferentes,'textos_no_exportados':v.textos_no_exportados,
            'recursos_sin_naturaleza':sum(c['provisional'] for c in clas_map.values()),
            'fases_archivadas':v.fases_archivadas,'alcance':v.alcance}
    except BaseException:
        conn.execute('ROLLBACK TO importar_92')
        conn.execute('RELEASE importar_92')
        raise
