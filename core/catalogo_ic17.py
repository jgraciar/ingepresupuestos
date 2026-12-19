# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura acotada de catálogos IC v17, sin magnitudes de presupuesto.

Los catálogos de estas muestras tienen precio unitario único en su
cabecera de catálogo y relaciones de pertenencia a capítulos o de
descomposición distintas de las relaciones de presupuesto moderno.
Las magnitudes y tipos desconocidos se conservan sin asignarles clase.
"""
from dataclasses import dataclass
from decimal import Decimal as D, localcontext
import re
from core.certificacion_nativa_v6 import exigir, numero, centimos
from core.contraste_certificacion_v17 import _Cursor


@dataclass(frozen=True)
class RelacionCatalogo:
    hijo: bytes
    tipo: int
    valor_1: D
    valor_2: D
    registro: bytes


@dataclass(frozen=True)
class ConceptoCatalogo:
    codigo: bytes
    tipo: int
    identificadores: bytes
    indicadores: bytes
    unidad: bytes
    resumen: bytes
    descripcion: bytes
    precio: D
    relaciones: tuple[RelacionCatalogo,...]
    registro: bytes


def leer_concepto_catalogo_ic17(clave,b):
    exigir(isinstance(clave,bytes) and clave.startswith(b'IC') and len(clave)>2,
           'Clave de catálogo inválida.')
    c=_Cursor(b)
    exigir(c.leer(4)==b'\x11\0\0\0','Versión de catálogo no contrastada.')
    n=c.entero()
    exigir(n<=100000,'Identificadores de catálogo fuera de alcance.')
    ids=c.leer(4*n)
    unidad=c.texto();fl=c.leer(7);resumen=c.texto();descripcion=c.texto()
    tipo=fl[1]
    exigir(tipo in (0,2,3,7,16,48,64),'Tipo de catálogo no contrastado.')
    ini=c.p
    precio=numero(b,ini+5)
    rs=[]
    if tipo in (2,3,7):
        h=c.leer(44 if tipo==2 else 36)
        n=int.from_bytes(h[-4:],'little')
        exigir(0<=n<=100000 and (tipo!=2 or n>0) and n<=(len(b)-c.p)//43,'Número de relaciones de catálogo inválido.')
        if tipo in (3,7):
            exigir(precio==0,'Precio de capítulo de catálogo no contrastado.')
        vistos=set()
        for _ in range(n):
            pos=c.p
            exigir(c.entero(1)==1,'Indicador de hijo de catálogo inválido.')
            hijo=c.texto()
            exigir(hijo and b'\0' not in hijo and hijo not in vistos,
                   'Código de hijo de catálogo inválido o repetido.')
            vistos.add(hijo)
            f=c.leer(39);rt=int.from_bytes(f[2:4],'little')
            v1=numero(f,4);v2=numero(f,12)
            if tipo==2:
                exigir(rt in (0,1,2) and f[20:]==bytes(19),
                       'Relación de descomposición de catálogo no contrastada.')
            else:
                exigir(rt in (0x21,0x22,0x23,0x29,0x2b,0x40)
                       and f[20:38]==bytes(18) and v2==0,
                       'Relación de capítulo de catálogo no contrastada.')
                if rt==0x40:
                    exigir(f[-1]==1 and c.leer(24)==bytes(24),
                           'Extensión de relación de catálogo 0x40 no contrastada.')
                else:exigir(f[-1]==0,'Extensión de relación de catálogo no contrastada.')
            rs.append(RelacionCatalogo(b'IC'+hijo,rt,v1,v2,b[pos:c.p]))
        exigir(c.leer(len(b)-c.p)==bytes(8),'Pie de catálogo no contrastado.')
    else:
        # Se conserva el resto del registro sin interpretar las posibles
        # estructuras de precio alternativas, alias o campos auxiliares.
        # Longitudes observadas según tipo en los 15 estados de catálogo.
        longitudes={0:(52,),16:(52,56),48:(52,57,59,65,80),64:(52,)}
        exigir(len(b)-ini in longitudes[tipo],'Longitud de recurso de catálogo no contrastada.')
    return ConceptoCatalogo(clave,tipo,ids,fl,unidad,resumen,descripcion,precio,tuple(rs),b)


def leer_catalogo_ic17(registros):
    """Recupera todos los conceptos y vínculos de un catálogo independiente.

    No interpreta una relación de capítulo como medición ni añade importes
    de capítulo. Comprueba descompuestos en ambos órdenes de redondeo
    sin elegir uno si ambos coinciden. No escribe una biblioteca.
    """
    with localcontext() as ctx:
        ctx.prec=60
        return _leer_catalogo(registros)


def _leer_catalogo(registros):
    raiz=b'IC\x01'
    exigir(raiz in registros and not any(re.fullmatch(rb'MED(?:IC_[0-9]{8}|CER[ 0-9]{8})',k)
                                         for k in registros),
           'Existe medición de obra o falta raíz de catálogo.')
    # Comprobar primero formato de raíz para no recorrer obras incompatibles.
    r=leer_concepto_catalogo_ic17(raiz,registros[raiz])
    exigir(r.tipo==7 and r.relaciones and all(x.tipo==0x29 and x.valor_1==0 for x in r.relaciones),
           'Raíz de catálogo no contrastada.')
    conceptos={raiz:r}
    for k,b in registros.items():
        if k.startswith(b'IC') and k!=raiz:
            conceptos[k]=leer_concepto_catalogo_ic17(k,b)
    exigir({k for k,v in conceptos.items() if v.tipo==7}=={raiz},
           'Raíz de catálogo no inequívoca.')
    # Los catálogos contienen recursos compartidos entre capítulos y
    # descompuestos. Se admiten varias rutas al mismo concepto, no ciclos.
    activos=set();visitados=set()
    def visitar(k,prof):
        exigir(k in conceptos and k not in activos and prof<64,
               'Hijo de catálogo ausente, cíclico o demasiado profundo.')
        if k in visitados:return
        activos.add(k)
        c=conceptos[k]
        for x in c.relaciones:
            exigir(x.hijo in conceptos,'Hijo de catálogo ausente.')
            h=conceptos[x.hijo]
            if c.tipo==2:
                exigir(h.tipo not in (3,7),'Capítulo dentro de descomposición de catálogo.')
            else:
                exigir(h.tipo!=7,'Raíz dentro de otro capítulo de catálogo.')
            visitar(x.hijo,prof+1)
        activos.remove(k);visitados.add(k)
    visitar(raiz,0)
    exigir(visitados==set(conceptos),'Conceptos de catálogo fuera de la jerarquía.')
    descompuestos={};diferencias=[]
    for k,c in conceptos.items():
        if c.tipo!=2:continue
        filas=[];directo=D(0);redondeado=D(0)
        for x in c.relaciones:
            p=conceptos[x.hijo].precio
            imp=x.valor_1*p
            ir=centimos(imp)
            directo+=imp;redondeado+=ir
            filas.append({'hijo':x.hijo,'tipo_relacion':x.tipo,'rendimiento_candidato':x.valor_1,
                          'segundo_valor':x.valor_2,'precio_original':p,
                          'importe_sin_redondear':imp,'importe_redondeado':ir})
        dt=centimos(directo)-c.precio;dl=redondeado-c.precio
        estado=('coinciden_ambos' if dt==dl==0 else 'coincide_redondeo_final' if dt==0
                else 'coincide_redondeo_lineas' if dl==0 else 'diferencia')
        descompuestos[k]={'estado':estado,'declarado':c.precio,'total_redondeo_final':centimos(directo),
                          'total_redondeo_lineas':redondeado,'diferencia_final':dt,
                          'diferencia_lineas':dl,'filas':tuple(filas)}
        if estado=='diferencia':diferencias.append(k)
    tipos={}
    for c in conceptos.values():tipos[c.tipo]=tipos.get(c.tipo,0)+1
    return {'estado':'diferencia' if diferencias else 'leido',
            'raiz':raiz,'conceptos':conceptos,'conteo_tipos':tipos,
            'relaciones':sum(len(c.relaciones) for c in conceptos.values()),
            'descompuestos':descompuestos,'diferencias_descompuestos':tuple(sorted(diferencias)),
            'importacion_autorizada':False}
