# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de ZIP DBZ con instantáneas iNN/dNN y metadatos RVQ v5.

Las instantáneas son bases de registros independientes, no partes
incrementales del DAT actual. No se extraen archivos ni se autorizan
importaciones económicas por la mera validez del contenedor.
"""
from dataclasses import dataclass
from decimal import Decimal
from io import BytesIO
from types import MappingProxyType
from zipfile import ZipFile, BadZipFile
import math
import re
import stat
import struct
import zlib
from core.auditoria_indice_v4 import auditar_reserva_indice_v4
from core.certificacion_nativa_v6 import VarianteNoContrastada, exigir

_MAX = 256 * 1024 * 1024


@dataclass(frozen=True)
class RevisionDBZ:
    indice: int
    marca_temporal: int
    valor: Decimal
    indicador: int
    descripcion: str
    identificador_version: str
    metadatos: bytes
    registros: object
    reservas_externas: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class LecturaDBZ:
    revisiones: tuple[RevisionDBZ, ...]
    rvq: bytes
    importacion_autorizada: bool = False


def _rvq(b):
    exigir(len(b)>=6 and b[:2]==b'\x05\0', 'RVQ no contrastado.')
    n=int.from_bytes(b[2:6], 'little')
    exigir(1<=n<=100, 'Número de revisiones RVQ inválido.')
    p=6
    def tomar(k):
        nonlocal p
        exigir(0<=k<=len(b)-p, 'RVQ truncado.')
        t=b[p:p+k];p+=k
        return t
    def cadena():
        n=int.from_bytes(tomar(4),'little')
        exigir(n<=65536,'Cadena RVQ demasiado larga.')
        try:
            return tomar(2*n).decode('utf-16-le')
        except UnicodeError as exc:
            raise VarianteNoContrastada('Cadena RVQ inválida.') from exc
    res=[]
    for i in range(n):
        ini=p
        marca, v, flag = struct.unpack('<IdH',tomar(14))
        exigir(math.isfinite(v) and abs(v)<=10**15,'Valor RVQ inválido.')
        d= cadena(); ver=cadena()
        exigir(bool(ver),'Identificador RVQ ausente.')
        res.append((marca,Decimal(str(v)),flag,d,ver,b[ini:p]))
    exigir(p==len(b),'Datos finales RVQ no contrastados.')
    return res


def _registros(idx, dat):
    # Se valida el índice y se conserva la reserva externa, sin crear bytes.
    v=auditar_reserva_indice_v4(idx,dat)
    p=14; m=memoryview(dat); res={}
    for _ in range(v.registros):
        nk=struct.unpack_from('<H',idx,p)[0];p+=2
        k=idx[p:p+nk];p+=nk
        o,s,s2=struct.unpack_from('<III',idx,p);p+=12
        if s2:
            o2=struct.unpack_from('<I',idx,p)[0];p+=4
        else:
            o2=0
        res[k]=(m[o:o+s],m[o2:o2+s2])
    return MappingProxyType(res),v.reservas_externas


def leer_dbz(datos: bytes):
    exigir(isinstance(datos,bytes) and 4<=len(datos)<=_MAX
            and datos[:4]==b'PK\x03\x04','Contenedor DBZ no contrastado.')
    try:
        with ZipFile(BytesIO(datos)) as z:
            infos=z.infolist()
            exigir(3<=len(infos)<=201 and sum(i.file_size for i in infos)<=_MAX,
                   'Tamaño o número de componentes DBZ fuera de alcance.')
            archivos={}; base=None
            for i in infos:
                exigir(not i.flag_bits & 1 and not stat.S_ISLNK(i.external_attr>>16),
                       'Componente DBZ cifrado o no regular.')
                m=re.fullmatch(r'([^/\\:\x00]+)\.(rvq|[id][0-9]{2})',i.filename,re.I)
                exigir(m is not None, 'Nombre de componente DBZ no contrastado.')
                stem,ext=m.groups();ext=ext.lower()
                if base is None:base=stem
                exigir(stem==base and ext not in archivos,
                       'Base DBZ ambigua o componente duplicado.')
                archivos[ext]=i
            exigir('rvq' in archivos,'Falta RVQ.')
            rvq=z.read(archivos['rvq']); meta=_rvq(rvq)
            esperado={'rvq'} | {f'{p}{i:02}' for i in range(len(meta)) for p in 'id'}
            exigir(set(archivos)==esperado,'Pares de revisiones DBZ incompletos.')
            revs=[]
            for i, campos in enumerate(meta):
                idx=z.read(archivos[f'i{i:02}']);dat=z.read(archivos[f'd{i:02}'])
                res, reserva=_registros(idx,dat)
                revs.append(RevisionDBZ(i,*campos,res,reserva))
            return LecturaDBZ(tuple(revs),rvq)
    except (BadZipFile, OSError, RuntimeError, NotImplementedError, EOFError, zlib.error) as exc:
        raise VarianteNoContrastada('Archivo ZIP DBZ inválido.') from exc


def auditar_certificaciones_dbz(lectura: LecturaDBZ):
    """Contrasta una serie con una revisión inicial y otra por certificación.

    No generaliza esta secuencia a DBZ de revisiones arbitrarias. Requiere
    identidades de medición estables y un prefijo de periodos corroborado.
    Los importes de cada revisión se calculan con su propio precio.
    """
    from core.certificacion_nativa_v6 import auditar_v6, leer_medicion_v6
    exigir(len(lectura.revisiones)>=2, 'Serie de certificaciones DBZ incompleta.')
    anterior={}; historial=(); total_prev=Decimal(0); salida=[]
    for i, rev in enumerate(lectura.revisiones):
        r={k:bytes(v[0]) for k,v in rev.registros.items()
           if k.startswith((b'MEDIC_',b'MEDCER',b'TBLME')) or
           k in (b'DG_DATOSBDARQ',b'DG_DATCERTIF')}
        exigir(not any(k.startswith(b'MEDCER') for k in r),
               'Familias de certificación simultáneas no contrastadas.')
        exigir(b'DG_DATOSBDARQ' in r, 'Faltan condiciones económicas.')
        a=auditar_v6(r)
        periodos=a['periodos']
        exigir(periodos is not None and len(periodos)==i and rev.indice==i,
               'Secuencia de certificaciones DBZ no contrastada.')
        firmas=tuple((p.fecha,p.impuesto,p.acumulado) for p in periodos)
        exigir(firmas[:len(historial)]==historial,'Periodos históricos DBZ modificados.')
        actual={k:leer_medicion_v6(b) for k,b in r.items() if re.fullmatch(rb'MEDIC_[0-9]{8}',k)}
        exigir(i==0 or set(actual)==set(anterior),'Identidad de mediciones DBZ modificada.')
        exigir(i!=0 or all(m.importe is None for m in actual.values()),
               'La revisión inicial ya tiene ejecución.')
        diferencias=[]
        for k,m in actual.items():
            previo=anterior.get(k)
            imp_prev=previo.importe if previo and previo.importe is not None else Decimal(0)
            imp=m.importe if m.importe is not None else Decimal(0)
            diferencias.append({'clave':k,'cantidad_acumulada':m.puestos[-1].cantidad
                                if m.importe is not None else None,
                                'precio':m.precio,'importe_acumulado':m.importe,
                                'incremento':imp-imp_prev})
        suma=sum((d['incremento'] for d in diferencias),Decimal(0))
        declarado=periodos[-1].incremento if i else Decimal(0)
        exigir(suma==a['acumulado_calculado']-total_prev,'Incrementos DBZ incoherentes.')
        salida.append({'revision':i,'fecha':periodos[-1].fecha if i else None,
                       'importe_calculado':a['acumulado_calculado'],
                       'importe_declarado':a['acumulado_declarado'],
                       'diferencia_acumulada':a['diferencia'],
                       'incremento_calculado':suma,'incremento_declarado':declarado,
                       'diferencia_incremento':suma-declarado,
                       'partidas_certificadas':a['partidas_certificadas'],
                       'partidas':tuple(diferencias),'condiciones':a['condiciones']})
        historial=firmas;anterior=actual;total_prev=a['acumulado_calculado']
    return tuple(salida)
