# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección editable de obras históricas con conciliación estricta.

La base original y las certificaciones acumuladas quedan archivadas junto
al proyecto, sin crear periodos de ejecución ficticios. El presupuesto se
crea únicamente si el motor de destino conserva todos los importes de
partidas y capítulos y el coste de sus análisis de precios.
"""
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import json
import math
from core.lector_cyp import FormatoCYPInvalido
from core.importacion_obra_cyp import (leer_preparacion,preparar_obra_cyp,
                                      guardar_archivo_obra_cyp)

_TIPOS={0:"SC",2:"SC",16:"MO",32:"EQ",48:"MAT",64:"SC"}

def _r2(n):
    return n.quantize(D(".01"),rounding=ROUND_HALF_UP)

def _texto(s):
    try:
        return bytes.fromhex(s).decode("cp1252")
    except (ValueError,UnicodeError) as e:
        raise FormatoCYPInvalido("Texto de origen no representable.") from e

def _exacto(n,dec):
    return n==n.quantize(D(1).scaleb(-dec),rounding=ROUND_HALF_UP)

def _normalizar_binario(n,dec):
    """Sólo elimina el residuo de representación double, nunca cifras reales."""
    q=n.quantize(D(1).scaleb(-dec),rounding=ROUND_HALF_UP)
    if abs(n-q)<=D(str(math.ulp(float(n))))*2:
        return q
    return n

def _comprobar_preparacion(p, *, aceptar_recuperacion_indexada=False):
    m=leer_preparacion(p)
    # No se confía en un modelo modificado por el llamante.
    if preparar_obra_cyp(*p.componentes).huella_modelo!=p.huella_modelo:
        raise FormatoCYPInvalido("Modelo de revisión alterado.")
    if m["huecos_no_indexados"] and aceptar_recuperacion_indexada is not True:
        raise FormatoCYPInvalido("Fuente con huecos no indexados: utilice el archivo de revisión.")
    if any(D(c["diferencia"]) for c in m["economia"]["capitulos"]):
        raise FormatoCYPInvalido("Presupuesto con diferencias económicas no resueltas.")
    return m

def importar_proyecto_cyp(conn,p,*,confirmar=False,moneda,seleccion_mediciones=None,
                           aceptar_recuperacion_indexada=False):
    """Crea un proyecto editable y su archivo histórico en un savepoint.

    moneda: nombre de moneda del catálogo de destino, confirmado por el usuario.
    seleccion_mediciones: mapa de clave de medición (hexadecimal) a posición
    ordinal, desde cero. El puesto elegido debe cuadrar con el presupuesto.
    No se selecciona una tabla de certificación por coincidencia numérica.
    Sin selección se conserva el metrado contractual y se archivan las tablas.
    aceptar_recuperacion_indexada permite una recuperación PARCIAL, expresa,
    de registros indexados. No valida ni elimina los bytes fuera del índice.
    Mantiene todas las comprobaciones económicas y archiva la fuente completa.
    """
    from core import database as db
    from core.subpartidas import enlazar
    from core.config import MONEDAS
    if confirmar is not True:
        raise FormatoCYPInvalido("Confirme la creación del proyecto editable.")
    if moneda not in MONEDAS:
        raise FormatoCYPInvalido("Moneda de destino no reconocida.")
    m=_comprobar_preparacion(p,aceptar_recuperacion_indexada=aceptar_recuperacion_indexada)
    alcance='recuperacion_indexada' if m['huecos_no_indexados'] else 'presupuesto_indexado'
    eco=m["economia"]
    conf=eco["condiciones"]
    dm=conf["decimales_medicion"]
    if db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=dm:
        raise FormatoCYPInvalido("La precisión activa no coincide con la fuente.")
    cs=m["conceptos"]
    seleccion=dict(seleccion_mediciones or {})
    usados=set()
    mapa={}
    mapa_aux={}
    mapa_rec={}
    mapa_med={}
    pu_esperados={}
    importes={}
    def error(msg):
        raise FormatoCYPInvalido(msg)
    def dato(k):
        c=cs[k]
        texto=_texto(c["resumen"]).strip() or _texto(k[4:])
        if not texto:
            error("Concepto sin descripción.")
        return c,texto,_texto(c["unidad"]).strip(),_texto(c["descripcion"])
    def recurso(k,tipo,unidad,descripcion,precio):
        ident=(k,tipo,unidad)
        if ident not in mapa_rec:
            # Código local inequívoco; se conserva el código original en el mapa.
            rid=conn.execute("""INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio,indice_inei)
                VALUES ('',?,?,?,?, '')""",(descripcion,tipo,unidad,float(precio))).lastrowid
            pref={"MO":"01","MAT":"02","EQ":"03","SC":"04"}[tipo]
            codigo=pref+str(rid).zfill(5)
            if conn.execute("SELECT 1 FROM recursos WHERE codigo=? AND id<>?",(codigo,rid)).fetchone():
                codigo="NAT-"+str(rid)
            conn.execute("UPDATE recursos SET codigo=? WHERE id=?",(codigo,rid))
            mapa_rec[ident]=rid
        return mapa_rec[ident]
    def linea(pid,k,tipo,unidad,desc,q,precio,orden,sub=None):
        precision=db.get_decimales_cant_acu(tipo)
        q=_normalizar_binario(q,precision)
        if not _exacto(q,precision):
            error("Rendimiento de recurso con precisión no representable.")
        rid=recurso(k,tipo,unidad,desc,precio)
        if sub is not None:
            enlazar(conn,pid,sub,float(q),orden,recurso_id=rid)
        else:
            conn.execute("""INSERT INTO acu_items (partida_id,recurso_id,cuadrilla,cantidad,precio,orden)
                VALUES (?,?,0,?,?,?)""",(pid,rid,float(q),float(precio),orden))
    def comprobar_pu(pid,esperado):
        items=conn.execute("""SELECT ai.id,ai.cantidad,ai.precio,ai.desperdicio,r.tipo,r.unidad
            FROM acu_items ai JOIN recursos r ON r.id=ai.recurso_id
            WHERE ai.partida_id=? ORDER BY ai.id""",(pid,)).fetchall()
        if D(str(db._pu_desde_items(items)))!=esperado:
            error("El análisis de precios de destino no reproduce el precio nativo.")
        conn.execute("UPDATE partidas SET precio_unitario=? WHERE id=?",(float(esperado),pid))
        pu_esperados[pid]=esperado
    def crear(k,item,nivel,q,pu,titulo=False,aux=False):
        c,desc,unidad,spec=dato(k)
        return conn.execute("""INSERT INTO partidas
            (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo,
             especificaciones,rendimiento,es_subanalisis)
            VALUES (?,?,?,?,?,?,?,?,?,0,?)""",
            (proyecto,item,desc,"" if titulo else unidad,float(q),float(pu),nivel,
             int(titulo),spec,int(aux))).lastrowid
    def auxiliar(k,pila):
        if k in pila or len(pila)>64:
            error("Ciclo o profundidad de análisis no representable.")
        if k not in mapa_aux:
            c=cs[k]
            sid=crear(k,"SP-"+str(len(mapa_aux)+1).zfill(3),1,D(0),D(c["precio"]),aux=True)
            mapa_aux[k]=sid
            analisis(k,sid,D(0),pila|{k})
        return mapa_aux[k]
    def analisis(k,pid,ci,pila):
        c,desc,unidad,_=dato(k)
        directo=D(c["precio"])
        if c["tipo"] not in _TIPOS or c["tipo"]==64:
            error("Tipo de partida no representable.")
        acumulado=D(0)
        normales=[]
        for i,r in enumerate(c["relaciones"]):
            h,hd,hu,_=dato(r["hijo"])
            q,f=D(r["cantidad"]),D(r["factor"])
            precio=D(h["precio"])
            t=h["tipo"]
            if t==64:
                base=_r2(f)
                # Se admite la base encadenada sólo si coincide con el
                # subtotal anterior y la precisión del valor original.
                if abs(base-f)>D("0.00000001") or base!=acumulado:
                    error("Base porcentual no representable como subtotal previo.")
                if h["relaciones"]:
                    error("Porcentaje con descomposición no representable.")
                linea(pid,r["hijo"],"SC","%prev",hd,q*100,D(0),i)
                acumulado+=_r2(q*base)
            else:
                if f!=1 or t not in _TIPOS or hu.startswith("%"):
                    error("Factor o recurso no representable.")
                sid=auxiliar(r["hijo"],pila) if h["relaciones"] else None
                linea(pid,r["hijo"],_TIPOS[t],hu,hd,q,precio,i,sid)
                acumulado+=_r2(q*precio)
        if not c["relaciones"]:
            if unidad.startswith("%"):
                error("Partida simple porcentual no representable.")
            linea(pid,k,_TIPOS[c["tipo"]],unidad,desc,D(1),directo,0)
        comprobar_pu(pid,directo)
        if ci:
            linea(pid,"indirectos","SC","%prev","Costes indirectos",ci,D(0),
                  len(c["relaciones"])+1)
            comprobar_pu(pid,_r2(directo*(1+ci/100)))
    def medicion(f,pid,q):
        k=f["medicion"]
        if k not in seleccion:
            return
        if k in usados:
            error("Medición seleccionada más de una vez.")
        usados.add(k)
        pos=seleccion[k]
        mm=m["mediciones"][k]
        puestos=mm.get("puestos",mm.get("cantidades"))
        if type(pos) is not int or not 0<=pos<len(puestos):
            error("Puesto de medición no válido.")
        pp=puestos[pos]
        t=pp["tabla"]
        if not t or D(pp["cantidad"])!=q:
            error("Puesto seleccionado no concuerda con la cantidad de presupuesto.")
        tabla=m["tablas"][t]
        total=D(0)
        orden=0
        for l in tabla["lineas"]:
            if l["clase"]!=0:
                continue
            if l["formula"]:
                error("Fórmula de medición pendiente de interpretación.")
            dims=[None if x is None else D(x) for x in l["dimensiones"]]
            if any(x is not None and not _exacto(x,dm) for x in dims):
                error("Dimensión de medición con precisión no representable.")
            n,largo,ancho,alto=dims
            parcial=D(0)
            if any(x is not None for x in dims):
                parcial=D(1)
                for x in dims:
                    parcial*=D(1) if x is None else x
                parcial=parcial.quantize(D(1).scaleb(-dm),rounding=ROUND_HALF_UP)
            total+=parcial
            conn.execute("""INSERT INTO metrados_detalle
                (partida_id,orden,descripcion,n_elementos,largo,ancho,alto,parcial)
                VALUES (?,?,?,?,?,?,?,?)""",(pid,orden,_texto(l["comentario"]),
                *[None if x is None else float(x) for x in dims],float(parcial)))
            orden+=1
        if total!=q:
            error("Medición seleccionada no concuerda por parciales.")
        mapa_med[k]=(pid,pos,t)
    conn.execute("SAVEPOINT importar_proyecto_cyp")
    try:
        archivo=guardar_archivo_obra_cyp(conn,p,confirmar=True)
        raiz=m["raiz"]
        _,nombre,_,_=dato(raiz)
        proyecto=conn.execute("""INSERT INTO proyectos (nombre,moneda,gf_pct,utilidad_pct,igv_pct)
            VALUES (?,?,?,?,?)""",(nombre,moneda,float(conf["gastos_generales"]),
            float(conf["beneficio_industrial"]),float(conf["impuesto"]))).lastrowid
        rubros=(("GG","Gastos generales",conf["gastos_generales"],"pct_cd"),
                ("UTIL","Beneficio industrial",conf["beneficio_industrial"],"pct_cd"),
                ("SUB","Subtotal",0,"subtotal"),("IGV","IVA",conf["impuesto"],"pct_sub"))
        for i,(cod,desc,pct,tipo) in enumerate(rubros):
            conn.execute("""INSERT INTO pie_rubros (proyecto_id,codigo,nombre,pct,activo,orden,tipo,mostrar_pct)
                VALUES (?,?,?,?,1,?,?,1)""",(proyecto,cod,desc,float(pct),i,tipo))
        filas={tuple(x["ruta"]):x for x in eco["partidas"]}
        caps={tuple(x["ruta"]):x for x in eco["capitulos"] if x["ruta"]}
        rutas=sorted(set(filas)|set(caps))
        for ruta in rutas:
            if len(ruta)>6:
                error("Jerarquía demasiado profunda para el presupuesto editable.")
            item=".".join(str(i).zfill(3) for i in ruta)
            if ruta in caps:
                x=caps[ruta]
                k=x["concepto"]
                pid=crear(k,item,len(ruta),D(0),D(0),titulo=True)
                importes[pid]=D(x["calculado"])
            else:
                f=filas[ruta]
                k=f["concepto"]
                q,pu=D(f["cantidad"]),D(f["precio_venta"])
                if not _exacto(q,dm):
                    error("Cantidad de presupuesto con precisión no representable.")
                pid=crear(k,item,len(ruta),q,pu)
                analisis(k,pid,D(conf["indirectos"]),frozenset({k}))
                medicion(f,pid,q)
                importes[pid]=D(f["importe"])
            mapa[item]=(pid,k)
        if set(seleccion)!=usados:
            error("Selección de mediciones no asociada al presupuesto.")
        reales,totales=db.calcular_totales(proyecto,conn=conn)
        if ({r["partida"]["id"]:_r2(D(str(r["total"]))) for r in reales}!=importes
                or _r2(D(str(totales["cd"])))!=D(eco["declarado"])):
            error("El presupuesto persistido difiere del original por partida o capítulo.")
        conn.execute("""CREATE TABLE IF NOT EXISTS proyectos_nativos_cyp (
            proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
            archivo_id INTEGER NOT NULL REFERENCES archivos_obra_cyp(id),
            mapa_json TEXT NOT NULL)""")
        traza={"partidas":mapa,"auxiliares":mapa_aux,"mediciones":mapa_med,
               "recursos":[(*k,v) for k,v in mapa_rec.items()],
               "precision":dm,"certificaciones_activas_importadas":False,
               "alcance":alcance,"huecos_no_indexados":m["huecos_no_indexados"],
               "bytes_no_indexados":sum(b-a for a,b in m["huecos_no_indexados"])}
        conn.execute("INSERT INTO proyectos_nativos_cyp VALUES (?,?,?)",
                     (proyecto,archivo,json.dumps(traza,ensure_ascii=True)))
        conn.execute("RELEASE importar_proyecto_cyp")
        return {"proyecto_id":proyecto,"archivo_id":archivo,
                "partidas":len(filas),"capitulos":len(caps),"auxiliares":len(mapa_aux),
                "mediciones_editables":len(mapa_med),"pem":eco["declarado"],
                "certificaciones_archivadas":len(m["certificados"]),
                "alcance":alcance,"bytes_no_indexados":traza["bytes_no_indexados"]}
    except BaseException:
        conn.execute("ROLLBACK TO importar_proyecto_cyp")
        conn.execute("RELEASE importar_proyecto_cyp")
        raise
