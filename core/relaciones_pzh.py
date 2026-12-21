# SPDX-License-Identifier: GPL-3.0-or-later
"""Relaciones de conceptos PZH, verificadas mediante tres índices recíprocos.

Conserva las relaciones repetidas y los campos sin interpretación económica.
No autoriza por sí solo convertir la obra en un presupuesto editable.
"""
from dataclasses import dataclass
from decimal import Decimal
import math
import struct
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.mediciones_pzh import validar_cabecera_pzh


@dataclass(frozen=True)
class RelacionPZH:
    padre: bytes
    hijo: bytes
    identificador: int
    orden: int
    identificador_secundario: int
    campos: object
    seleccionada: bool

    @property
    def cantidad_presupuesto(self):
        return self.campos.get(14)


@dataclass(frozen=True)
class RelacionPZHAuditada:
    relacion: RelacionPZH
    sufijo_opaco: bytes
    campos_opacos: tuple[tuple[int, bytes], ...] = ()


def auditar_relaciones_pzh(datos):
    """Admite variantes observadas sin habilitar la importación estricta."""
    return _leer_relaciones_pzh(datos,auditoria=True)


def leer_relaciones_pzh(datos):
    return _leer_relaciones_pzh(datos)


def _leer_relaciones_pzh(datos,*,auditoria=False):
    validar_cabecera_pzh(datos)
    n, inicio, fin, segundo, tercero = struct.unpack_from("<5I", datos, 122)
    if not (n <= 1_000_000 and 570 <= inicio <= fin <= segundo <= tercero <= len(datos)
            and fin + 17*n <= segundo and segundo + 17*n <= tercero):
        raise FormatoCYPInvalido("Directorio de relaciones incoherente.")
    final = tercero + 32*n
    a, b, cantidad = struct.unpack_from("<3I", datos, 170)
    dispersos = segundo != fin + 17*n or tercero != segundo + 17*n
    if dispersos:
        # Variante de auditoría: el descriptor cuenta los dos índices
        # dispersos. Cada entrada referencia una posición del índice
        # principal correspondiente, no un registro físico.
        if (not auditoria or not 0<a<=n or not 0<b<=n or
                segundo != fin+17*(n+a) or tercero != segundo+17*(n+b)):
            raise FormatoCYPInvalido("Directorio auxiliar de relaciones incoherente.")
        for base, cuantos in ((fin,a),(segundo,b)):
            anterior = 0
            for j in range(cuantos):
                p = base+17*(n+j)
                e = datos[p:p+17]
                orden = struct.unpack_from("<I",e,13)[0]
                if (not anterior < orden < n or
                        e[:13] != datos[base+17*orden:base+17*orden+13] or
                        e[:13] == datos[base+17*(orden-1):base+17*(orden-1)+13]):
                    raise FormatoCYPInvalido("Índice auxiliar de relaciones incoherente.")
                anterior = orden
    elif (a,b) not in ((0,0),(1,1)):
        raise FormatoCYPInvalido("Selección de relaciones no contrastada.")
    if cantidad > n or ((a,b)==(0,0) and cantidad):
        raise FormatoCYPInvalido("Selección de relaciones no contrastada.")
    limite = final + 32*cantidad
    siguientes = [struct.unpack_from("<I", datos, off+4)[0]
                  for off in (210,298,386,474,562)]
    siguientes = [x for x in siguientes if x]
    if limite > len(datos) or (siguientes and limite != min(siguientes)):
        raise FormatoCYPInvalido("Final de relaciones no corroborado.")
    registros = {}
    opacos = {}
    extensiones = {}
    ident = set()
    ordenes = set()
    secundarios = {}
    pos = inicio
    while pos < fin:
        if pos+16 > fin or len(registros) >= n:
            raise FormatoCYPInvalido("Cabecera de relación truncada.")
        longitud, i, orden, secundario = struct.unpack_from("<4I",datos,pos)
        hasta = pos+16+longitud
        if not 28 <= longitud <= 65536 or hasta > fin:
            raise FormatoCYPInvalido("Longitud de relación incoherente.")
        if max(i,orden,secundario)>=n or i in ident or orden in ordenes or secundario in secundarios:
            raise FormatoCYPInvalido("Identificadores de relación incoherentes.")
        r = datos[pos+16:hasta]
        padre,hijo = r[:13].rstrip(b" "),r[13:28].rstrip(b" ")
        if not all(k and all(x>=32 and x!=127 for x in k) for k in (padre,hijo)):
            raise FormatoCYPInvalido("Código de relación no válido.")
        campos = {}
        opaco = b""
        extension = {}
        q=28
        while q<len(r):
            tag=r[q]
            q+=1
            if tag in campos or tag in extension:
                raise FormatoCYPInvalido("Campo de relación repetido.")
            if auditoria and tag==29 and len(r)-q==2:
                # Dos bytes de un sufijo terminal; no se proyectan como
                # precio, cantidad ni indicador de certificación.
                opaco=r[q-1:]
                q=len(r)
                continue
            if auditoria and tag==29 and len(r)-q>2 and r[q+2]==31:
                # Variante con dos bytes opacos antes de una anotación.
                # No se interpreta el valor como cantidad ni medición.
                extension[tag]=r[q:q+2]
                q+=2
                continue
            if auditoria and tag==31:
                # Anotaciones terminales contrastadas en una obra real.
                # Preservar el texto y su terminador; significado económico
                # y posible estado de revisión todavía no corroborados.
                valor=r[q:]
                if valor not in (b"ok\x00",b"ins\x00",b"MOD\x00",b"NUEVA\x00"):
                    raise FormatoCYPInvalido("Anotación de relación no contrastada.")
                extension[tag]=valor
                q=len(r)
                continue
            if auditoria and tag in (8,21):
                # Marcas observadas en Curtidores: se conservan opacas.
                esperado = b"\x01\x00" if tag == 8 else b"\x04"
                if r[q:q+len(esperado)] != esperado or (tag == 21 and q+1 != len(r)):
                    raise FormatoCYPInvalido("Extensión opaca de relación no contrastada.")
                extension[tag]=esperado
                q+=len(esperado)
                continue
            ancho=2 if tag in (1,2,3) else 8 if (14<=tag<=18 or (auditoria and tag==13)) else 0
            if not ancho or q+ancho>len(r):
                raise FormatoCYPInvalido("Campo de relación no interpretado o truncado.")
            v=struct.unpack_from("<H" if ancho==2 else "<d",r,q)[0]
            if ancho==8:
                if not math.isfinite(v) or abs(v)>1e15:
                    raise FormatoCYPInvalido("Cantidad de relación no válida.")
                v=Decimal(str(v))
            campos[tag]=v
            q+=ancho
        registros[pos]=(padre,hijo,i,orden,secundario,MappingProxyType(campos))
        opacos[pos]=opaco
        extensiones[pos]=tuple(extension.items())
        ident.add(i)
        ordenes.add(orden)
        secundarios[secundario]=pos
        pos=hasta
    if len(registros)!=n or pos!=fin:
        raise FormatoCYPInvalido("Número de relaciones no corroborado.")
    def clave(k,ancho,tipo):
        if ancho==17:
            return k.rstrip(b" ")
        return (k[:13].rstrip(b" "),k[13:].rstrip(b" "))
    orden_final=[]
    for base,ancho,tipo in ((fin,17,0),(segundo,17,1),(tercero,32,2)):
        vistos=set()
        for k in range(n):
            e=datos[base+k*ancho:base+(k+1)*ancho]
            ptr=struct.unpack_from("<I",e,ancho-4)[0]
            r=registros.get(ptr)
            if r is None or ptr in vistos:
                raise FormatoCYPInvalido("Índice de relaciones incoherente.")
            # El índice de hijo tiene solo 13 bytes, aunque la clave del
            # registro y el índice compuesto tienen 15. No recortar la
            # identidad del hijo para enlazar conceptos automáticamente.
            esperada = (r[1][:13].rstrip(b" ") if auditoria and tipo==1
                       else r[tipo] if tipo<2 else r[:2])
            if clave(e[:-4],ancho,tipo)!=esperada:
                raise FormatoCYPInvalido("Índice de relaciones incoherente.")
            vistos.add(ptr)
            if tipo==2:
                orden_final.append(ptr)
    seleccion=set()
    for pos in range(final,limite,32):
        e=datos[pos:pos+32]
        ptr=secundarios.get(struct.unpack_from("<I",e,28)[0])
        if ptr is None or ptr in seleccion or clave(e[:28],32,2)!=registros[ptr][:2]:
            raise FormatoCYPInvalido("Selección de relación incoherente.")
        seleccion.add(ptr)
    if auditoria:
        return tuple(RelacionPZHAuditada(RelacionPZH(*registros[p],p in seleccion),opacos[p],extensiones[p]) for p in orden_final)
    return tuple(RelacionPZH(*registros[p],p in seleccion) for p in orden_final)

