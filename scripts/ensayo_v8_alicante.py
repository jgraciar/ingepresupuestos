# SPDX-License-Identifier: GPL-3.0-or-later
"""Ensayo de escritura de estructuras B/C/R V8 y retorno desde ellas.

No es un exportador de obra nativa completo: la cabecera PZ8 es de prueba
y no se conoce aún la escritura de M/J ni los campos del pie económico.
El BC3 de retorno se obtiene exclusivamente del binario generado, nunca
copiando las mediciones del original. Los cambios se cuantifican aparte.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal as D, ROUND_HALF_UP
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import struct
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from core.bc3_importer import leer_bc3, guardar_presupuesto_bc3, _Calculo
from core.catalogo_v8 import leer_catalogo_v8
from core.lector_cyp import FormatoCYPInvalido

FIN=b"\xff"*4
COD=re.compile(r"[A-Za-z0-9_.%+-]{1,13}")


def u16(p,o,n):
    struct.pack_into("<H",p,o,n)


def direccion(pg,off):
    v=pg*512+off-2
    return struct.pack("<HH",v>>16,v&65535)


def puntero(pg,slot=0):
    return b"\x00"+struct.pack("<H",pg)+bytes([slot])


def numero(x):
    n=float(x)
    if not math.isfinite(n):
        raise FormatoCYPInvalido("Número no finito.")
    return struct.pack("<d",n)


def cadena(tag,s):
    b=s.encode("cp1252")
    if b"\x00" in b:
        raise FormatoCYPInvalido("Cadena con NUL.")
    return bytes([tag])+b+b"\x00" if b else b""


class Tabla:
    def __init__(self,esquema):
        self.esquema=esquema
        self.paginas=[]
    def nueva(self,tipo):
        n=len(self.paginas)+1
        if n>65000:
            raise FormatoCYPInvalido("Límite de páginas del ensayo.")
        p=bytearray(512)
        p[:2]=tipo
        u16(p,2,n)
        self.paginas.append(p)
        return n,p
    def variable(self,b):
        # Un fragmento por página, conservando el enlace real observado.
        trozos=[b[i:i+480] for i in range(0,len(b),480)] or [b""]
        if len(trozos)>256:
            raise FormatoCYPInvalido("Texto superior al límite de cadenas.")
        primero=len(self.paginas)+1
        for i,t in enumerate(trozos):
            n,p=self.nueva(b"\x00V")
            u16(p,10,1)
            ref=puntero(n+1) if i+1<len(trozos) else FIN
            bloque=ref+t
            p[12:12+len(bloque)]=bloque
            u16(p,510,12)
            u16(p,508,12+len(bloque))
        return puntero(primero)
    def fijos(self,rs,ancho):
        resultado=[]
        capacidad=(512-8)//ancho
        for i in range(0,len(rs),capacidad):
            n,p=self.nueva(b"\x00D")
            lote=rs[i:i+capacidad]
            u16(p,4,0x8000|len(lote))
            u16(p,6,1)
            for j,r in enumerate(lote):
                off=8+j*ancho
                if len(r)!=ancho:
                    raise AssertionError("Longitud fija incorrecta.")
                p[off:off+ancho]=r
                resultado.append((direccion(n,off),p,off))
        return resultado
    def indice(self,tipo,entradas,ancho,capacidad=None):
        capacidad=capacidad or (512-16)//ancho
        for i in range(0,len(entradas),capacidad):
            n,p=self.nueva(tipo)
            lote=entradas[i:i+capacidad]
            u16(p,6,len(lote))
            for j,e in enumerate(lote):
                if len(e)!=ancho:
                    raise AssertionError("Longitud de índice incorrecta.")
                off=16+j*ancho
                p[off:off+ancho]=e
    def bytes(self):
        if not self.paginas:
            self.nueva(b"\x00D")
        grupos=(len(self.paginas)+125)//126
        cab=bytearray(512)
        cab[:8]=b"FC\x00\x00\x01\x00\x00\x00"
        u16(cab,8,512)
        struct.pack_into("<HHH",cab,20,*self.esquema)
        u16(cab,76,grupos)
        actual=bytearray(cab)
        struct.pack_into("<I",actual,4,2)
        pp=[]
        for g in range(grupos):
            p=bytearray(512)
            p[:2]=b"PP"
            struct.pack_into("<HH",p,2,g+1,2)
            for j,pg in enumerate(self.paginas[g*126:(g+1)*126]):
                pos=8+j*4
                p[pos:pos+2]=pg[:2]
                u16(p,pos+2,2+grupos+g*126+j)
            pp.append(p)
        paginas=[cab,actual]+pp+self.paginas
        if len(paginas)>3842:
            paginas[3842:3842]=[bytes(512)]*8
        return b"".join(paginas)


def construir(bc,destino):
    calc=_Calculo(bc)
    c=bc["conceptos"]
    caps=bc["capitulos"]
    if not bc["raiz"] or not caps:
        raise FormatoCYPInvalido("Raíz o capítulos ausentes.")
    mapeo={}
    usados=set()
    # Reservar códigos que pueden mantenerse antes de generar equivalencias.
    for k in c:
        if COD.fullmatch(k) and (not calc.porcentaje(k) or "%" in k) and k.casefold() not in usados:
            mapeo[k]=k
            usados.add(k.casefold())
    for k in c:
        if k not in mapeo:
            i=len(mapeo)
            pref="%Z" if calc.porcentaje(k) else "Z"
            while True:
                nuevo=pref+f"{i:010d}"
                if nuevo.casefold() not in usados:
                    break
                i+=1
            mapeo[k]=nuevo
            usados.add(nuevo.casefold())
    def clave(k):
        return mapeo[k].encode("ascii").ljust(13,b" ")
    tc,tr,tb=Tabla((1,13,19)),Tabla((3,28,50)),Tabla((1,34,48))
    claves=[]
    rs=[]
    tipos={}
    for k,v in c.items():
        tipo=4 if k in caps else 9 if calc.porcentaje(k) else {1:6,2:7,3:8}.get(v["tipo"],5)
        tipos[k]=tipo
        reg=b"\x02"+bytes([tipo])+cadena(5,v["unidad"])+cadena(6,v["resumen"])
        if k==bc["raiz"]:
            reg+=cadena(7,bc["divisa"] or "EUR")
        reg+=b"\x09"+numero(v["precio"])+b"\x3a\x01"
        kf=clave(k)
        claves.append(kf)
        rs.append(kf+tc.variable(reg)+b"\x01\x00")
    refs=tc.fijos(rs,19)
    tc.indice(b"\x00\x80",sorted(k+d+bytes(4) for k,(d,_,_) in zip(claves,refs)),21,12)
    rs=[]
    claves=[]
    padres=[]
    incidencias=[]
    esperadas={}
    for padre,ls in bc["descomp"].items():
        if padre not in c:
            raise FormatoCYPInvalido("Padre ausente del catálogo.")
        cuentas=Counter()
        previas=[]
        importes=calc.importes(padre) if padre not in caps else []
        explicitos=any(p for *_,p in ls)
        for i,(h,fac,ren,pcts) in enumerate(ls):
            if h not in c:
                raise FormatoCYPInvalido("Hijo ausente del catálogo.")
            ocurrencia=cuentas[h]
            cuentas[h]+=1
            if ocurrencia>=2:
                raise FormatoCYPInvalido("Más de dos ocurrencias: variante aún no interpretada.")
            suf=b"  " if ocurrencia==0 else b" 0"
            ident=clave(padre)+clave(h)+suf
            cant=calc.cantidad_linea(padre,h,fac,ren)
            if padre in caps:
                # Campo de valor ya leído en R; su interpretación como
                # metrado de obra es una hipótesis de escritura del ensayo.
                valor=cant
                reg=b"\x01\x02\x00\x0e"+numero(valor)
            elif calc.porcentaje(h):
                base=sum(previas[j][2] for j in calc._cubiertas(h,ls,previas,explicitos))
                valor=base/100
                reg=b"\x0e"+numero(valor)
                if abs(c[h]["precio"]/100-cant)>1e-10:
                    incidencias.append([padre,h,"Tasa de la línea distinta de la del concepto."])
            else:
                valor=cant
                reg=b"\x0e"+numero(valor)
            if padre not in caps:
                # Calcular sobre el modelo BC3 de entrada, no sobre el lector V8.
                previas.append(importes[i])
            if fac!=1 or pcts:
                incidencias.append([padre,h,"Factor/coeficiente separado o máscara explícita no representados como campos independientes."])
            claves.append(ident)
            padres.append(padre)
            rs.append(ident+tr.variable(reg)+FIN+FIN+bytes(8)+b"\x01\x00")
            esperadas[ident]=valor
    refs=tr.fijos(rs,50)
    por_padre=defaultdict(list)
    for k,p,ref in zip(claves,padres,refs):
        por_padre[p].append(ref)
    ind=[]
    for p,ls in por_padre.items():
        for i,(d,pg,off) in enumerate(ls):
            pg[off+32:off+36]=ls[i-1][0] if i else FIN
            pg[off+36:off+40]=ls[i+1][0] if i+1<len(ls) else FIN
        ind.append(clave(p)+ls[0][0]+ls[-1][0]+bytes(4))
    tr.indice(b"\x00\x80",sorted(ind),25,19)
    tr.indice(b"\x00\x82",sorted(k+d+bytes(4) for k,(d,_,_) in zip(claves,refs)),36,7)
    rs=[]
    claves=[]
    for k,s in bc["textos"].items():
        if k not in c:
            incidencias.append([k,"","Texto sin concepto."])
            continue
        b=s.encode("cp1252")
        kf=b"\x03"+clave(k)
        r=bytearray(48)
        r[:14]=kf
        struct.pack_into("<I",r,18,len(b))
        r[34:38]=tb.variable(b)
        u16(r,46,1)
        rs.append(bytes(r))
        claves.append(kf)
    refs=tb.fijos(rs,48)
    tb.indice(b"\x00\x80",sorted(k+d+bytes(8) for k,(d,_,_) in zip(claves,refs)),26,10)
    with ZipFile(destino,"w",compression=ZIP_DEFLATED) as z:
        z.writestr("alicante.pz8",b"8.0 ")
        for nombre,t in (("B",tb),("C",tc),("R",tr)):
            z.writestr("alicante"+nombre+".pt8",t.bytes())
    return mapeo,tipos,esperadas,incidencias


def retorno(cat,ruta):
    """Reconstrucción de prueba de cantidades globales, no medición detallada."""
    eco=cat.economia
    c={**eco.conceptos,**eco.conceptos_sin_precio}
    if eco.pendientes or cat.relaciones.pendientes or cat.textos.pendientes or cat.orden.pendientes:
        raise FormatoCYPInvalido("La lectura de la muestra generada no es íntegra.")
    caps={k for k,v in c.items() if v.tipo==4}
    hijos={r.hijo for r in cat.relaciones.relaciones.values() if r.padre in caps}
    raiz,=caps-hijos
    def codigo(k):
        return k.decode("ascii")+("##" if k==raiz else "#" if k in caps else "")
    div=c[raiz].divisa or "EUR"
    lineas=["~V|IngePresupuestos|FIEBDC-3/2016|Ensayo V8||ANSI||2|",
            "~K|\\2\\3\\3\\2\\2\\2\\2\\"+div+"|||"]
    for k,v in c.items():
        t={4:0,5:0,6:1,7:2,8:3,9:4}[v.tipo]
        lineas.append(f"~C|{codigo(k)}|{v.unidad}|{v.resumen}|{v.precio}||{t}|")
        if k in cat.textos.textos:
            s=cat.textos.textos[k].decode("cp1252")
            lineas.append(f"~T|{codigo(k)}|{s}|")
    for p,ks in cat.orden.ordenes.items():
        partes=[]
        for k in ks:
            r=cat.relaciones.relaciones[k]
            q=c[r.hijo].precio/D(100) if r.clase=="porcentaje_pendiente" else r.valor_explicito
            if q is None:
                raise FormatoCYPInvalido("Cantidad no recuperada.")
            partes.extend((codigo(r.hijo),"1",format(q,"f")))
        lineas.append("~D|"+codigo(p)+"|"+"\\".join(partes)+"\\|")
    ruta.write_bytes(("\r\n".join(lineas)+"\r\n").encode("cp1252"))


def importar_y_resumir(ruta,dbfile,dm):
    from core import database as db
    seed=Path(__file__).resolve().parents[1]/"presupuestos_seed.db"
    shutil.copyfile(seed,dbfile)
    db.DB_PATH=dbfile
    db.init_db()
    db.set_decimales_metrado(dm)
    pid,resumen,_=guardar_presupuesto_bc3(str(ruta))
    with closing(db.get_db()) as c:
        filas=[dict(r) for r in c.execute("SELECT item,descripcion,unidad,metrado,precio_unitario "
            "FROM partidas WHERE proyecto_id=? AND es_titulo=0 AND COALESCE(es_subanalisis,0)=0 ORDER BY item",(pid,))]
        n=c.execute("SELECT COUNT(*) FROM metrados_detalle m JOIN partidas p ON p.id=m.partida_id WHERE p.proyecto_id=?",(pid,)).fetchone()[0]
    pem=sum((D(str(r["metrado"]))*D(str(r["precio_unitario"]))).quantize(D(".01"),rounding=ROUND_HALF_UP) for r in filas)
    return {"resumen":resumen,"filas":filas,"pem":str(pem),"lineas_medicion":n}


def ensayo(origen,destino):
    destino.mkdir(parents=True,exist_ok=True)
    bc=leer_bc3(str(origen))
    informe={"naturaleza":"Ensayo binario B/C/R, no exportación nativa completa.",
             "compatibilidad_programa_original":False,"mediciones_detalladas_nativas":False,
             "certificaciones_nativas":False,"sha256_origen":hashlib.sha256(origen.read_bytes()).hexdigest(),
             "conceptos_origen":len(bc["conceptos"]),"mediciones_origen":len(bc["mediciones"]),
             "lineas_medicion_origen":sum(len(x["lineas"]) for x in bc["mediciones"]),
             "pie_original":bc["k"]}
    with TemporaryDirectory() as d:
        inicial=importar_y_resumir(origen,Path(d)/"original.db",bc["decimales_medicion"])
        informe["primera_importacion"]=inicial
        nativo=destino/"alicante_ensayo_pz8.zip"
        mapeo,tipos,esperadas,incidencias=construir(bc,nativo)
        cat=leer_catalogo_v8(nativo)
        eco=cat.economia
        c={**eco.conceptos,**eco.conceptos_sin_precio}
        assert len(c)==len(bc["conceptos"])
        for k,v in bc["conceptos"].items():
            x=c[mapeo[k].encode("ascii")]
            assert x.resumen==v["resumen"] and x.unidad==v["unidad"] and x.precio==D(str(v["precio"]))
        assert len(cat.relaciones.relaciones)==len(esperadas)
        for k,v in esperadas.items():
            ident=(k[:13].rstrip(b" "),k[13:26].rstrip(b" "),k[26:28])
            assert cat.relaciones.relaciones[ident].valor_explicito==D(str(v))
        for k,s in bc["textos"].items():
            if k in mapeo:
                assert cat.textos.textos[mapeo[k].encode("ascii")]==s.encode("cp1252")
        informe.update({"conceptos_recuperados":len(c),"relaciones_recuperadas":len(esperadas),
                        "textos_recuperados":len(cat.textos.textos),"mapeos_codigo":{k:v for k,v in mapeo.items() if k!=v},
                        "incidencias_escritura":incidencias})
        vuelta=destino/"alicante_releido_desde_ensayo.bc3"
        retorno(cat,vuelta)
        # Reimportación en una base distinta: no se reutiliza el primer proyecto.
        final=importar_y_resumir(vuelta,Path(d)/"retorno.db",bc["decimales_medicion"])
        informe["segunda_importacion"]=final
        a={r["item"]:r for r in inicial["filas"]}
        b={r["item"]:r for r in final["filas"]}
        informe["partidas_diferentes"]=[{"item":k,"original":a.get(k),"retorno":b.get(k)}
                                      for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)]
        informe["diferencia_pem"]=str(D(final["pem"])-D(inicial["pem"]))
        informe["cierre_importador"]=False
    (destino/"contraste.json").write_text(json.dumps(informe,ensure_ascii=False,indent=2),"utf-8")
    print(json.dumps({k:v for k,v in informe.items() if k not in ("primera_importacion","segunda_importacion","partidas_diferentes","incidencias_escritura","mapeos_codigo")},ensure_ascii=False))
    print("PEM original:",inicial["pem"],"PEM retorno:",final["pem"])
    print("Partidas distintas:",len(informe["partidas_diferentes"]),"Mediciones detalladas:",inicial["lineas_medicion"],"→",final["lineas_medicion"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("origen",type=Path)
    p.add_argument("destino",type=Path)
    a=p.parse_args()
    ensayo(a.origen,a.destino)
