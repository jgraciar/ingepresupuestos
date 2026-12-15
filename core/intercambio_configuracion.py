# SPDX-License-Identifier: GPL-3.0-or-later
"""Metadatos económicos del intercambio nativo.

La precisión es global en el núcleo actual. No modificar la configuración
del receptor para acomodar una obra: cambiaría también las obras existentes.
"""
CLAVES_PRECISION = (
    'decimales_presupuesto', 'decimales_metrado', 'decimales_cantidad_acu',
    'decimales_cantidad_mo', 'decimales_cantidad_mat',
    'decimales_cantidad_eq', 'decimales_cantidad_sc',
)
CLAVES_EXPORTACION = (*CLAVES_PRECISION, 'cron_pred_numbering', 'val_pu_congelado')


def _config(conn, esquema):
    if not conn.execute(
        f"SELECT 1 FROM {esquema}.sqlite_master WHERE type='table' AND name='configuracion'"
    ).fetchone():
        return {}
    return dict(conn.execute(
        f"SELECT clave,valor FROM {esquema}.configuracion WHERE clave IN "
        f"({','.join('?' for _ in CLAVES_EXPORTACION)})",
        CLAVES_EXPORTACION))


def _perfil(conf):
    base = conf.get('decimales_presupuesto', '2')
    acu = conf.get('decimales_cantidad_acu', '4')
    valores = {
        'decimales_presupuesto': base,
        'decimales_metrado': conf.get('decimales_metrado', base),
        **{f'decimales_cantidad_{tipo}': conf.get(f'decimales_cantidad_{tipo}', acu)
           for tipo in ('mo','mat','eq','sc')},
    }
    perfil = {}
    for clave, valor in valores.items():
        try:
            n = int(valor)
        except (ValueError, TypeError) as e:
            raise ValueError(f"Precisión inválida: {clave}") from e
        if not 0 <= n <= 6:
            raise ValueError(f"Precisión fuera de rango: {clave}")
        perfil[clave] = n
    return perfil


def exportar_configuracion(src, dst):
    datos = _config(src, 'main')
    _perfil(datos)
    dst.executemany("INSERT INTO configuracion (clave,valor) VALUES (?,?)",
                    datos.items())


def comprobar_precision(conn):
    origen = _config(conn, 'src')
    # Archivos antiguos sin metadatos de precisión: conservar la compatibilidad
    # anterior. No se puede certificar su equivalencia económica.
    if not any(k in origen for k in CLAVES_PRECISION):
        return
    a, b = _perfil(origen), _perfil(_config(conn, 'main'))
    diferencias = [f"{k}: {a[k]} / {b[k]}" for k in a if a[k] != b[k]]
    if diferencias:
        raise ValueError("Precisión económica incompatible (origen / destino): "
                         + "; ".join(diferencias))
