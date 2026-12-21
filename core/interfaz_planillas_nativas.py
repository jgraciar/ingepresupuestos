# SPDX-License-Identifier: GPL-3.0-or-later
"""Adaptador de edición protegida y exportación para la interfaz de escritorio."""
from copy import deepcopy
from decimal import Decimal
import re

from core.planilla_nativa_pzh import _decimal, _recalcular

_TABLAS = {'ole': 'planillas_nativas_ole', 'pzh': 'planillas_nativas_pzh',
           'bc3': 'planillas_historicas_bc3'}


def _existe(conn, tabla):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                        (tabla,)).fetchone() is not None


def tipo_planilla(conn, partida):
    tipos = [tipo for tipo, tabla in _TABLAS.items()
             if _existe(conn, tabla) and conn.execute(
                 f'SELECT 1 FROM {tabla} WHERE partida_id=?', (partida,)).fetchone()]
    if len(tipos) > 1:
        raise ValueError('Partida con dos planillas nativas.')
    return tipos[0] if tipos else None


def opciones_importacion_bc3(politica):
    if politica == 'historicos':
        return dict(politica_precios='declarados', mediciones_historicas=True,
                    acu_historicos=True)
    if politica in ('recalculados', 'declarados'):
        return dict(politica_precios=politica)
    raise ValueError('Modalidad BC3 desconocida.')


def modalidad_revision(conn, pid):
    """No infiere el formato a partir del nombre de la obra ni de la extensión."""
    tipos = [tipo for tipo in ('pzh', 'bc3') if _existe(conn, _TABLAS[tipo])
             and conn.execute(f'''SELECT 1 FROM {_TABLAS[tipo]} n
                 JOIN partidas p ON p.id=n.partida_id WHERE p.proyecto_id=?''',
                              (pid,)).fetchone()]
    if len(tipos) > 1:
        raise ValueError('El proyecto mezcla procedencias de revisión incompatibles.')
    if tipos == ['pzh']:
        return 'revision_mediciones_pzh'
    if tipos == ['bc3']:
        if _existe(conn, 'bc3_acu_historicos') and conn.execute(
                'SELECT 1 FROM bc3_acu_historicos WHERE proyecto_id=?', (pid,)).fetchone():
            return 'revision_acu_historicos'
        return 'revision_mediciones_historicas'
    return None


def leer_planilla(conn, partida, tipo):
    if tipo_planilla(conn, partida) != tipo:
        raise ValueError('La procedencia de la planilla ha cambiado.')
    if tipo == 'pzh':
        from core.planilla_nativa_pzh import leer_planilla_pzh
        return leer_planilla_pzh(conn, partida)
    if tipo == 'bc3':
        from core.planilla_historica_bc3 import leer_planilla_historica
        return leer_planilla_historica(conn, partida)
    raise ValueError('La planilla requiere otro editor.')


def texto_dimension(valor):
    return '' if valor is None else str(valor).replace('.', ',')


def interpretar_dimension(texto, tipo):
    texto = texto.strip().replace(',', '.')
    if not texto:
        return None
    if len(texto) > 64 or not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?', texto):
        raise ValueError('Introduzca un decimal sin separadores de miles.')
    d = _decimal(texto)
    if tipo not in ('pzh', 'bc3') or d != d.quantize(Decimal('.01')):
        raise ValueError('La revisión BC3 histórica admite dimensiones de dos decimales.')
    return str(d)


def previsualizar(grupo, cambios, tipo):
    """Borrador aislado: aplica una edición por ID, sin alterar marcas u orden."""
    filas = deepcopy(grupo['actual']['filas'])
    por_id = {f['identificador']: f for f in filas}
    for i, e in cambios.items():
        f = por_id[i]
        if 'comentario' in e:
            c = e['comentario']
            if len(c) > 65535 or '\x00' in c:
                raise ValueError('Comentario no válido.')
            try:
                f['comentario_hex'] = c.encode('cp1252').hex()
            except UnicodeEncodeError as exc:
                raise ValueError('Comentario fuera de CP1252.') from exc
        if 'dimensiones' in e:
            f['dimensiones'] = [interpretar_dimension(texto_dimension(x), tipo)
                               for x in e['dimensiones']]
    actual = _recalcular(filas)
    from core.bc3_revision_pzh import _validar_medicion
    revision = [(b'1' if f['indicador'] == 2 else b'', bytes.fromhex(f['comentario_hex']),
                 tuple(None if n is None else Decimal(n) for n in f['dimensiones']))
                for f in actual['filas']]
    _validar_medicion(Decimal(actual['total']), revision)
    return actual


def guardar_planilla(conn, partida, tipo, grupo, cambios):
    """Requiere transacción del llamador; comprueba el estado y la previsualización."""
    from core.config import puede_editar
    if grupo['partida_id'] != partida or not cambios:
        raise ValueError('La edición no corresponde a la partida o no contiene cambios.')
    if not conn.in_transaction:
        raise ValueError('La edición requiere una transacción activa.')
    estado = conn.execute('''SELECT p.estado FROM proyectos p JOIN partidas a
        ON a.proyecto_id=p.id WHERE a.id=?''', (partida,)).fetchone()
    if estado is None or not puede_editar(estado[0] or 'elaboracion', 'presupuesto'):
        raise ValueError('El presupuesto ya no admite edición.')
    if tipo_planilla(conn, partida) != tipo:
        raise ValueError('La procedencia de la planilla ha cambiado.')
    esperado = previsualizar(grupo, cambios, tipo)
    ediciones = [dict(e, identificador=i) for i, e in cambios.items()]
    if tipo == 'pzh':
        from core.planilla_nativa_pzh import guardar_ediciones_planilla_pzh as guardar
    elif tipo == 'bc3':
        from core.planilla_historica_bc3 import guardar_ediciones_planilla_historica as guardar
    else:
        raise ValueError('La planilla requiere otro editor.')
    actual = guardar(conn, partida, ediciones, version=grupo['version'])
    if actual['actual'] != esperado:
        raise ValueError('El cálculo guardado no coincide con la previsualización.')
    return actual
