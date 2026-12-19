# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura acotada del prefijo de condiciones económicas DG_DATOSBDARQ v24.

No se atribuye una semántica uniforme a los tres primeros porcentajes ni se
infiere una retención según la longitud de nombres u otros campos variables.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext, DecimalException
from core.certificacion_nativa_v6 import exigir, numero, VarianteNoContrastada


@dataclass(frozen=True)
class EconomiaV24:
    desplazamiento: int
    porcentajes_costes: tuple[D,D,D]
    gastos_generales: D
    beneficio_industrial: D
    impuesto: D
    etiqueta_impuesto: bytes
    retencion: D | None
    registro: bytes


# Solo prefijos de tamaños/estructuras contrastados en los artefactos.
_PREFIJO_43=bytes.fromhex(
    '18 00 00 00 02 02 02 00 01 00 03 00 01 00 02 00 01 00 02 00 01 00 09 00 00 00'
    ' 03 00 01 00 02 00 01 00 02 00 01 00 02 00 01 00 02')
_PREFIJO_34=bytes.fromhex(
    '18 00 00 00 02 01 03 00 01 03 00 01 02 00 01 02 00 01 09 00 00 03 00 01 02 00'
    ' 01 02 00 01 02 00 01 02')


# La modalidad compacta conserva la misma estructura con otra precisión.
_PREFIJO_34_NUEVO = _PREFIJO_34[:12] + b'\x03' + _PREFIJO_34[13:]
_LONGITUDES_COMPACTAS = (232,239,387,567)
_LONGITUDES_EXTENDIDAS = (242,245,248,396,537,566,576,690,729,738)
# Dos prefijos de la configuración brasileña, con distinta precisión y
# ajuste de presentación. No se asigna significado económico a esos bytes.
_PREFIJOS_BR = (
    bytes.fromhex('18 00 00 00 06 02 03 00 01 00 03 00 00 00 03 00 00 00 02 00 01 00 09 00 00 00'
                  ' 03 00 01 00 02 00 00 00 02 00 01 00 02 00 00 00 02'),
    bytes.fromhex('18 00 00 00 06 02 03 00 01 00 09 00 02 00 09 00 02 00 02 00 01 00 09 00 00 00'
                  ' 03 00 01 00 09 00 02 00 02 00 01 00 09 00 02 00 02'),
)


def _leer_etiqueta(b, inicio, permitidas):
    exigir(inicio+2<=len(b),'Longitud de etiqueta económica truncada.')
    n=int.from_bytes(b[inicio:inicio+2],'little')
    exigir(n<=len(b)-inicio-4,'Etiqueta económica truncada.')
    etiqueta=b[inicio+2:inicio+2+n]
    exigir(etiqueta in permitidas and b[inicio+2+n:inicio+4+n]==b'\x01\x03',
           'Etiqueta de impuesto no contrastada.')
    return etiqueta


def leer_economia_v24(b:bytes):
    exigir(isinstance(b,bytes),'Se requieren bytes de un registro económico.')
    n=len(b)
    if n in _LONGITUDES_COMPACTAS:
        exigir(b[:34] in (_PREFIJO_34,_PREFIJO_34_NUEVO),'Prefijo compacto v24 no contrastado.')
        off=34
    elif n in _LONGITUDES_EXTENDIDAS:
        p=bytearray(b[:43])
        exigir(p[6] in (2,3) and p[14] in (2,3),'Precisión v24 no contrastada.')
        p[6]=p[14]=2
        exigir(bytes(p)==_PREFIJO_43,'Prefijo extendido v24 no contrastado.')
        off=43
    elif n==255:
        exigir(b[:43] in _PREFIJOS_BR,'Prefijo brasileño v24 no contrastado.')
        off=43
    else:
        exigir(False,'Longitud v24 no contrastada.')
    vals=tuple(numero(b,off+8*i) for i in range(6))
    exigir(all(0<=x<=100 for x in vals),'Porcentaje v24 inválido.')
    etiqueta=_leer_etiqueta(b,off+48,
                           (b'Impostos Diversos',) if n==255 else (b'',b'IVA',b'TVA'))
    ret=None
    # Esta estructura tiene corroboración externa del 5 % en certificaciones.
    # Otras variantes contienen datos variables antes de la retención.
    if n==248 and etiqueta==b'TVA':
        ret=numero(b,147)
        exigir(0<=ret<=100,'Retención v24 fuera de alcance.')
    return EconomiaV24(off,vals[:3],vals[3],vals[4],vals[5],etiqueta,ret,b)


@dataclass(frozen=True)
class EconomiaV19Catalogo:
    porcentajes: tuple[D,D,D,D]
    etiqueta_impuesto: bytes
    registro: bytes
    importacion_autorizada: bool = False


_PREFIJO_V19_BR=bytes.fromhex(
    '13 00 00 00 06 01 03 00 01 09 00 01 09 00 01 02 00 01 09 00 00'
    ' 03 00 01 09 00 01 02 00 01 02 00 01 01')


def leer_economia_v19_catalogo(b:bytes):
    """Variante histórica portuguesa/brasileña de catálogo; no es pie aplicado."""
    exigir(isinstance(b,bytes) and len(b)==120 and b[:34]==_PREFIJO_V19_BR,
           'Cabecera v19 de catálogo no contrastada.')
    vals=tuple(numero(b,34+8*i) for i in range(4))
    exigir(all(0<=x<=100 for x in vals),'Porcentaje v19 inválido.')
    etiqueta=_leer_etiqueta(b,66,(b'Impostos Diversos',))
    return EconomiaV19Catalogo(vals,etiqueta,b)


def contrastar_economia_v24_bc3(economia: EconomiaV24, bc3):
    """Contrasta la configuración con declaraciones de ~K, no con el pie aplicado.

    El primer porcentaje de costes se compara como candidato de CI; no se
    afirma su significado universal. Los nulos del BC3 no se sustituyen
    por cero, y la retención de la configuración no se aplica a importes.
    """
    exigir(economia.etiqueta_impuesto in (b'',b'IVA',b'TVA'),
           'Impuesto genérico de catálogo no equiparable al IVA del BC3.')
    candidatos={'ci':economia.porcentajes_costes[0],
                'gg':economia.gastos_generales,'bi':economia.beneficio_industrial,
                'iva':economia.impuesto}
    origen=bc3.get('k_origen')
    exigir(isinstance(origen,dict),'Procedencia de porcentajes BC3 ausente.')
    filas={}
    with localcontext() as ctx:
        ctx.prec=60
        for k,v in candidatos.items():
            f=origen.get(k)
            exigir(isinstance(f,dict) and 'valor' in f,'Campo de procedencia BC3 ausente.')
            val=f['valor']
            if val is None:
                d=None;estado='sin_declaracion'
            else:
                try:
                    val=D(str(val))
                except (ValueError,TypeError,DecimalException) as exc:
                    raise VarianteNoContrastada('Porcentaje BC3 inválido.') from exc
                exigir(val.is_finite() and abs(val)<=10**6,'Porcentaje BC3 fuera de alcance.')
                d=(val-v).quantize(D('.000001'),rounding=ROUND_HALF_UP)
                estado='coincide' if d==0 else 'diferencia'
            filas[k]={'nativo_configurado':v,'bc3_declarado':val,
                      'diferencia':d,'estado':estado,'texto_bc3':f.get('texto')}
    return {'porcentajes':filas,'retencion_configurada':economia.retencion,
            'ci_candidato':True,'impuesto_candidato':not economia.etiqueta_impuesto,
            'importacion_autorizada':False}
