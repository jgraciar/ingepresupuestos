# SPDX-License-Identifier: GPL-3.0-or-later
"""Mediciones PZH: variante contrastada mediante una obra y su BC3.

El lector no necesita el BC3 ni busca cadenas por similitud. Usa la
entrada de directorio en el desplazamiento 386, los registros delimitados
por longitud y los dos índices de 32 y 33 bytes. Las extensiones no
interpretadas se rechazan. El segundo directorio contiene las líneas de
certificación, identificadas por fase e índice recíproco.
"""
from dataclasses import dataclass
from collections import defaultdict
from decimal import Decimal
import math
import struct
from core.lector_cyp import FormatoCYPInvalido

_MAX_BYTES = 256 * 1024 * 1024
_MAX_LINEAS = 1_000_000


@dataclass(frozen=True)
class MedicionPZH:
    padre: bytes
    hijo: bytes
    identificador: int
    comentario: bytes
    unidades: Decimal | None
    longitud: Decimal | None
    anchura: Decimal | None
    altura: Decimal | None
    fase: int = 1
    indicador: int | None = None
    estado: int | None = None
    valor_auxiliar: Decimal | None = None
    texto_auxiliar: bytes | None = None
    identificador_secundario: int | None = None

    @property
    def parcial(self):
        """Producto de dimensiones, sin tomar el campo auxiliar como cantidad."""
        dimensiones = (self.unidades,self.longitud,self.anchura,self.altura)
        if all(v is None for v in dimensiones):
            return None
        return math.prod(v if v is not None else Decimal(1) for v in dimensiones)


@dataclass(frozen=True)
class MedicionPZHAuditada:
    medicion: MedicionPZH
    marca: int
    referencia_bruta: bytes | None = None

    @property
    def referencia(self):
        if self.referencia_bruta is None:
            return None
        return _clave(self.referencia_bruta[1:])


def auditar_mediciones_pzh(datos):
    """Recupera marcas 0 y 1 con sus dimensiones, sin habilitar importación.

    La marca se conserva aparte para no alterar el modelo histórico ni su
    representación persistida. No determina una exclusión económica.
    """
    return _leer_tabla(datos,386,False,auditoria=True)


def _error(mensaje):
    raise FormatoCYPInvalido(mensaje)


def validar_cabecera_pzh(datos):
    """Comprueba tamaño y campos horarios observados, no una lista de segundos.

    Las cuatro palabras a partir de offset 4 son compatibles con días desde
    1980-01-01, hora, minuto y segundo de guardado. La compatibilidad del
    formato se comprueba después mediante directorios e índices.
    """
    if not isinstance(datos, bytes) or not 570 <= len(datos) <= _MAX_BYTES:
        _error("Longitud PZH no contrastada.")
    hora,minuto,segundo=struct.unpack_from("<III",datos,8)
    if datos[:4]!=bytes(4) or hora>23 or minuto>59 or segundo>59:
        _error("Cabecera PZH no contrastada.")


def _clave(k):
    padre, hijo = k[:13].rstrip(b" "), k[13:28].rstrip(b" ")
    if not all(k and all(x>=32 and x!=127 for x in k) for k in (padre,hijo)):
        _error("Código de medición no contrastado.")
    return padre, hijo


def leer_mediciones_pzh(datos):
    return _leer_tabla(datos,386,False)


def leer_certificaciones_pzh(datos):
    return _leer_tabla(datos,474,True)


def _leer_tabla(datos,directorio,certificacion,*,auditoria=False):
    validar_cabecera_pzh(datos)
    n, inicio, fin, segundo = struct.unpack_from("<IIII", datos, directorio)
    if n==0 and datos[directorio:directorio+88]==bytes(88):
        # En otra revisión la tabla ausente tiene descriptor entero a cero.
        # No confundir un archivo vacío o truncado con una obra sin líneas.
        from core.auditoria_estructura_pzh import leer_identidades_pzh
        if not leer_identidades_pzh(datos):
            _error("Directorio vacío sin conceptos corroborados.")
        return ()
    if n > _MAX_LINEAS or not 570 <= inicio <= fin <= segundo <= len(datos):
        _error("Límites de la tabla de mediciones incoherentes.")
    # El directorio siguiente confirma el final del segundo índice.
    siguiente = struct.unpack_from("<I", datos, directorio+92)[0]
    seleccion, cantidad_seleccion = struct.unpack_from("<II",datos,directorio+48)
    fin_indice=segundo+33*n
    dispersos=segundo!=fin+32*n
    if dispersos:
        # Variante de mediciones (no certificaciones) con dos índices
        # dispersos. Sus punteros son posiciones en los índices completos.
        a,b,extra=struct.unpack_from("<3I",datos,directorio+48)
        if (not auditoria or certificacion or extra or not 0<a<=n or not 0<b<=n
                or segundo!=fin+32*(n+a) or segundo+33*(n+b)>len(datos)):
            _error("Directorio auxiliar de mediciones incoherente.")
        for base,ancho,cuantos in ((fin,32,a),(segundo,33,b)):
            anterior=0
            for j in range(cuantos):
                e=datos[base+ancho*(n+j):base+ancho*(n+j+1)]
                orden=struct.unpack_from("<I",e,ancho-4)[0]
                if (not anterior<orden<n
                        or e[:-4]!=datos[base+ancho*orden:base+ancho*(orden+1)-4]
                        or e[:-4]==datos[base+ancho*(orden-1):base+ancho*orden-4]):
                    _error("Índice auxiliar de mediciones incoherente.")
                anterior=orden
        fin_indice=segundo+33*(n+b)
        seleccion=cantidad_seleccion=0
    elif fin_indice>len(datos):
        _error("Longitudes de los índices incoherentes.")
    if siguiente==0 and not certificacion and not seleccion and not cantidad_seleccion:
        # Variante con tabla de líneas certificadas ausente y un directorio
        # extendido: el descriptor 1618 apunta a la siguiente tabla física.
        # Exigir un índice de conceptos válido y los límites declarados.
        inicio_conceptos=struct.unpack_from("<I",datos,38)[0]
        if 1706<=inicio_conceptos<=len(datos):
            from core.auditoria_estructura_pzh import leer_identidades_pzh
            n2,s2,f2,i2=struct.unpack_from("<IIII",datos,1618)
            if (0<n2<=_MAX_LINEAS and fin_indice==s2<f2<i2<=len(datos)
                    and leer_identidades_pzh(datos)):
                siguiente=s2
    if not (fin_indice == siguiente or
            (certificacion and seleccion == 1 and cantidad_seleccion <= n
             and fin_indice+33*cantidad_seleccion == siguiente <= len(datos))):
        _error("Final de la tabla de mediciones no corroborado.")
    registros = {}
    marcas = {}
    referencias = {}
    identificadores = set()
    secundarios = set()
    off = inicio
    while off < fin:
        if len(registros) >= n or off+12 > fin:
            _error("Cantidad de registros incoherente.")
        longitud, ident, copia = struct.unpack_from("<III", datos, off)
        limite = off+12+longitud
        if not 30 <= longitud <= 65536 or limite > fin:
            _error("Longitud de medición incoherente.")
        if (ident in identificadores or ident >= n or copia in secundarios or copia >= n
                or (not certificacion and ident != copia)):
            _error("Identificador de medición no corroborado.")
        identificadores.add(ident)
        secundarios.add(copia)
        r = datos[off+12:limite]
        if r[0] not in ((0,1) if auditoria and not certificacion else (0,)) or (not certificacion and r[29] != 1) or (certificacion and r[29] == 0):
            _error("Variante de registro de medición no contrastada.")
        padre,hijo = _clave(r[1:29])
        valores = {}
        pos = 30
        while pos < len(r):
            tag = r[pos]
            pos += 1
            if tag in valores:
                _error("Campo de medición duplicado.")
            if tag in (1,2):
                if pos >= len(r):
                    _error("Indicador de medición truncado.")
                valor = r[pos]
                if (tag == 1 and valor not in (1,2)) or (tag == 2 and valor != 1):
                    _error("Indicador de medición no contrastado.")
                valores[tag] = valor
                pos += 1
            elif tag in (3,4) or (tag == 5 and auditoria and not certificacion):
                z = r.find(b"\x00", pos)
                if z < 0:
                    _error("Comentario de medición truncado.")
                valor = r[pos:z]
                if tag == 5:
                    if not (15 <= len(valor) <= 29 and valor.startswith(b"=")):
                        _error("Referencia de medición no contrastada.")
                    _clave(valor[1:])
                valores[tag] = valor
                pos = z+1
            elif 12 <= tag <= 16:
                if pos+8 > len(r):
                    _error("Dimensión truncada.")
                v = struct.unpack_from("<d", r, pos)[0]
                if not math.isfinite(v):
                    _error("Dimensión no finita.")
                valores[tag] = Decimal(str(v))
                pos += 8
            else:
                _error("Campo de medición no interpretado.")
        registros[off] = MedicionPZH(padre,hijo,ident,valores.get(4,b""),
                                     *(valores.get(t) for t in range(12,16)),
                                     r[29],valores.get(1),valores.get(2),valores.get(16),valores.get(3),copia)
        marcas[off] = r[0]
        referencias[off] = valores.get(5)
        off = limite
    if len(registros) != n or off != fin:
        _error("Número de mediciones no corroborado.")
    por_id={m.identificador:m for m in registros.values()}
    for m in registros.values():
        otro=por_id[m.identificador_secundario]
        if (m.padre,m.hijo)!=(otro.padre,otro.hijo):
            _error("Identificador secundario ajeno a la relación.")
    # La sección adicional referencia identificadores, no offsets físicos.
    for off in range(fin_indice,siguiente,33):
        e=datos[off:off+33]
        m=por_id.get(struct.unpack_from("<I",e,29)[0])
        if m is None or _clave(e[:28])!=(m.padre,m.hijo) or e[28]!=m.fase:
            _error("Referencia adicional de selección incoherente.")
    ordenes = []
    for base,ancho in ((fin,32),(segundo,33)):
        vistos = set()
        orden = []
        for i in range(n):
            e = datos[base+i*ancho:base+(i+1)*ancho]
            ptr = struct.unpack_from("<I", e, ancho-4)[0]
            m = registros.get(ptr)
            if (m is None or ptr in vistos or _clave(e[:28]) != (m.padre,m.hijo)
                    or (ancho == 33 and e[28] != m.fase)):
                _error("Referencia de medición incoherente.")
            vistos.add(ptr)
            orden.append(ptr)
        ordenes.append(orden)
    if ordenes[0] != ordenes[1]:
        if not certificacion:
            _error("Orden de mediciones no corroborado por ambos índices.")
        # Los índices pueden entrelazar fases de distinta forma. Se exige
        # la misma secuencia dentro de cada pareja y fase.
        def agrupar(orden):
            grupos = defaultdict(list)
            for ptr in orden:
                m = registros[ptr]
                grupos[m.padre,m.hijo,m.fase].append(ptr)
            return grupos
        if agrupar(ordenes[0]) != agrupar(ordenes[1]):
            _error("Orden intrafase no corroborado por ambos índices.")
    if auditoria:
        return tuple(MedicionPZHAuditada(registros[ptr],marcas[ptr],referencias[ptr]) for ptr in ordenes[0])
    return tuple(registros[ptr] for ptr in ordenes[0])

