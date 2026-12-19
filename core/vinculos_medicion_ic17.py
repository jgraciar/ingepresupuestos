# SPDX-License-Identifier: GPL-3.0-or-later
"""Vínculos explícitos IC v17 -> MEDIC/MEDCER en capítulos nativos.

Se recuperan ventanas de relación que contienen referencias explícitas
contrastadas. No se presupone que todo el registro IC, ni todas las
relaciones sin medición, estén interpretados. No autoriza persistencia.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext, DecimalException
import math
import re
from core.certificacion_nativa_v6 import (
    VarianteNoContrastada, exigir, numero, leer_medicion_v6,
)
from core.certificacion_historica_mixta import leer_medcer_mixto

_MED = rb'MED(?:IC_[0-9]{8}|CER[ 0-9]{8})'
_MARCA = re.compile(rb'\x01\x0e\x00(' + _MED + rb')')
_MAX = 32 * 1024 * 1024


@dataclass(frozen=True)
class VinculoIC17:
    padre: bytes
    hijo: bytes
    medicion: bytes
    desplazamiento: int
    variante: str
    valores: tuple[D, D, D, D]
    registro_relacion: bytes

    @property
    def factor_candidato(self):
        return self.valores[0]

    @property
    def rendimiento_candidato(self):
        return self.valores[1]


def _fin_textos(b):
    exigir(len(b)>=8 and b[:4]==b'\x11\0\0\0',
           'Versión IC no contrastada para vínculos de medición.')
    n=int.from_bytes(b[4:8],'little')
    exigir(n<=100000 and 8+4*n<=len(b),'Identificadores IC truncados.')
    p=8+4*n

    def texto():
        nonlocal p
        exigir(p+2<=len(b),'Longitud de texto IC truncada.')
        n=int.from_bytes(b[p:p+2],'little')
        p+=2
        exigir(n<=len(b)-p,'Texto IC truncado.')
        p+=n

    texto()  # unidad
    exigir(p+7<=len(b),'Indicadores de concepto IC truncados.')
    tipo=b[p+1];p+=7
    texto()  # resumen
    texto()  # descripción
    return p,tipo


def leer_vinculos_ic17(clave, b: bytes, claves_concepto):
    """Lee únicamente ventanas v17 de relaciones con referencias de medición.

    Dos disposiciones contrastadas: 56 bytes desde el fin del código
    hijo hasta MEDIC, y 68 hasta MEDCER. Se exigen longitud explícita
    de ambos códigos, marcador, tipo de capítulo y campos de control.
    Si hay candidatos incompatibles, se rechaza la asociación.
    """
    exigir(isinstance(clave,bytes) and clave.startswith(b'IC') and
           isinstance(b,bytes) and len(b)<=_MAX,'Registro IC inválido.')
    # No se interpreta el resto de conceptos sin marcador. La auditoría
    # de cobertura detecta todas las mediciones sin vínculo recuperado.
    if not _MARCA.search(b):
        return ()
    inicio,tipo=_fin_textos(b)
    salida=[];fin_anterior=inicio
    for m in _MARCA.finditer(b,inicio):
        exigir(len(salida)<100000,'Demasiados vínculos IC.')
        exigir(tipo==3,'Referencia de medición fuera de capítulo IC contrastado.')
        ref=m.group(1);off=m.start(1)
        moderna=ref.startswith(b'MEDIC_')
        dist=56 if moderna else 68
        e=off-dist
        exigir(e>=inicio+40 and off+16<=len(b),'Relación IC truncada.')
        exigir(b[e+2:e+4] in (b'\x20\0',b'\x21\0',b'\x22\0',b'\x23\0')
               and b[e+4:e+6]==bytes(2) and b[off+14:off+16]==bytes(2),
               'Indicador de relación IC no contrastado.')
        candidatos=[]
        for n in range(1,65):
            j=e-n-3
            if j<inicio+40 or b[j:j+3]!=b'\x01'+n.to_bytes(2,'little'):
                continue
            hijo=b'IC'+b[j+3:e]
            if hijo in claves_concepto:
                candidatos.append((j,hijo))
        exigir(len(candidatos)==1,'Código hijo IC ausente o ambiguo.')
        j,hijo=candidatos[0]
        exigir(j>=fin_anterior,'Relaciones IC superpuestas.')
        vals=tuple(numero(b,e+6+8*i) for i in range(4))
        fin_anterior=off+16
        salida.append(VinculoIC17(clave,hijo,ref,off,
                      'MEDIC' if moderna else 'MEDCER',vals,b[j:fin_anterior]))
    return tuple(salida)


def auditar_vinculos_medicion_ic17(registros):
    """Recibe el mapa binario primario/secundario; asociación por identidad.

    El cuarto valor de relación coincide con el puesto 4 de MEDIC y
    el puesto 2 de MEDCER en el corpus. Se contrasta el valor, sin
    deducir por ello la finalidad contractual de dichos puestos.
    """
    claves={k for k in registros if k.startswith(b'IC')}
    esperadas={k for k in registros if re.fullmatch(_MED,k)}
    candidatos={};errores={}
    for k in sorted(claves):
        try:
            for v in leer_vinculos_ic17(k,bytes(registros[k][0]),claves):
                candidatos.setdefault(v.medicion,[]).append(v)
        except VarianteNoContrastada as exc:
            errores[k]=str(exc)
    ambiguas={k:tuple(v) for k,v in candidatos.items() if len(v)!=1}
    ausentes=tuple(sorted(set(candidatos)-esperadas))
    vinculadas={k:vs[0] for k,vs in candidatos.items()
                if len(vs)==1 and k in esperadas}
    comparaciones={}
    with localcontext() as ctx:
        ctx.prec=60
        for k,v in vinculadas.items():
            try:
                b=bytes(registros[k][0])
                m=leer_medicion_v6(b) if v.variante=='MEDIC' else leer_medcer_mixto(b)
                puesto=4 if v.variante=='MEDIC' else 2
                exigir(puesto<len(m.puestos) and m.puestos[puesto] is not None,
                       'Puesto de contraste no disponible.')
                def comparar(ordinal, indice):
                    if ordinal>=len(m.puestos) or m.puestos[ordinal] is None:
                        return {'puesto':ordinal,'indice_relacion':indice,'estado':'ausente'}
                    q=m.puestos[ordinal].cantidad
                    x=v.valores[indice]
                    dif=x-q
                    tol=2*max(D(str(math.ulp(float(x)))),D(str(math.ulp(float(q)))))
                    estado='coincide' if not dif else 'residuo_binario' if abs(dif)<=tol else 'diferencia'
                    return {'puesto':ordinal,'indice_relacion':indice,'cantidad':q,
                            'valor_relacion':x,'diferencia':dif,'estado':estado}
                f=comparar(puesto,3)
                # También se preservan los otros dos pares candidatos.
                # Pueden diferir por configuración/medición, sin que eso
                # invalide el vínculo explícito ni demuestre su semántica.
                f['otros_puestos']=(comparar(0,1),comparar(3 if v.variante=='MEDIC' else 0,2))
                comparaciones[k]=f
            except VarianteNoContrastada as exc:
                comparaciones[k]={'estado':'pendiente','motivo':str(exc)}
    return {'vinculadas':vinculadas,'ambiguas':ambiguas,
            'sin_asociar':tuple(sorted(esperadas-set(vinculadas))),
            'mediciones_ausentes':ausentes,'errores':errores,
            'comparaciones':comparaciones,'importacion_autorizada':False}


def contrastar_vinculos_ic17_bc3(auditoria, bc3):
    """Compara factor y rendimiento candidatos con ~D por padre e hijo.

    No se elige entre relaciones duplicadas ni se busca un padre por
    precio o cantidad; se conserva el resultado para cada referencia.
    """
    salida={}
    with localcontext() as ctx:
        ctx.prec=60
        for k,v in auditoria['vinculadas'].items():
            try:
                padre=bc3.get('raiz') if v.padre==b'IC\x01' else v.padre[2:].decode('cp1252')
                hijo=v.hijo[2:].decode('cp1252')
            except UnicodeError:
                salida[k]={'estado':'codigo_no_representable'}
                continue
            lineas=[(f,r) for h,f,r,_ in bc3['descomp'].get(padre,()) if h==hijo]
            if len(lineas)!=1:
                salida[k]={'estado':'ausente' if not lineas else 'ambiguo',
                           'padre':padre,'hijo':hijo}
                continue
            try:
                f,r=map(lambda x:D(str(x)),lineas[0])
            except (DecimalException,ValueError,TypeError) as exc:
                raise VarianteNoContrastada('Factor o rendimiento BC3 inválido.') from exc
            exigir(f.is_finite() and r.is_finite() and abs(f)<=10**15 and abs(r)<=10**15,
                   'Factor o rendimiento BC3 fuera de alcance.')
            df=v.factor_candidato-f;dr=v.rendimiento_candidato-r
            estado=('coincide' if all(x.quantize(D('.000001'),rounding=ROUND_HALF_UP)==0
                                      for x in (df,dr)) else 'diferencia')
            salida[k]={'estado':estado,'padre':padre,'hijo':hijo,
                       'factor_bc3':f,'rendimiento_bc3':r,'diferencia_factor':df,
                       'diferencia_rendimiento':dr}
    return {'relaciones':salida,'importacion_autorizada':False}
