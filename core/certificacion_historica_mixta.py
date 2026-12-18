# SPDX-License-Identifier: GPL-3.0-or-later
"""Certificaciones MEDCER v3/v4/v6 mezcladas, con periodos explícitos.

Variante observada en una base histórica con cinco periodos y una única
tarifa certificada por partida. No presupone gestión de revisiones de precio.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal as D, localcontext
import re
from core.certificacion_nativa_v6 import exigir, numero, centimos, VarianteNoContrastada


@dataclass(frozen=True)
class PuestoHistorico:
    cantidad: D
    auxiliar: D
    tabla: bytes | None


@dataclass(frozen=True)
class MEDCERMixto:
    version: int
    puestos: tuple[PuestoHistorico | None,...]
    precio: D
    periodos: tuple[tuple[int,D],...]
    registro: bytes


def leer_medcer_mixto(b):
    exigir(len(b)>=8 and b[:2]==b'\xff\xff','Cabecera MEDCER inválida.')
    v=int.from_bytes(b[2:4],'little')
    exigir(v in (3,4,6),'Variante MEDCER no contrastada.')
    n=int.from_bytes(b[4:8],'little')
    base=5 if v==6 else 3
    exigir(base<n<=base+255,'Número de puestos MEDCER no contrastado.')
    p=8
    def leer(k):
        nonlocal p
        exigir(0<=k<=len(b)-p,'MEDCER truncado.')
        x=b[p:p+k];p+=k;return x
    def u(k=1):return int.from_bytes(leer(k),'little')
    puestos=[]
    for i in range(n):
        marca=leer(2 if v==6 else 1)
        if v==6 and marca==b'\x02\0':
            exigir(i in (3,4),'Puesto MEDCER vacío fuera de posición contrastada.')
            puestos.append(None)
            continue
        exigir(marca=={3:b'\0',4:b'\1',6:b'\x02\x01'}[v],
                'Marcador de puesto MEDCER no contrastado.')
        q,aux=numero(b,p),numero(b,p+8);leer(16)
        f=u();ref=None
        if f==1:
            ref=leer(u(2))
            exigir(re.fullmatch(rb'TBLME(?:D[ 0-9]{8}|_[0-9]{8})',ref),
                    'Referencia MEDCER inválida.')
        else:exigir(f==0,'Indicador de referencia MEDCER no contrastado.')
        if v>=4:exigir(leer(2)==bytes(2),'Extensión MEDCER no contrastada.')
        puestos.append(PuestoHistorico(q,aux,ref))
    cola=b[p:]
    np=n-base
    extra=44 if v>=4 else 0
    exigir(len(cola)==14+5*np+extra and cola[8]==1 and cola[9]==np
            and cola[10:14]==bytes(4),'Pie MEDCER no contrastado.')
    if v>=4:
        # Extensión observada de 44 bytes: se conserva íntegra, sin darle
        # significado. La variante contiene un entero inicial y relleno.
        exigir(cola[-40:]==bytes(40),'Extensión del pie MEDCER no contrastada.')
    precio=numero(cola,0)
    periodos=[]
    for i in range(np):
        x=cola[14+5*i:19+5*i]
        exigir(x[2:]==b'\1\0\0','Indicador de periodo MEDCER no contrastado.')
        ordinal=int.from_bytes(x[:2],'little')
        exigir(not periodos or ordinal==periodos[-1][0]+1,'Periodos MEDCER no consecutivos.')
        puesto=puestos[base+i]
        exigir(puesto is not None,'Puesto certificado vacío.')
        periodos.append((ordinal,puesto.cantidad))
    if v==6:
        exigir(puestos[3:5]==[None,None],'Marcadores v6 no contrastados.')
    return MEDCERMixto(v,tuple(puestos),precio,tuple(periodos),b)


@dataclass(frozen=True)
class PeriodoHistorico:
    ordinal: int
    fecha: date
    impuesto: D
    acumulado: D
    registro: bytes


def leer_resumen_v5_periodos(b):
    exigir(len(b)>=56 and b[:8]==b'\xff\xff\x05\0\x01\0\0\x01',
            'Cabecera de certificaciones v5 no contrastada.')
    n=int.from_bytes(b[32:36],'little');fin=36+46*n
    exigir(n<=10000 and fin+20<=len(b),'Resumen v5 truncado.')
    cola=b[fin:]
    exigir(int.from_bytes(cola[18:20],'little')==len(cola)-20,'Pie de resumen v5 no contrastado.')
    salida=[]
    for i in range(n):
        r=b[36+46*i:82+46*i]
        exigir(r[0]==3,'Indicador de periodo v5 no contrastado.')
        t,a=numero(r,1),numero(r,9)
        exigir(0<=t<=100 and centimos(a)==a,'Impuesto o acumulado fuera de alcance.')
        f=int.from_bytes(r[25:29],'little')
        try:fecha=date(1900+f//10000,f//100%100,f%100)
        except ValueError as exc:raise VarianteNoContrastada('Fecha de periodo no válida.') from exc
        exigir(not salida or fecha>salida[-1].fecha,'Fechas de periodos no ordenadas.')
        salida.append(PeriodoHistorico(i,fecha,t,a,r))
    return tuple(salida)


def auditar_certificaciones_mixtas(registros):
    exigir(b'DG_DATCERTIF' in registros,'Resumen v5 ausente.')
    periodos=leer_resumen_v5_periodos(registros[b'DG_DATCERTIF'])
    exigir(periodos,'Sin periodos registrados.')
    meds={}
    for k,b in registros.items():
        if not k.startswith(b'MEDCER'):continue
        exigir(re.fullmatch(rb'MEDCER[ 0-9]{8}',k),'Clave MEDCER inválida.')
        m=leer_medcer_mixto(b)
        for q in m.puestos:
            exigir(q is None or q.tabla is None or q.tabla in registros,'Tabla MEDCER ausente.')
        inds=[i for i,_ in m.periodos]
        # Solo se ha contrastado la presencia de todos los periodos desde
        # la primera certificación de la partida hasta el último de la obra.
        exigir(inds==list(range(inds[0],len(periodos))),
                'Historial parcial o discontinuo no contrastado.')
        meds[k]=m
    exigir(meds,'No existen mediciones MEDCER contrastadas.')
    totales=[D(0)]*len(periodos)
    with localcontext() as ctx:
        ctx.prec=60
        for m in meds.values():
            for i,q in m.periodos:
                totales[i]+=centimos(q*m.precio)
    return {'mediciones':meds,'periodos':periodos,'recalculados':tuple(totales),
            'diferencias':tuple(v-p.acumulado for v,p in zip(totales,periodos)),
            'importacion_autorizada':False}
