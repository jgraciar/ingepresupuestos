# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de las variantes MEDIC/DG_DATCERTIF v6 y condiciones v24.

Lectura independiente del contenedor: no crea ni modifica obras. Solo se
admite la estructura contrastada; se conservan los campos no identificados.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import math
import re
import struct


class VarianteNoContrastada(ValueError):
    pass


def exigir(c, mensaje):
    if not c:
        raise VarianteNoContrastada(mensaje)


def numero(b, off):
    exigir(0 <= off <= len(b)-8, 'Número truncado.')
    n = struct.unpack_from('<d', b, off)[0]
    exigir(math.isfinite(n) and abs(n) <= 10**15, 'Magnitud no válida.')
    return D(str(n))


def centimos(n):
    return n.quantize(D('.01'), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class CondicionesV24:
    gastos_generales: D
    beneficio_industrial: D
    impuesto: D
    retencion: D
    registro: bytes


def leer_condiciones_v24(b):
    exigir(len(b) == 248 and b[:4] == b'\x18\0\0\0'
            and b[91:96] == b'\x03\0TVA', 'Configuración v24 no contrastada.')
    vals = tuple(numero(b, j) for j in (67, 75, 83, 147))
    exigir(all(0 <= x <= 100 for x in vals), 'Porcentaje fuera de alcance.')
    return CondicionesV24(*vals, b)


@dataclass(frozen=True)
class PeriodoV6:
    ordinal: int
    fecha: date
    impuesto: D
    acumulado: D
    incremento: D
    registro: bytes


def leer_resumen_v6(b):
    exigir(len(b) >= 60 and b[:8] == b'\xff\xff\x06\0\x01\0\0\x01',
            'Resumen v6 no contrastado.')
    n = struct.unpack_from('<I', b, 32)[0]
    fin = 36 + 46*n
    exigir(n <= 10000 and fin+24 <= len(b), 'Resumen truncado.')
    cola = b[fin:]
    exigir(int.from_bytes(cola[18:20], 'little') == len(cola)-24,
            'Pie de resumen no contrastado.')
    res = []
    anterior = D(0)
    for i in range(n):
        r = b[36+46*i:82+46*i]
        exigir(r[0] == 3, 'Indicador de periodo no contrastado.')
        t, a = numero(r, 1), numero(r, 9)
        exigir(0 <= t <= 100 and a == centimos(a), 'Importe o impuesto no válido.')
        f = int.from_bytes(r[25:29], 'little')
        try:
            fecha = date(1900+f//10000, f//100%100, f%100)
        except ValueError as exc:
            raise VarianteNoContrastada('Fecha de periodo no válida.') from exc
        exigir(not res or fecha > res[-1].fecha, 'Fechas de periodos no ordenadas.')
        res.append(PeriodoV6(i+1, fecha, t, a, a-anterior, r))
        anterior = a
    return tuple(res)


@dataclass(frozen=True)
class PuestoV6:
    cantidad: D
    auxiliar: D
    tabla: bytes | None


@dataclass(frozen=True)
class MedicionV6:
    puestos: tuple[PuestoV6, ...]
    precio: D | None
    importe: D | None
    indicadores: bytes


def leer_medicion_v6(b):
    exigir(len(b) >= 22 and b[:4] == b'\xff\xff\x06\0',
            'Medición v6 no contrastada.')
    n = struct.unpack_from('<I', b, 4)[0]
    exigir(5 <= n <= 260 and 8+21*n+14 <= len(b),
            'Número de puestos no contrastado.')
    p = 8
    puestos = []
    for _ in range(n):
        exigir(p+21 <= len(b) and b[p:p+2] == b'\x02\x01',
                'Indicador de puesto no contrastado.')
        q, aux = numero(b, p+2), numero(b, p+10)
        flag = b[p+18]
        p += 19
        ref = None
        if flag == 1:
            exigir(p+16 <= len(b) and b[p:p+2] == b'\x0e\0',
                    'Longitud de referencia no válida.')
            ref = b[p+2:p+16]
            exigir(re.fullmatch(rb'TBLME_[0-9]{8}', ref), 'Referencia no válida.')
            p += 16
        else:
            exigir(flag == 0, 'Indicador de referencia no contrastado.')
        exigir(b[p:p+2] == b'\0\0', 'Extensión de puesto no contrastada.')
        p += 2
        puestos.append(PuestoV6(q, aux, ref))
    cola = b[p:]
    if n == 5 and cola == bytes(14):
        return MedicionV6(tuple(puestos), None, None, cola)
    exigir(n >= 6 and len(cola) == 23+5*(n-6)
            and cola[8] == 1 and cola[9] == n-5
            and cola[10:14] == bytes(4) and cola[-4:] == bytes(4),
            'Pie de medición no contrastado.')
    precio = numero(cola, 0)
    with localcontext() as ctx:
        ctx.prec = 60
        importe = centimos(puestos[-1].cantidad * precio)
    return MedicionV6(tuple(puestos), precio, importe, cola)


def auditar_v6(registros):
    """Recibe mapa de clave binaria a contenido primario, ya desindexado."""
    condiciones = leer_condiciones_v24(registros[b'DG_DATOSBDARQ'])
    # Ausencia de cabecera se distingue de cabecera explícita con 0 periodos.
    periodos = leer_resumen_v6(registros[b'DG_DATCERTIF']) if b'DG_DATCERTIF' in registros else None
    mediciones = []
    for k, b in registros.items():
        if not k.startswith(b'MEDIC_') or re.fullmatch(rb'MEDIC_[0-9]{8}_CFG',k):
            continue
        exigir(re.fullmatch(rb'MEDIC_[0-9]{8}', k), 'Clave de medición no válida.')
        med = leer_medicion_v6(b)
        for p in med.puestos:
            exigir(p.tabla is None or p.tabla in registros, 'Tabla referenciada ausente.')
        mediciones.append(med)
    exigir(mediciones, 'No existen mediciones contrastadas.')
    certificados = [m for m in mediciones if m.importe is not None]
    calculado = sum((m.importe for m in certificados), D(0))
    declarado = None if periodos is None else periodos[-1].acumulado if periodos else D(0)
    return {'condiciones': condiciones, 'periodos': periodos,
            'mediciones': len(mediciones), 'partidas_certificadas': len(certificados),
            'acumulado_calculado': calculado, 'acumulado_declarado': declarado,
            'diferencia': None if declarado is None else calculado-declarado,
            'importacion_autorizada': False}
