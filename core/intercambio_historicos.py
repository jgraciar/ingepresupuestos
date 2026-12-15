# SPDX-License-Identifier: GPL-3.0-or-later
"""Preparación de históricos para intercambio entre instalaciones.

La preparación conserva la fila original y produce una nueva fila con
identificadores locales y nueva huella. No escribe en SQLite, no asigna
permisos y no vuelve a ejecutar los motores económicos. El coordinador de
intercambio deberá autorizar ambos extremos y conservar la procedencia.
"""
from dataclasses import replace
import hashlib
import json

from core import comparar_presupuestos as C
from core import archivo_financiero as F
from core.finanzas_ofertas import Escenario, ResultadoFinanciero

_META_C = ('propietario_id', 'proyecto_base_id', 'nombre', 'version', 'creada_utc')
_META_F = ('propietario_id', 'proyecto_id', 'comparacion_id', 'clase', 'nombre',
           'version', 'creada_utc')


def _huella(texto):
    return hashlib.sha256(texto.encode('utf-8')).hexdigest()


def _leer(fila, claves):
    texto = fila['contenido']
    if not isinstance(texto, str) or len(texto.encode('utf-8')) > F._MAX_BYTES:
        raise C.ComparacionInvalida("Tamaño histórico no admitido")
    if _huella(texto) != fila['huella']:
        raise C.ComparacionInvalida("Huella histórica incorrecta")
    d = json.loads(texto)
    if d['esquema'] != 1 or any(d[k] != fila[k] for k in claves):
        raise C.ComparacionInvalida("Metadatos históricos discordantes")
    return d


def _id(valor):
    if type(valor) is not int or valor <= 0:
        raise C.ComparacionInvalida("Identificador histórico inválido")
    return valor


def _mapear(mapa, origen):
    _id(origen)
    if origen not in mapa:
        raise C.ComparacionInvalida("Falta un proyecto o documento relacionado")
    return _id(mapa[origen])


def _mapa_proyectos(mapa):
    for k,v in mapa.items():
        _id(k)
        _id(v)
    if len(set(mapa.values())) != len(mapa):
        raise C.ComparacionInvalida("Dos proyectos distintos comparten destino")


def _preparado(fila, d, claves):
    contenido = json.dumps(d, ensure_ascii=False, sort_keys=True,
                           separators=(',', ':'), allow_nan=False)
    if len(contenido.encode('utf-8')) > F._MAX_BYTES:
        raise C.ComparacionInvalida("Tamaño histórico no admitido")
    return {
        'original': dict(fila),
        'adaptado': {**{k:d[k] for k in claves},
                     'contenido': contenido, 'huella': _huella(contenido)},
    }


def preparar_comparacion(fila, proyectos, propietario):
    """El llamante debe haber comprobado permisos del propietario de origen."""
    _mapa_proyectos(proyectos)
    d = _leer(fila, _META_C)
    base = _id(d['proyecto_base_id'])
    ofertas = C._decodificar_archivo(d['ofertas'])
    if not isinstance(ofertas,tuple) or not 1 <= len(ofertas) <= 20:
        raise C.ComparacionInvalida("Ofertas históricas inválidas")
    vistos = set()
    nuevas = []
    for o in ofertas:
        if not isinstance(o,C.OfertaArchivada):
            raise C.ComparacionInvalida("Oferta histórica inválida")
        viejo = _id(o.proyecto_id)
        if viejo == base or viejo in vistos:
            raise C.ComparacionInvalida("Oferta histórica duplicada")
        vistos.add(viejo)
        nuevo = _mapear(proyectos,viejo)
        if o.recursos.proyecto_id != viejo or o.descompuestos.proyecto_id != viejo:
            raise C.ComparacionInvalida("Referencias internas discordantes")
        nuevas.append(replace(o, proyecto_id=nuevo,
            recursos=replace(o.recursos,proyecto_id=nuevo),
            descompuestos=replace(o.descompuestos,proyecto_id=nuevo)))
    d['propietario_id'] = _id(propietario)
    d['proyecto_base_id'] = _mapear(proyectos,base)
    d['ofertas'] = C._codificar_archivo(tuple(nuevas))
    p = _preparado(fila,d,_META_C)
    p['proyectos_oferta'] = tuple(sorted(vistos))
    return p


def preparar_escenario(fila, proyectos, propietario, comparaciones):
    """comparaciones: id original -> (id nuevo, base original, ids ofertas)."""
    _mapa_proyectos(proyectos)
    d = _leer(fila,_META_F)
    if d['motor'] != 1 or not isinstance(d['moneda'],str) or not d['moneda']:
        raise C.ComparacionInvalida("Motor o moneda histórica no admitidos")
    entradas = F._decodificar(d['entradas'])
    resultado = F._decodificar(d['resultado'])
    if not isinstance(entradas,dict):
        raise C.ComparacionInvalida("Entradas históricas inválidas")
    base = _id(d['proyecto_id'])
    if d['clase']=='ofertas':
        cid = _id(d['comparacion_id'])
        if cid not in comparaciones:
            raise C.ComparacionInvalida("Falta la comparación archivada")
        nueva_cid, base_c, ofertas = comparaciones[cid]
        if base_c != base:
            raise C.ComparacionInvalida("Base de comparación discordante")
        if set(entradas) != {'escenarios','fecha_base','tasa_anual'}:
            raise C.ComparacionInvalida("Entradas de ofertas inválidas")
        escenarios = entradas['escenarios']
        if (not isinstance(escenarios,tuple) or not escenarios
                or not all(isinstance(s,Escenario) for s in escenarios)
                or not isinstance(resultado,tuple) or not resultado
                or not all(isinstance(r,ResultadoFinanciero) for r in resultado)):
            raise C.ComparacionInvalida("Resultados de ofertas inválidos")
        ids_e = [_id(s.oferta_id) for s in escenarios]
        ids_r = [_id(r.oferta_id) for r in resultado]
        if (len(set(ids_e)) != len(ids_e) or len(set(ids_r)) != len(ids_r)
                or set(ids_e) != set(ofertas) or set(ids_r) != set(ofertas)):
            raise C.ComparacionInvalida("Ofertas de escenario discordantes")
        entradas['escenarios'] = tuple(replace(s,oferta_id=_mapear(proyectos,s.oferta_id))
                                        for s in escenarios)
        resultado = tuple(replace(r,oferta_id=_mapear(proyectos,r.oferta_id))
                          for r in resultado)
        d['comparacion_id'] = _id(nueva_cid)
    elif d['clase']=='tesoreria':
        if (d['comparacion_id'] is not None or not isinstance(resultado,dict)
                or set(entradas) != {'flujos','fecha_base','saldo_inicial','tasa_anual','decimales','linea'}):
            raise C.ComparacionInvalida("Escenario de tesorería inválido")
    else:
        raise C.ComparacionInvalida("Clase histórica desconocida")
    d['propietario_id'] = _id(propietario)
    d['proyecto_id'] = _mapear(proyectos,base)
    d['entradas'] = F._codificar(entradas)
    d['resultado'] = F._codificar(resultado)
    return _preparado(fila,d,_META_F)
