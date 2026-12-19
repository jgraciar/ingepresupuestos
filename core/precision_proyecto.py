# SPDX-License-Identifier: GPL-3.0-or-later
"""Preferencias de precisión persistidas por proyecto, con alcance de cálculo.

El contexto no altera las preferencias globales ni se comparte entre hilos.
La ausencia de configuración específica conserva el comportamiento histórico.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps


@dataclass(frozen=True)
class PrecisionProyecto:
    monto: int = 2
    pu: int = 2
    metrado: int = 2
    mo: int = 4
    mat: int = 4
    eq: int = 4
    sc: int = 4
    otro: int = 4

    def __post_init__(self):
        if any(type(n) is not int or not 0 <= n <= 6 for n in self.valores):
            raise ValueError('Precisión por proyecto inválida: se requieren enteros de 0 a 6.')

    @property
    def valores(self):
        return (self.monto,self.pu,self.metrado,self.mo,self.mat,self.eq,self.sc,self.otro)

    def cantidad(self,tipo):
        return {'MO':self.mo,'MAT':self.mat,'EQ':self.eq,'SC':self.sc,'OTRO':self.otro}.get(tipo,self.mat)


_ACTIVA=ContextVar('precision_proyecto_actual',default=None)

_DDL="""CREATE TABLE IF NOT EXISTS precision_proyectos (
    proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
    monto INTEGER NOT NULL CHECK(typeof(monto)='integer' AND monto BETWEEN 0 AND 6),
    pu INTEGER NOT NULL CHECK(typeof(pu)='integer' AND pu BETWEEN 0 AND 6),
    metrado INTEGER NOT NULL CHECK(typeof(metrado)='integer' AND metrado BETWEEN 0 AND 6),
    mo INTEGER NOT NULL CHECK(typeof(mo)='integer' AND mo BETWEEN 0 AND 6),
    mat INTEGER NOT NULL CHECK(typeof(mat)='integer' AND mat BETWEEN 0 AND 6),
    eq INTEGER NOT NULL CHECK(typeof(eq)='integer' AND eq BETWEEN 0 AND 6),
    sc INTEGER NOT NULL CHECK(typeof(sc)='integer' AND sc BETWEEN 0 AND 6),
    otro INTEGER NOT NULL DEFAULT 4 CHECK(typeof(otro)='integer' AND otro BETWEEN 0 AND 6)
)"""


def crear_tabla_precision(conn):
    conn.execute(_DDL)
    if 'otro' not in {r[1] for r in conn.execute('PRAGMA table_info(precision_proyectos)')}:
        conn.execute("ALTER TABLE precision_proyectos ADD COLUMN otro INTEGER NOT NULL DEFAULT 4 CHECK(typeof(otro)='integer' AND otro BETWEEN 0 AND 6)")
        conn.execute('UPDATE precision_proyectos SET otro=mat')


def leer_precision(conn,proyecto_id,*,esquema='main'):
    """None para proyectos de bases anteriores o que heredan las preferencias."""
    if esquema not in ('main','src'):
        raise ValueError('Esquema de precisión inválido.')
    if conn.execute(f"SELECT 1 FROM {esquema}.sqlite_master WHERE type='table' AND name='precision_proyectos'").fetchone() is None:
        return None
    columna='otro' if 'otro' in {r[1] for r in conn.execute(f'PRAGMA {esquema}.table_info(precision_proyectos)')} else 'mat'
    r=conn.execute(f"""SELECT monto,pu,metrado,mo,mat,eq,sc,{columna} FROM {esquema}.precision_proyectos
                      WHERE proyecto_id=?""",(proyecto_id,)).fetchone()
    return None if r is None else PrecisionProyecto(*r)


def guardar_precision(conn,proyecto_id,precision):
    """Inserta preferencias explícitas sin commit ni modificación global.

    Una edición posterior de estos parámetros exige reconciliar las cantidades
    y los PU guardados. Esta primitiva no recalcula un proyecto existente.
    """
    if not isinstance(precision,PrecisionProyecto):
        raise TypeError('Se requiere una PrecisionProyecto.')
    if conn.execute('PRAGMA foreign_keys').fetchone()[0]!=1:
        raise ValueError('La configuración de precisión requiere claves foráneas activas.')
    if conn.execute("SELECT 1 FROM proyectos WHERE id=?",(proyecto_id,)).fetchone() is None:
        raise ValueError('Proyecto inexistente.')
    crear_tabla_precision(conn)
    conn.execute("""INSERT INTO precision_proyectos(proyecto_id,monto,pu,metrado,mo,mat,eq,sc,otro)
                    VALUES (?,?,?,?,?,?,?,?,?)""",(proyecto_id,*precision.valores))


def precision_activa():
    return _ACTIVA.get()


@contextmanager
def usar_precision_proyecto(conn,proyecto_id):
    # Incluso None debe prevalecer sobre el contexto de otra obra.
    p=leer_precision(conn,proyecto_id)
    token=_ACTIVA.set(p)
    try:
        yield p
    finally:
        _ACTIVA.reset(token)


def precision_de_partida(conn,part_id):
    r=conn.execute('SELECT proyecto_id FROM partidas WHERE id=?',(part_id,)).fetchone()
    return None if r is None else r[0]


def con_precision_partida(func):
    """Para operaciones cuya conexión y partida son los dos primeros argumentos."""
    @wraps(func)
    def envolver(conn,part_id,*args,**kwargs):
        with usar_precision_proyecto(conn,precision_de_partida(conn,part_id)):
            return func(conn,part_id,*args,**kwargs)
    return envolver


def con_precision_proyecto(func):
    """Para operaciones cuya conexión y proyecto son los dos primeros argumentos."""
    @wraps(func)
    def envolver(conn,*args,**kwargs):
        # Algunos consumidores usan el nombre histórico pid o proyecto_id.
        pid=args[0] if args else kwargs.get('proyecto_id',kwargs.get('pid'))
        with usar_precision_proyecto(conn,pid):
            return func(conn,*args,**kwargs)
    return envolver

@contextmanager
def usar_precision_por_id(proyecto_id):
    """Alcance de presentación cuando el llamador no posee una conexión."""
    if proyecto_id is None:
        yield precision_activa()
        return
    from core.database import get_db
    conn=get_db()
    try:
        p=leer_precision(conn,proyecto_id)
    finally:
        conn.close()
    token=_ACTIVA.set(p)
    try:
        yield p
    finally:
        _ACTIVA.reset(token)


def con_precision_vista(func):
    """Alcance por proyecto para entradas síncronas de la vista, no global."""
    @wraps(func)
    def envolver(self,*args,**kwargs):
        with usar_precision_por_id(self.pid):
            return func(self,*args,**kwargs)
    return envolver
