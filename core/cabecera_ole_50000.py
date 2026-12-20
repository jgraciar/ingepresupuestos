# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría del flujo de configuración 50000/GENCAB en la revisión observada.

Las tasas económicas son candidatas a partir de sus valores y de la
documentación funcional; no se aplican ni se consideran acreditadas para
un contrato o certificado. La precisión se contrasta con las planillas.
"""
import hashlib
import struct
from core.compresion_dcl import descomprimir_dcl
from core.auditoria_menfis_ole import _valor


def auditar_cabecera_50000(flujo):
    if (not isinstance(flujo, bytes) or len(flujo) < 15
            or struct.unpack_from('<I', flujo, 4)[0] != 1104
            or flujo[8:12] != bytes.fromhex('15cd5b07')):
        raise ValueError('Cabecera 50000 no contrastada.')
    datos = descomprimir_dcl(flujo[12:], 1104)
    if datos[:32] != bytes.fromhex('4d454e323530383937' + '00' * 23):
        raise ValueError('Revisión de cabecera 50000 no contrastada.')
    campos = dict(zip(range(960, 1008, 4), struct.unpack_from('<12i', datos, 960)))
    coef = {p: str(_valor(datos, p)) for p in range(1008, 1056, 8)}
    p1, p2 = campos[968], campos[988]
    return {
        'envoltura_campo_0': struct.unpack_from('<I', flujo)[0],
        'bytes_originales': len(datos),
        'sha256_flujo': hashlib.sha256(flujo).hexdigest(),
        'sha256_descodificado': hashlib.sha256(datos).hexdigest(),
        'campos_enteros': {str(p): v for p, v in campos.items()},
        'campos_economicos': {str(p): v for p, v in coef.items()},
        'precision_medicion_candidata': p1 if p1 == p2 and 0 <= p1 <= 6 else None,
        'candidatos_economicos': {'gg_fraccion': coef[1016],
                                  'bi_fraccion': coef[1024],
                                  'iva_fraccion': coef[1048]},
        'aplicacion_economica_autorizada': False,
    }
