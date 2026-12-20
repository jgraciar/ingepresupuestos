# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría del resumen DG_DATCERTIF v6 y copias DBZ de Arquímedes/CYPE.

Interpretación contrastada con tres certificaciones de una obra francesa.
No crea periodos editables ni atribuye validez administrativa a un registro.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal as D
from pathlib import PureWindowsPath
import math
import re
import struct
from zipfile import ZipFile, BadZipFile
from core.lector_cyp import FormatoCYPInvalido, leer_base_directa, MAX_DESCOMPRIMIDO


@dataclass(frozen=True)
class CertificacionResumenV6:
    ordinal: int
    fecha: date
    iva_pct: D
    importe_periodo: D
    acumulado: D
    registro: bytes


def _fecha(n):
    try:
        # Años transcurridos desde 1900, mes y día en decimal empaquetado.
        return date(1900+n//10000,n//100%100,n%100)
    except ValueError as e:
        raise FormatoCYPInvalido('Fecha de certificación v6 no válida.') from e


def _decimal(v):
    if not math.isfinite(v) or abs(v)>1e15:
        raise FormatoCYPInvalido('Importe o porcentaje de certificación v6 no válido.')
    return D(str(v))


def leer_resumen_certificaciones_v6(registro):
    b=bytes(registro.principal)
    if (registro.clave!=b'DG_DATCERTIF' or len(registro.secundario)
            or len(b)<60 or b[:8]!=b'\xff\xff\x06\x00\x01\x00\x00\x01'):
        raise FormatoCYPInvalido('Cabecera de certificación v6 no contrastada.')
    n=struct.unpack_from('<I',b,32)[0]
    if n>10000 or 36+46*n+24>len(b):
        raise FormatoCYPInvalido('Número de certificaciones v6 incoherente.')
    res=[]; previo=D(0)
    for j in range(n):
        v=b[36+46*j:36+46*(j+1)]
        if v[0]!=3:
            raise FormatoCYPInvalido('Indicador de certificación v6 no contrastado.')
        iva,acum=map(_decimal,struct.unpack_from('<2d',v,1))
        f=_fecha(struct.unpack_from('<I',v,25)[0])
        if not 0<=iva<=100 or acum!=acum.quantize(D('.01')):
            raise FormatoCYPInvalido('Precisión o impuesto de certificación v6 inválido.')
        res.append(CertificacionResumenV6(j+1,f,iva,acum-previo,acum,v))
        previo=acum
    cola=b[36+46*n:]
    l=struct.unpack_from('<H',cola,18)[0]
    if len(cola)!=24+l:
        raise FormatoCYPInvalido('Pie de referencia v6 no contrastado.')
    _fecha(struct.unpack_from('<I',cola,20+l)[0])
    return tuple(res)


def auditar_copias_resumen_v6(fuente,descriptor):
    try:
        with ZipFile(fuente) as z:
            infos=z.infolist()
            if len(infos)>256 or sum(i.file_size for i in infos)>MAX_DESCOMPRIMIDO:
                raise FormatoCYPInvalido('Copia DBZ fuera de alcance.')
            pares={};tallos=set()
            for i in infos:
                p=PureWindowsPath(i.filename)
                m=re.fullmatch(r'\.([di])([0-9]{2})',p.suffix.lower())
                if m is None:continue
                tallos.add(p.stem.casefold())
                par=pares.setdefault(int(m[2]),{})
                if m[1] in par:
                    raise FormatoCYPInvalido('Componente DBZ duplicado.')
                par[m[1]]=i
            if len(tallos)!=1 or not pares:
                raise FormatoCYPInvalido('Copias DBZ ambiguas o ausentes.')
            salida=[]
            for n,par in sorted(pares.items()):
                if set(par)!={'d','i'}:
                    raise FormatoCYPInvalido('Copia DBZ incompleta.')
                base=leer_base_directa(descriptor,z.read(par['i']),z.read(par['d']),auditar_huecos=True)
                reg=base.registros.get(b'DG_DATCERTIF')
                if reg is None:
                    raise FormatoCYPInvalido('Resumen DG_DATCERTIF ausente.')
                salida.append({'copia':n,'registros':len(base.registros),
                               'certificaciones':leer_resumen_certificaciones_v6(reg),
                               'importacion_autorizada':False})
            return tuple(salida)
    except (OSError,BadZipFile,RuntimeError) as e:
        raise FormatoCYPInvalido('Archivo DBZ no válido.') from e
