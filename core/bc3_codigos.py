# SPDX-License-Identifier: GPL-3.0-or-later
"""Códigos de concepto en la exportación.

El importador histórico conserva el código de la partida en la primera
línea de especificaciones. No se confunde ese dato con el código local
del catálogo de recursos, que puede haber sido reasignado al importar.
"""
import re
from collections import Counter

_RE_COD = re.compile(r'[A-Za-z0-9ñÑ.$_-]{1,20}')
_RE_ORIGEN = re.compile(r'^Código BC3: ([^\r\n]+)(?:\r?\n|$)')


def codigo_origen(texto):
    m = _RE_ORIGEN.match(texto or '')
    return m[1].strip().rstrip('#') if m else None


class CodigosBC3:
    def __init__(self, preferidos=(), reservados=()):
        # Reutilizar un código original solo si identifica inequívocamente
        # una aparición. No fusionar dos análisis ni dos precios distintos.
        self.frecuencias = Counter(x.upper() for x in preferidos if x)
        self.usados = {x.upper() for x in reservados}
        self.protegidos = {x.upper() for x in self.frecuencias if self._valido(x)}

    @staticmethod
    def _valido(c):
        return bool(c and _RE_COD.fullmatch(c) and not c.upper().startswith('SC_'))

    def asignar(self, preferido, alternativo):
        if (self._valido(preferido) and self.frecuencias[preferido.upper()]==1
                and preferido.upper() not in self.usados):
            self.usados.add(preferido.upper())
            return preferido
        candidato=alternativo
        i=0
        while candidato.upper() in self.usados or candidato.upper() in self.protegidos:
            i+=1
            sufijo='_'+str(i)
            candidato=alternativo[:20-len(sufijo)]+sufijo
        self.usados.add(candidato.upper())
        return candidato
