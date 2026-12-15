# SPDX-License-Identifier: GPL-3.0-or-later
"""Perfil de precisión persistente y contexto de cálculo aislado.

Un perfil nulo conserva el comportamiento histórico hasta completar la
migración. Nunca se cambia la configuración global al entrar en un contexto.
"""
from dataclasses import dataclass, asdict
from contextlib import contextmanager
from contextvars import ContextVar
import json


@dataclass(frozen=True)
class PrecisionProyecto:
    importes: int
    mediciones: int
    parciales_medicion: int
    mo: int
    mat: int
    eq: int
    sc: int
    procedencia: str

    def __post_init__(self):
        for clave in ('importes','mediciones','parciales_medicion','mo','mat','eq','sc'):
            valor = getattr(self, clave)
            if type(valor) is not int or not 0 <= valor <= 6:
                raise ValueError(f'Precisión inválida: {clave}')
        if self.procedencia not in ('configuracion','bc3','sqlite','manual'):
            raise ValueError('Procedencia de precisión inválida')

    def serializar(self):
        return json.dumps({'version':1,**asdict(self)},sort_keys=True,separators=(',',':'))

    @classmethod
    def leer(cls, texto):
        datos=json.loads(texto)
        if not isinstance(datos,dict) or datos.pop('version',None)!=1:
            raise ValueError('Versión de perfil económico no admitida')
        try:
            return cls(**datos)
        except TypeError as e:
            raise ValueError('Perfil económico incompleto o desconocido') from e


_activo=ContextVar('precision_proyecto',default=None)


def actual():
    return _activo.get()


@contextmanager
def contexto(perfil):
    if perfil is not None and not isinstance(perfil,PrecisionProyecto):
        raise TypeError('Perfil económico no válido')
    token=_activo.set(perfil)
    try:
        yield perfil
    finally:
        _activo.reset(token)


def cargar(conn,pid):
    fila=conn.execute('SELECT precision_economica FROM proyectos WHERE id=?',(pid,)).fetchone()
    if fila is None:
        raise ValueError('Proyecto inexistente')
    return PrecisionProyecto.leer(fila[0]) if fila[0] else None


def guardar(conn,pid,perfil):
    if not isinstance(perfil,PrecisionProyecto):
        raise TypeError('Perfil económico no válido')
    cur=conn.execute('UPDATE proyectos SET precision_economica=? WHERE id=?',
                     (perfil.serializar(),pid))
    if cur.rowcount!=1:
        raise ValueError('Proyecto inexistente')


def desde_configuracion():
    from core import database as db
    # Capturar los valores globales, no un eventual contexto de otro proyecto.
    with contexto(None):
        dp,dm=db.get_decimales_ppto(),db.get_decimales_metrado()
        return PrecisionProyecto(dp,dm,dm,*(db.get_decimales_cant_acu(t)
                                for t in ('MO','MAT','EQ','SC')),'configuracion')


@contextmanager
def proyecto(conn,pid):
    with contexto(cargar(conn,pid)) as perfil:
        yield perfil
