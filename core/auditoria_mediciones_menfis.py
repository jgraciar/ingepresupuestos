# SPDX-License-Identifier: GPL-3.0-or-later
"""Mediciones Menfis 41000: índice directo i41000 o disperso j41000.

Contrasta el total del bloque sin compresión con la relación 20000.
Los bloques comprimidos se inventarían sin intentar interpretar su contenido.
"""
from collections import Counter
from decimal import Decimal as D
import io
import struct
from core.mediciones_ole_41000 import leer_lineas_41000
from core.auditoria_menfis_ole import CFB,LIMITE,REQUERIDOS,leer_tablas_menfis,_valor

_MARCA=bytes.fromhex('15cd5b07b168de3a')

def auditar_flujo_mediciones(b,i,j,relaciones):
    if (i is None)==(j is None) or len(b)<32 or len(b)>LIMITE or b[:8]!=_MARCA:
        raise ValueError('Índice o flujo de mediciones Menfis no contrastado.')
    tam,n,*resto=struct.unpack_from('<6I',b,8)
    if tam!=len(b)-32 or not 1<=n<=1000000:
        raise ValueError('Cabecera de mediciones Menfis incoherente.')
    if i is not None:
        if len(i)%4 or len(i)>4000000:raise ValueError('Índice directo Menfis incoherente.')
        entradas=[(k+1,o) for k,(o,) in enumerate(struct.iter_unpack('<I',i)) if o]
    else:
        if len(j)%8 or len(j)>8000000:raise ValueError('Índice disperso Menfis incoherente.')
        entradas=list(struct.iter_unpack('<II',j))
    if len(entradas)!=n or len({k for k,_ in entradas})!=n:
        raise ValueError('Número de mediciones Menfis incoherente.')
    filas=[];rangos=[]
    for rid,o in entradas:
        if rid not in relaciones or o<32 or o%32 or o>len(b)-32 or b[o:o+8]!=_MARCA:
            raise ValueError('Referencia de medición Menfis incoherente.')
        anterior,rid2,original,guardado,relleno,indicador=struct.unpack_from('<6I',b,o+8)
        if rid!=rid2 or not 0<guardado<=original<=LIMITE or o+32+guardado+relleno>len(b):
            raise ValueError('Bloque de mediciones Menfis incoherente.')
        fin=o+32+guardado+relleno
        if fin%32 or (anterior and (anterior<32 or anterior%32 or anterior>=o)):
            raise ValueError('Alineación de medición Menfis incoherente.')
        rangos.append((o,fin))
        v=b[o+32:o+32+guardado]
        fila={'relacion':rid,'offset':o,'bytes_originales':original,'bytes_guardados':guardado,
              'cantidad_relacion':str(relaciones[rid].campo44)}
        if guardado!=original:
            fila['estado']='comprimido'
        elif len(v)>=32 and v[:3]==b'\x01\x02\x03':
            q=_valor(v,24);delta=abs(q-relaciones[rid].campo44)
            fila.update(cantidad_bloque=str(q),diferencia=str(delta),
                        estado='exacto' if delta<D('.00000001') else 'redondeo_2' if delta<=D('.00500001') else 'diferente')
            try:
                fila['detalle']=leer_lineas_41000(v)
            except ValueError as exc:
                fila['detalle']={'estado':'no_contrastado','motivo':str(exc)}
        else:
            fila['estado']='variante_no_interpretada'
        filas.append(fila)
    rangos.sort()
    if any(sig[0]<ant[1] for ant,sig in zip(rangos,rangos[1:])):
        raise ValueError('Bloques de mediciones Menfis solapados.')
    return {'indice':'i41000' if i is not None else 'j41000','bloques':n,
            'estados':dict(Counter(f['estado'] for f in filas)),
            'estados_detalle':dict(Counter(f.get('detalle', {}).get('estado', 'sin_detalle') for f in filas)),
            'filas':filas,
            'importacion_autorizada':False}

def auditar_mediciones_menfis(datos):
    if not isinstance(datos,bytes) or not 512<=len(datos)<=LIMITE or not datos.startswith(CFB):
        raise ValueError('Contenedor Menfis OLE no contrastado.')
    from xlrd.compdoc import CompDoc
    c=CompDoc(datos,logfile=io.StringIO())
    b=c.get_named_stream('41000')
    if b is None:return None
    t=leer_tablas_menfis({k:c.get_named_stream(k) for k in REQUERIDOS})
    return auditar_flujo_mediciones(b,c.get_named_stream('i41000'),c.get_named_stream('j41000'),
                                   {r.id:r for r in t['relaciones']})
