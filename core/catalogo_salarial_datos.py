# SPDX-License-Identifier: GPL-3.0-or-later
"""Carga de tablas salariales declarativas: sin red, macros ni código ejecutable.

El formato comprueba estructura y procedencia declarada, no autenticidad ni
aplicabilidad jurídica. Las actualizaciones nunca sustituyen silenciosamente
referencias existentes. Las fuentes y notas acompañan cada fila exportada.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


class CatalogoSalarialInvalido(ValueError):
    pass


_MAX_BYTES = 4 * 1024 * 1024
_MAX_FILAS = 5000
_CAMPOS = ("base", "asistencia", "transporte", "hora_normal", "extra",
           "paga", "anual", "pension", "horas", "actividad", "extra_especial",
           "suplidos", "extra_sabado_festivo", "base_unidad_pendiente",
           "extrasalarial")
_METADATOS = {"esquema", "provincia", "codigo_provincia", "convenio", "sector",
              "publicacion", "fuente", "referencia", "notas", "filas",
              "fuente_calendario"}


def _error(msg):
    raise CatalogoSalarialInvalido(msg)


def _sin_duplicados(pares):
    objeto = {}
    for clave, valor in pares:
        if clave in objeto:
            _error("Clave JSON repetida: "+clave)
        objeto[clave] = valor
    return objeto


def _texto(valor, maximo=500):
    if (not isinstance(valor,str) or not valor or len(valor)>maximo
            or valor!=valor.strip() or any(ord(c)<32 or ord(c)==127 for c in valor)):
        _error("Texto obligatorio no válido.")
    return valor


def _fuente(valor):
    s=_texto(valor,2048)
    try:
        u=urlsplit(s)
        if u.scheme!="https" or not u.hostname or u.username or u.password:
            _error("La fuente debe ser una URL HTTPS sin credenciales.")
    except ValueError as e:
        raise CatalogoSalarialInvalido("URL de fuente no válida.") from e
    return s


def _importe(valor):
    if valor is None:
        return None
    if not isinstance(valor,str) or not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?",valor):
        _error("Importe: indique un decimal no negativo como texto o null.")
    return Decimal(valor)


@dataclass(frozen=True)
class VersionSalarial:
    fila: tuple
    sustituye: str | None = None
    efectos_desde: date | None = None


def _fecha_iso(valor):
    try:
        if not isinstance(valor,str) or date.fromisoformat(valor).isoformat()!=valor:
            _error("Fecha ISO no válida.")
        return date.fromisoformat(valor)
    except ValueError as e:
        raise CatalogoSalarialInvalido("Fecha ISO no válida.") from e


def leer_versiones_salariales(ruta):
    """Conserva las relaciones de sustitución además de los datos publicados."""
    ruta=Path(ruta)
    try:
        with ruta.open("rb") as f:
            raw=f.read(_MAX_BYTES+1)
        if len(raw)>_MAX_BYTES:
            _error("Catálogo demasiado grande.")
        datos=json.loads(raw.decode("utf-8"),object_pairs_hook=_sin_duplicados)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as e:
        raise CatalogoSalarialInvalido("No se puede leer el catálogo.") from e
    if (not isinstance(datos,dict) or set(datos)-_METADATOS
            or type(datos.get("esquema")) is not int or datos["esquema"]!=1):
        _error("Esquema de catálogo salarial no reconocido.")
    provincia=_texto(datos.get("provincia"),100)
    codigo=datos.get("codigo_provincia")
    convenio=datos.get("convenio")
    if not isinstance(codigo,str) or not re.fullmatch(r"(?:0[1-9]|[1-4][0-9]|5[0-2])",codigo):
        _error("Código de provincia inválido.")
    if not isinstance(convenio,str) or not re.fullmatch(r"[0-9]{14}",convenio):
        _error("Código REGCON inválido.")
    sector=_texto(datos.get("sector"),150)
    pub=_texto(datos.get("publicacion"),10)
    try:
        if date.fromisoformat(pub).isoformat()!=pub:
            _error("Fecha de publicación no válida.")
    except ValueError as e:
        raise CatalogoSalarialInvalido("Fecha de publicación no válida.") from e
    fuente=_fuente(datos.get("fuente"))
    calendario=datos.get("fuente_calendario")
    calendario=None if calendario is None else _fuente(calendario)
    referencia=_texto(datos.get("referencia"))
    notas=_texto(datos.get("notas"),3000)
    filas=datos.get("filas")
    if not isinstance(filas,list) or not 1<=len(filas)<=_MAX_FILAS:
        _error("Número de referencias fuera del intervalo admitido.")
    salida, ids = [], set()
    for f in filas:
        if not isinstance(f,dict) or set(f)-({"id","ejercicio","categoria","nota","sustituye","efectos_desde"}|set(_CAMPOS)):
            _error("Campos de referencia salarial desconocidos.")
        clave=f.get("id")
        anio=f.get("ejercicio")
        if type(anio) is not int or not 1900<=anio<=2100:
            _error("Ejercicio salarial no válido.")
        if (not isinstance(clave,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",clave)
                or not clave.startswith(f"{codigo}-{anio}-")):
            _error("ID salarial no válido.")
        normal=clave.casefold()
        if normal in ids:
            _error("ID salarial duplicado: "+clave)
        ids.add(normal)
        categoria=_texto(f.get("categoria"))
        nota_fila=f.get("nota")
        nota_completa=notas if nota_fila is None else notas+" "+_texto(nota_fila,2000)
        valores={k:_importe(f.get(k)) for k in _CAMPOS if k!="horas"}
        horas=f.get("horas")
        if horas is not None and (type(horas) is not int or not 1<=horas<=8784 or calendario is None):
            _error("Jornada anual no válida o sin fuente.")
        if not any(valores[k] is not None for k in ("base","anual","base_unidad_pendiente")):
            _error("Referencia sin salario base ni cómputo anual.")
        anterior=f.get("sustituye")
        if anterior is not None and (not isinstance(anterior,str)
                or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",anterior)
                or anterior.casefold()==normal):
            _error("Identificador de referencia sustituida no válido.")
        desde=f.get("efectos_desde")
        desde=None if desde is None else _fecha_iso(desde)
        if desde is not None and desde.year!=anio:
            _error("La fecha de efectos debe pertenecer al ejercicio.")
        if anterior is not None and desde is None:
            _error("Una sustitución requiere fecha de efectos documentada.")
        fila=(clave,provincia,convenio,anio,categoria,
            *(valores[k] for k in _CAMPOS[:8]),horas,pub,fuente,
            calendario if horas is not None else None,
            *(valores[k] for k in _CAMPOS[9:]),referencia,nota_completa,sector)
        salida.append(VersionSalarial(fila,anterior,desde))
    return tuple(salida)


def leer_catalogo_salarial(ruta):
    """Compatibilidad: lectura de las filas, no selección de versiones."""
    return tuple(v.fila for v in leer_versiones_salariales(ruta))


def _ambito(v):
    f=v.fila
    return (f[1].casefold(),f[2],f[3],f[4].casefold(),f[25].casefold())


@dataclass(frozen=True)
class CatalogoVersionado:
    versiones: tuple

    def _cadenas(self):
        por_id={v.fila[0].casefold():v for v in self.versiones}
        if len(por_id)!=len(self.versiones):
            _error("Identificadores duplicados.")
        siguiente={}
        for clave,v in por_id.items():
            if v.sustituye is None:
                continue
            ant=v.sustituye.casefold()
            if ant not in por_id:
                _error("Referencia sustituida inexistente: "+v.sustituye)
            a=por_id[ant]
            if _ambito(a)!=_ambito(v):
                _error("La sustitución cambia el ámbito de aplicación.")
            if _fecha_iso(v.fila[14])<=_fecha_iso(a.fila[14]):
                _error("La publicación sucesora debe ser posterior.")
            if v.efectos_desde is None or v.efectos_desde.year!=v.fila[3]:
                _error("Fecha de efectos de sustitución no válida.")
            if ant in siguiente:
                _error("Dos sustituciones directas de la misma referencia.")
            siguiente[ant]=clave
        raices=[k for k,v in por_id.items() if v.sustituye is None]
        ambitos=set()
        visitados=set()
        cadenas=[]
        for raiz in raices:
            ambito=_ambito(por_id[raiz])
            if ambito in ambitos:
                _error("Referencias paralelas del mismo ámbito sin sustitución explícita.")
            ambitos.add(ambito)
            cadena=[]
            k=raiz
            while k is not None:
                if k in visitados:
                    _error("Ciclo de sustitución.")
                visitados.add(k)
                cadena.append(por_id[k])
                k=siguiente.get(k)
            cadenas.append(tuple(cadena))
        if len(visitados)!=len(por_id):
            _error("Cadena de sustitución sin origen.")
        return tuple(cadenas)

    def anuales(self, conocida_el=None):
        """Solo referencias de ejercicio completo; las parciales no se anualizan.

        Las filas antiguas sin fecha de efectos mantienen el alcance anual
        declarado, no se presume una fecha jurídica de entrada en vigor.
        """
        salida=[]
        for cadena in self._cadenas():
            conocidas=[v for v in cadena if conocida_el is None
                       or _fecha_iso(v.fila[14])<=conocida_el]
            if not conocidas:
                continue
            ultima=conocidas[-1]
            enero=date(ultima.fila[3],1,1)
            if ultima.efectos_desde not in (None,enero):
                continue
            salida.append(ultima.fila)
        return tuple(salida)

    def por_fecha(self, fecha, conocida_el):
        """Última publicación conocida aplicable en esa fecha económica.

        Exige dos fechas para distinguir retroactividad de conocimiento
        histórico. No calcula una remuneración anual a partir de tramos.
        """
        if type(fecha) is not date or type(conocida_el) is not date:
            _error("Se requieren fechas de efectos y de conocimiento.")
        resultado=[]
        for cadena in self._cadenas():
            posibles=[v for v in cadena if v.fila[3]==fecha.year
                       and _fecha_iso(v.fila[14])<=conocida_el
                       and v.efectos_desde is not None
                       and v.efectos_desde<=fecha]
            # No afirmar una fecha de efectos para referencias heredadas.
            if posibles:
                resultado.append(posibles[-1])
        return tuple(resultado)


def cargar_catalogo_versionado(filas, *directorios):
    """Lee y valida todas las versiones antes de seleccionar una referencia."""
    salida=[VersionSalarial(f) for f in filas]
    ids={v.fila[0].casefold() for v in salida}
    if len(ids)!=len(salida):
        _error("Identificadores duplicados en el catálogo inicial.")
    for directorio in directorios:
        ruta=Path(directorio)
        if not ruta.exists():
            continue
        if not ruta.is_dir():
            _error("La ruta de catálogos no es un directorio.")
        for archivo in sorted(ruta.glob("*.json")):
            try:
                nuevas=leer_versiones_salariales(archivo)
                for v in nuevas:
                    clave=v.fila[0].casefold()
                    if clave in ids:
                        _error("Referencia ya existente: "+v.fila[0])
                    ids.add(clave)
                    salida.append(v)
            except CatalogoSalarialInvalido as e:
                raise CatalogoSalarialInvalido(f"{archivo.name}: {e}") from e
    catalogo=CatalogoVersionado(tuple(salida))
    catalogo._cadenas()
    return catalogo


def combinar_catalogos_salariales(filas, *directorios):
    """Selecciona referencias anuales sin perder las versiones de origen."""
    return cargar_catalogo_versionado(filas,*directorios).anuales()
