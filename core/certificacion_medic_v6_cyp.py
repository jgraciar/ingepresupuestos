# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de mediciones MEDIC v6 con historial y asociación IC v17.

Contraste de copias DBZ y resumen DG_DATCERTIF. Conserva los puestos
no certificados sin calificarlos. El precio almacenado es único para la
partida: reconstruir un histórico exige conciliación con todos los totales.
No autoriza importar una obra editable.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import re
from types import MappingProxyType
from core.lector_cyp import _Lector, FormatoCYPInvalido
from core.certificacion_historica_cyp import _numero
from core.relaciones_cyp import leer_relaciones
from core.resumen_certificaciones_cyp_v6 import leer_resumen_certificaciones_v6, _fecha

_MEDIC = re.compile(rb"MEDIC_[0-9]{8}")
_TABLA = re.compile(rb"TBLME_[0-9]{8}")


@dataclass(frozen=True)
class PuestoV6:
    cantidad: D
    auxiliar: D
    tabla: bytes | None


@dataclass(frozen=True)
class MedicionV6:
    clave: bytes
    puestos: tuple[PuestoV6, ...]
    precio: D | None
    historico: tuple[tuple[int, D], ...]
    indicadores: bytes

    def cantidad(self, ordinal):
        return next((q for n,q in reversed(self.historico) if n<=ordinal), D(0))

    def importe(self, ordinal):
        if self.precio is None:
            return D(0)
        with localcontext() as ctx:
            ctx.prec=60
            return (self.cantidad(ordinal)*self.precio).quantize(D(".01"),rounding=ROUND_HALF_UP)


def leer_medic_v6(registro):
    l=_Lector(registro.principal)
    if (not _MEDIC.fullmatch(registro.clave) or len(registro.secundario)
            or bytes(l.leer(4))!=b"\xff\xff\x06\x00"):
        raise FormatoCYPInvalido("Variante MEDIC v6 no contrastada.")
    n=l.entero()
    if not 5<=n<=260:
        raise FormatoCYPInvalido("Número de puestos MEDIC v6 no contrastado.")
    puestos=[]
    for j in range(n):
        if bytes(l.leer(2))!=b"\x02\x01":
            raise FormatoCYPInvalido("Indicador de puesto MEDIC v6 no contrastado.")
        q,aux=_numero(l),_numero(l)
        flag=l.entero(1); ref=None
        if flag==1:
            ref=bytes(l.leer(l.entero(2)))
            if not _TABLA.fullmatch(ref):
                raise FormatoCYPInvalido("Referencia TBLME v6 incoherente.")
        elif flag!=0:
            raise FormatoCYPInvalido("Indicador de referencia MEDIC v6 no contrastado.")
        if l.entero(2)!=0:
            raise FormatoCYPInvalido("Extensión MEDIC v6 no contrastada.")
        puestos.append(PuestoV6(q,aux,ref))
    cola=bytes(l.leer(len(l.datos)-l.pos))
    precio=None; historico=[]
    if n==5 and cola==bytes(14):
        pass
    elif (n>5 and len(cola)==18+5*(n-5) and cola[8]==1
          and cola[9]==n-5 and cola[10:14]==bytes(4) and cola[-4:]==bytes(4)):
        precio=_numero(_Lector(cola))
        for j,p in enumerate(puestos[5:]):
            fila=cola[14+5*j:19+5*j]
            ordinal=int.from_bytes(fila[:2],"little")+1
            if (fila[2:]!=b"\x01\x00\x00" or p.tabla is not None or p.auxiliar!=0
                    or (historico and ordinal!=historico[-1][0]+1)):
                raise FormatoCYPInvalido("Puesto histórico MEDIC v6 no contrastado.")
            historico.append((ordinal,p.cantidad))
    else:
        raise FormatoCYPInvalido("Cola MEDIC v6 no contrastada.")
    return MedicionV6(registro.clave,tuple(puestos),precio,tuple(historico),cola)


def asociar_mediciones_ic_v17(base, mediciones):
    """Solo capítulos v17 con filas de medición: referencias explícitas y
    verificación independiente contra el grafo secundario. No interpreta
    los bloques de relaciones de descompuestos ni capítulos sin mediciones.
    """
    refs={}
    for k,r in base.registros.items():
        if not k.startswith(b"IC"):
            continue
        bruto=bytes(r.principal)
        if b"MEDIC_" not in bruto:
            continue
        l=_Lector(bruto)
        if l.entero()!=17 or l.entero()!=0:
            raise FormatoCYPInvalido("Concepto con medición IC v17 no contrastado.")
        unidad=l.entero(2); flags=bytes(l.leer(7))
        if unidad!=0 or flags[:4]!=b"\x00\x03\x00\x00" or flags[4] not in (0,4,5,6) or flags[5:]!=b"\x01\x00":
            raise FormatoCYPInvalido("Capítulo IC v17 con medición no contrastado.")
        l.leer(l.entero(2));l.leer(l.entero(2))
        cab_fecha=bytes(l.leer(5))
        if cab_fecha[4]!=0:
            raise FormatoCYPInvalido("Cabecera económica IC v17 no contrastada.")
        _fecha(int.from_bytes(cab_fecha[:4],"little"))
        for _ in range(3): _numero(l)
        cab=bytes(l.leer(19))
        n=l.entero()
        n_partidas=int.from_bytes(cab[5:9],"little")
        n_capitulos=int.from_bytes(cab[9:11],"little")
        if n!=n_partidas+n_capitulos or not 1<=n<=10000:
            raise FormatoCYPInvalido("Número de filas IC v17 incoherente.")
        hijos=[]; capitulos=0
        for _ in range(n):
            if l.entero(1)!=1:
                raise FormatoCYPInvalido("Fila IC v17 no contrastada.")
            hijo=b"IC"+bytes(l.leer(l.entero(2)))
            hijos.append(hijo)
            meta=bytes(l.leer(53))
            flag=l.entero(1)
            if meta[2]==0x29 and flag==0:
                capitulos+=1
            elif meta[2] not in (0x20,0x21,0x22,0x23) or flag not in (0,1):
                raise FormatoCYPInvalido("Referencia de medición IC v17 no contrastada.")
            if hijo not in base.registros or k not in leer_relaciones(base.registros[hijo].secundario).superiores:
                raise FormatoCYPInvalido("Relación IC v17 no recíproca.")
            if flag==1:
                if l.entero(2)!=14:
                    raise FormatoCYPInvalido("Longitud de referencia IC v17 incoherente.")
                ref=bytes(l.leer(14))
                if ref not in mediciones or ref in refs:
                    raise FormatoCYPInvalido("Referencia IC v17 ausente o ambigua.")
                refs[ref]=(k,hijo)
            if l.entero()!=0:
                raise FormatoCYPInvalido("Extensión de fila IC v17 no contrastada.")
        cola=bytes(l.leer(len(l.datos)-l.pos))
        cola_con_importe=(len(cola)==20 and cola[:8]==b"\x00\x00\x00\x01\x01\x00\x00\x00"
                          and cola[-4:]==bytes(4))
        cola_vacia=cola==bytes(8) or (capitulos>0 and cola==bytes(6))
        if (capitulos!=n_capitulos or not (cola_vacia or cola_con_importe)
                or len(set(hijos))!=len(hijos)
                or set(hijos)!=set(leer_relaciones(r.secundario).inferiores)):
            raise FormatoCYPInvalido("Relaciones IC v17 no conciliadas.")
    if set(refs)!=set(mediciones):
        raise FormatoCYPInvalido("Mediciones sin asociación IC v17 inequívoca.")
    return MappingProxyType(refs)


def auditar_medic_v6(base, *, exigir_conciliacion=True):
    mediciones={k:leer_medic_v6(r) for k,r in base.registros.items() if k.startswith(b"MEDIC_")}
    if not mediciones:
        raise FormatoCYPInvalido("Base sin mediciones MEDIC v6.")
    tablas=set()
    for m in mediciones.values():
        for p in m.puestos:
            if p.tabla:
                t=base.registros.get(p.tabla)
                if (t is None or bytes(t.principal[:4])!=b"\xff\xff\x0b\x00"
                        or p.tabla in tablas):
                    raise FormatoCYPInvalido("Tabla MEDIC v6 ausente, repetida o no contrastada.")
                tablas.add(p.tabla)
    reg=base.registros.get(b"DG_DATCERTIF")
    resumen=leer_resumen_certificaciones_v6(reg) if reg is not None else ()
    if any(n>len(resumen) for m in mediciones.values() for n,_ in m.historico):
        raise FormatoCYPInvalido("Periodo MEDIC v6 fuera del resumen.")
    if any(m.historico and m.historico[-1][0]!=len(resumen) for m in mediciones.values()):
        raise FormatoCYPInvalido("Historial MEDIC v6 sin último periodo.")
    periodos=[]; previo=D(0)
    for s in resumen:
        acum=sum((m.importe(s.ordinal) for m in mediciones.values()),D(0))
        diferencia=acum-s.acumulado
        if exigir_conciliacion and diferencia!=0:
            raise FormatoCYPInvalido("Historial MEDIC v6 no conciliado con DG_DATCERTIF.")
        periodos.append({"ordinal":s.ordinal,"fecha":s.fecha,"acumulado":acum,
                         "importe_periodo":acum-previo,"diferencia":diferencia})
        previo=acum
    refs=asociar_mediciones_ic_v17(base,mediciones)
    return {"mediciones":MappingProxyType(mediciones),"referencias":refs,
            "tablas":len(tablas),"periodos":tuple(periodos),"importacion_autorizada":False}
