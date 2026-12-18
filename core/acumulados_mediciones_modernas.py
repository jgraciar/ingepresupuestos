# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura conservadora de campos numéricos de medición.
No se identifica un índice con una fase de certificación sin evidencia.
"""
from dataclasses import dataclass
from decimal import Decimal
from collections import defaultdict
import math
import struct
from core.mediciones_modernas import leer_mediciones_modernas


@dataclass(frozen=True)
class AcumuladoMedicion:
    medicion: object
    indicadores: tuple[tuple[int,int], ...]
    subtotales: tuple[tuple[int,Decimal], ...]
    acumulados: tuple[tuple[int,Decimal], ...]
    parcial: Decimal | None
    indicador_22: int | None
    fin_interpretado: int


def _leer_campos(datos, m, familia, *, auditoria_12_11=False):
    p=m.fin_interpretado
    fin=m.fin_registro
    if not 0<=p<fin<=len(datos) or familia not in (10,12):
        raise ValueError('Límites de medición incoherentes.')
    valores={};ultimo=0
    tag_acumulado=24 if familia==10 else 23
    anchos={20:3,21:9,tag_acumulado:9}
    anchos.update({22:1} if familia==10 else {26:8})
    while p<fin:
        t=datos[p]
        if t==0:
            if p+1!=fin:raise ValueError('Terminador anticipado.')
            p+=1;break
        if t not in anchos:break
        n=anchos[t]
        if t<ultimo or p+1+n>fin:raise ValueError('Campo numérico incoherente.')
        ultimo=t
        v=datos[p+1:p+1+n];p+=1+n
        k=v[0] if t in (20,21,tag_acumulado) else 0
        if (t,k) in valores:raise ValueError('Campo numérico duplicado.')
        if t==20:x=int.from_bytes(v[1:], 'little')
        elif t==22:x=v[0]
        else:
            d=struct.unpack('<d',v[-8:])[0]
            if not math.isfinite(d) or abs(d)>10**15:raise ValueError('Cantidad no válida.')
            x=Decimal(str(d))
        valores[t,k]=x
    if (20,0) not in valores:
        # Variante observada en 12/11: un acumulado principal y, en
        # algunos casos, un parcial sin indicador explícito. No sustituir
        # el indicador ausente por cero ni inferir su inclusión.
        permitidos={(23,0),(26,0)}
        if not (auditoria_12_11 and familia==12 and (23,0) in valores
                and set(valores)<=permitidos and p<fin and datos[p] in (27,44)):
            raise ValueError('Indicador principal ausente.')
    def recoger(t):return tuple(sorted((k,v) for (a,k),v in valores.items() if a==t))
    return AcumuladoMedicion(m,recoger(20),recoger(21),recoger(tag_acumulado),valores.get((26,0)),valores.get((22,0)),p)


def leer_acumulados_modernos(datos):
    ms=leer_mediciones_modernas(datos)
    familia=struct.unpack_from('<H',datos)[0]
    return tuple(_leer_campos(datos,m,familia) for m in ms)


def sumar_subtotales_observados(registros, *, indice=0):
    """Suma subtotales presentes por pareja; no elige el último registro.

    No convierte ausencia en cero. Es una proyección de contraste para
    las revisiones de familia 12, no una regla de certificación.
    """
    grupos=defaultdict(list)
    for r in registros:
        grupos[r.medicion.padre,r.medicion.hijo].extend(v for k,v in r.subtotales if k==indice)
    return {k:sum(v,Decimal(0)) if v else None for k,v in grupos.items()}
