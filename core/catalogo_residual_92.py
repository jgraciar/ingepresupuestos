# SPDX-License-Identifier: GPL-3.0-or-later
"""Catálogo residual de variantes 12/9 y 10/2.

Importación optativa y separada del presupuesto. No se convierte un auxiliar
anidado en un recurso simple de precio fijo. Solo se publica en la biblioteca
un análisis plano que reproduce su precio y el BC3 acompañante.
"""
from collections import defaultdict
from dataclasses import dataclass, asdict
from decimal import Decimal as D
import hashlib
import json
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas
from core.proyeccion_revision_9_2 import proyectar_revision_9_2, ordenar_grupo
from core.proyeccion_derribo_moderno import red
from core.contraste_ausencias_92 import leer_contraste_bc3
from core.descompuestos_revision_9_2 import GrupoACU, LineaACU, contrastar_bc3
from core.proyecto_moderno_9_2 import motivos_acu, _jsonable
from core.textos_revision_9_2 import leer_textos_92
from core.proyecto_moderno_simple import recuperar_fuente_moderno

@dataclass(frozen=True)
class Catalogo92:
    recursos: tuple
    analisis: tuple
    archivados: tuple
    conceptos: tuple
    relaciones: tuple

def _tipo(clase):
    return {6:'MO',7:'EQ',8:'MAT'}.get(clase,'MAT')

def _txt(v):
    return v.decode('cp1252') if isinstance(v,bytes) else v or ''

def preparar_catalogo_92(datos,bc3,*,raiz):
    j=proyectar_revision_9_2(datos,raiz=raiz)
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
    rs=defaultdict(list)
    for r in leer_relaciones_modernas(datos,revision=True):rs[r.padre].append(r)
    p,b,_,_=leer_contraste_bc3(bc3)
    if p.get(raiz)!=j.presupuesto.declarado:
        raise ValueError('BC3 de contraste diferente.')
    for f in j.presupuesto.filas:
        if p.get(f.codigo)!=f.precio_proyectado or (f.codigo,f.cantidad_proyectada) not in b.get(f.padre,()):
            raise ValueError('Presupuesto de contraste diferente.')
    resid=j.presupuesto.conceptos_fuera_de_raiz
    recursos=[];analisis=[];arch=[]
    for k in resid:
        c=cs[k];ls=rs[k];m=[]
        if c.clase not in (5,6,7,8,9):m.append('clase_no_economica')
        if c.precio_0 is None:m.append('precio_ausente')
        elif p.get(k)!=red(c.precio_0,2):m.append('precio_no_contrastado')
        if not c.resumen:m.append('descripcion_ausente')
        if not ls:
            if b'%' in k or _txt(c.unidad).startswith('%'):m.append('porcentaje_sin_contexto')
            if m:arch.append((k,tuple(m)))
            else:recursos.append(k)
            continue
        if c.clase not in (5,6,7,8):m.append('clase_no_analisis')
        if any(not r.referencia_completa or r.hijo not in cs for r in ls):m.append('referencia_incompleta')
        if any(rs.get(r.hijo) for r in ls):m.append('auxiliar_anidado')
        if m:arch.append((k,tuple(m)));continue
        try:ordenadas,_=ordenar_grupo(ls)
        except ValueError:arch.append((k,('orden_ambiguo',)));continue
        lineas=[]
        for r in ordenadas:
            h=r.hijo;t=cs[h];v=dict(r.valores_5);q=v.get(0);pu=t.precio_0
            pct=b'%' in h and (t.clase==9 or t.unidad==b'%')
            # Un índice adicional idéntico en una línea porcentual no cambia
            # la proyección del índice 0. No se le atribuye significado de fase.
            indices_ok=set(v)<={0} or (pct and set(v)=={0,1} and v[0]==v[1])
            if len(v)!=len(r.valores_5) or not indices_ok:
                m.append('indice_economico_no_contrastado')
            revisar=q is None or pu is None
            base=anterior=None;dif=False
            if pct:
                mascara=h.split(b'%',1)[0]
                if mascara:m.append('mascara_biblioteca_no_compatible')
                anterior=sum((x.parcial for x in lineas if x.codigo.startswith(mascara)),D(0))
                base=red(q*100,2) if q is not None else None
                parcial=red(red(q or D(0),3)*red(pu or D(0),2),2)
                if q is None and (pu is None or dict(b.get(k,())).get(h)!=red(pu,2)/100):
                    m.append('tasa_derivada_no_contrastada')
                if (j.familia==10 and t.clase==9 and q is None and not v and pu is not None
                        and not mascara and dict(b.get(k,())).get(h)==red(pu,2)/100):
                    # En esta variante el porcentaje sin coeficiente se
                    # aplica directamente al subtotal, sin redondeo intermedio.
                    parcial=red(anterior*red(pu,2)/100,2)
                if base is not None:
                    revisar|=base!=anterior
                    dif=parcial!=red(base*red(pu or D(0),2)/100,2)
            else:
                parcial=red(red(q or D(0),3)*red(pu or D(0),2),2)
            lineas.append(LineaACU(h,t.clase,t.unidad,q,pu,r.valores_5,pct,base,anterior,
                                  parcial,False,revisar,dif,r.posicion))
        g=GrupoACU(k,c.precio_0,sum((x.parcial for x in lineas),D(0)),tuple(lineas))
        m.extend(motivos_acu(g,permitir_porcentaje_derivado=j.familia==10))
        try:contrastar_bc3((g,),p,b)
        except (ValueError,KeyError):m.append('descompuesto_no_contrastado')
        if m:arch.append((k,tuple(sorted(set(m)))))
        else:analisis.append(g)
    if len(recursos)+len(analisis)+len(arch)!=len(resid):
        raise ValueError('Catálogo residual no inventariado.')
    return Catalogo92(tuple(recursos),tuple(analisis),tuple(arch),
        tuple(cs[k] for k in resid),tuple(r for k in resid for r in rs[k]))

def recuperar_catalogo_92(conn,sha256):
    """Recuperar los dos originales y el inventario histórico, sin proyecto."""
    r=conn.execute("""SELECT original,bc3,sha256_bc3,mapa_json,sha256_mapa
        FROM fuentes_catalogos_92 WHERE sha256=?""",(sha256,)).fetchone()
    if r is None:raise ValueError('Catálogo no archivado.')
    original,bc3,hbc,mapa,hm=r
    if (hashlib.sha256(original).hexdigest()!=sha256 or
            hashlib.sha256(bc3).hexdigest()!=hbc or
            hashlib.sha256(mapa.encode('utf-8')).hexdigest()!=hm):
        raise ValueError('Archivo de catálogo alterado.')
    m=json.loads(mapa)
    if m.get('version')!=1 or m.get('sha256')!=sha256 or m.get('sha256_bc3')!=hbc:
        raise ValueError('Mapa de catálogo incoherente.')
    return original,bc3,m


def _crear_archivo_global(conn):
    # Sin FK al proyecto: el catálogo es global y su procedencia sobrevive.
    conn.execute("""CREATE TABLE IF NOT EXISTS fuentes_catalogos_92 (
        sha256 TEXT PRIMARY KEY, original BLOB NOT NULL, bc3 BLOB NOT NULL,
        sha256_bc3 TEXT NOT NULL, mapa_json TEXT NOT NULL,
        sha256_mapa TEXT NOT NULL)""")


def _guardar_archivo_global(conn,original,bc3,mapa):
    h=hashlib.sha256(original).hexdigest()
    hbc=hashlib.sha256(bc3).hexdigest()
    texto=json.dumps(mapa,ensure_ascii=True,sort_keys=True)
    conn.execute("""INSERT INTO fuentes_catalogos_92 VALUES (?,?,?,?,?,?)""",
        (h,original,bc3,hbc,texto,hashlib.sha256(texto.encode('utf-8')).hexdigest()))
    if recuperar_catalogo_92(conn,h)!=(original,bc3,json.loads(texto)):
        raise ValueError('Archivo global diferente.')


def migrar_catalogos_92(conn):
    """Preservar catálogos de la primera implementación antes de borrar origen.

    No recrea recursos ni altera las referencias existentes. Es idempotente.
    Si falta la fuente, se rechaza la migración y se revierte íntegramente.
    """
    conn.execute('SAVEPOINT migrar_catalogos92')
    try:
        _crear_archivo_global(conn)
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalogos_nativos_92'").fetchone():
            filas=conn.execute('SELECT proyecto_id,sha256,mapa_json FROM catalogos_nativos_92').fetchall()
            for pid,h,texto in filas:
                if conn.execute('SELECT 1 FROM fuentes_catalogos_92 WHERE sha256=?',(h,)).fetchone():
                    recuperar_catalogo_92(conn,h)
                    continue
                original,origen=recuperar_fuente_moderno(conn,pid)
                r=conn.execute('SELECT bc3,sha256 FROM proyectos_nativos_contrastes WHERE proyecto_id=?',(pid,)).fetchone()
                m=json.loads(texto)
                if (r is None or hashlib.sha256(original).hexdigest()!=h or
                        hashlib.sha256(r[0]).hexdigest()!=r[1] or
                        r[1]!=origen.get('sha256_bc3_contraste') or
                        m.get('sha256')!=h or m.get('sha256_bc3')!=r[1]):
                    raise ValueError('Fuente de catálogo anterior incoherente.')
                _guardar_archivo_global(conn,original,r[0],m)
        conn.execute('RELEASE migrar_catalogos92')
    except BaseException:
        conn.execute('ROLLBACK TO migrar_catalogos92')
        conn.execute('RELEASE migrar_catalogos92')
        raise


def importar_catalogo_92(conn,pid,*,confirmar=False,aceptar_sin_naturaleza=False):
    """Crear recursos y CU reutilizables; nunca modificar las partidas.

    Requiere el BC3 archivado por el importador y una aceptación explícita
    de conceptos sin naturaleza. Una segunda ejecución se rechaza.
    """
    from core import database as db
    if confirmar is not True or aceptar_sin_naturaleza is not True:
        raise ValueError('Confirme catálogo global y clasificación provisional.')
    if db.get_decimales_ppto()!=2 or any(db.get_decimales_cant_acu(t)!=3 for t in ('MO','EQ','MAT','SC')):
        raise ValueError('Precisión incompatible.')
    datos,origen=recuperar_fuente_moderno(conn,pid)
    contraste=conn.execute('SELECT bc3,sha256 FROM proyectos_nativos_contrastes WHERE proyecto_id=?',(pid,)).fetchone()
    if contraste is None or hashlib.sha256(contraste[0]).hexdigest()!=contraste[1] or contraste[1]!=origen.get('sha256_bc3_contraste'):
        raise ValueError('BC3 de contraste no recuperable.')
    cat=preparar_catalogo_92(datos,contraste[0],raiz=bytes.fromhex(origen['raiz']))
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
    tx={t.codigo:t.texto for t in leer_textos_92(datos)}
    h=hashlib.sha256(datos).hexdigest()
    grupo='Catálogo nativo '+h[:12]
    conn.execute('SAVEPOINT catalogo92')
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS catalogos_nativos_92 (
            proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
            sha256 TEXT NOT NULL, mapa_json TEXT NOT NULL)""")
        migrar_catalogos_92(conn)
        if conn.execute('SELECT 1 FROM fuentes_catalogos_92 WHERE sha256=?',(h,)).fetchone() or conn.execute('SELECT 1 FROM catalogos_nativos_92 WHERE proyecto_id=? OR sha256=?',(pid,h)).fetchone():
            raise ValueError('Catálogo ya importado.')
        if conn.execute('SELECT 1 FROM biblioteca_cu WHERE grupo=?',(grupo,)).fetchone():
            raise ValueError('Grupo de catálogo ya existente.')
        antes=db.calcular_totales(pid,conn=conn)
        recursos={};cus={};mapa_rec={}
        def recurso(k,unidad,tipo,precio):
            key=(k,unidad,tipo)
            if key in recursos:return recursos[key]
            c=cs[k];codigo=_txt(k);dest=codigo;n=0
            while conn.execute('SELECT 1 FROM recursos WHERE codigo=?',(dest,)).fetchone():
                n+=1;dest=f'{codigo}-CAT{n}'
            i=conn.execute('INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio) VALUES (?,?,?,?,?)',
                (dest,_txt(c.resumen) or codigo,tipo,unidad,float(red(precio,2)))).lastrowid
            recursos[key]=i
            mapa_rec[str(i)]={'codigo':k.hex(),'clase':c.clase,'provisional':c.clase in (5,9) and not unidad.startswith('%')}
            return i
        for k in cat.recursos:
            c=cs[k];recurso(k,_txt(c.unidad),_tipo(c.clase),c.precio_0)
        for g in cat.analisis:
            c=cs[g.codigo]
            i=conn.execute('INSERT INTO biblioteca_cu(descripcion,unidad,rendimiento,costo_unitario,grupo,especificaciones) VALUES (?,?,0,?,?,?)',
                (_txt(c.resumen),_txt(c.unidad),float(red(g.declarado,2)),grupo,tx.get(g.codigo,''))).lastrowid
            ids=[]
            for x in g.lineas:
                if x.porcentaje:
                    directa=x.cantidad_nativa is None
                    unidad=('%ci_prev' if directa else '%ci_prev3') if x.codigo==b'%CI' else ('%prev' if directa else '%prev3')
                else:unidad=_txt(x.unidad)
                tipo='SC' if x.porcentaje else _tipo(x.clase)
                rid=recurso(x.codigo,unidad,tipo,x.precio_nativo)
                q=red(x.precio_nativo,2) if x.porcentaje else red(x.cantidad_nativa,3)
                ids.append(conn.execute('INSERT INTO biblioteca_acu_items(cu_id,recurso_id,cantidad,precio) VALUES (?,?,?,?)',
                    (i,rid,float(q),float(red(x.precio_nativo,2)))).lastrowid)
            items=[dict(r) for r in conn.execute("""SELECT a.id,a.cantidad,a.precio,a.desperdicio,r.unidad,r.tipo,r.codigo
                FROM biblioteca_acu_items a JOIN recursos r ON r.id=a.recurso_id WHERE a.cu_id=? ORDER BY a.id""",(i,))]
            if [r['id'] for r in items]!=ids or red(D(str(db._pu_desde_items(items))),2)!=red(g.declarado,2):
                raise ValueError('CU de biblioteca diferente.')
            cus[g.codigo.hex()]={'id':i,'lineas':ids}
        if db.calcular_totales(pid,conn=conn)!=antes:
            raise ValueError('El catálogo ha alterado el presupuesto.')
        mapa={'version':1,'sha256':h,'sha256_bc3':contraste[1],'grupo':grupo,
              'recursos':mapa_rec,'analisis':cus,'archivados':_jsonable(cat.archivados),
              'conceptos':_jsonable([asdict(c) for c in cat.conceptos]),
              'relaciones':_jsonable([asdict(r) for r in cat.relaciones]),
              'recursos_residuales':[k.hex() for k in cat.recursos]}
        _guardar_archivo_global(conn,datos,contraste[0],mapa)
        conn.execute('INSERT INTO catalogos_nativos_92 VALUES (?,?,?)',
            (pid,h,json.dumps(mapa,ensure_ascii=True,sort_keys=True)))
        conn.execute('RELEASE catalogo92')
        return {'recursos_residuales':len(cat.recursos),'analisis':len(cus),'archivados':len(cat.archivados),
                'recursos_creados':len(recursos),'grupo':grupo}
    except BaseException:
        conn.execute('ROLLBACK TO catalogo92')
        conn.execute('RELEASE catalogo92')
        raise
