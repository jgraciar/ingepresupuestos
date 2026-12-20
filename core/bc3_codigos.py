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
    def __init__(self, preferidos=(), reservados=(), *, recursos=()):
        # Reutilizar un código original solo si identifica inequívocamente
        # una aparición. No fusionar dos análisis ni dos precios distintos.
        self.frecuencias = Counter(x.upper() for x in preferidos if x)
        self.usados = {x.upper() for x in reservados}
        self.protegidos = {x.upper() for x in self.frecuencias if self._valido(x)}
        self.protegidos_recursos = {x.upper() for x in recursos if self._valido(x)}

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
        while (candidato.upper() in self.usados or candidato.upper() in self.protegidos
               or candidato.upper() in self.protegidos_recursos):
            i+=1
            sufijo='_'+str(i)
            candidato=alternativo[:20-len(sufijo)]+sufijo
        self.usados.add(candidato.upper())
        return candidato


    def asignar_recurso(self, preferido, alternativo, *, subcontrata=False):
        if (not subcontrata and self._valido(preferido)
                and preferido.upper() not in self.usados
                and preferido.upper() not in self.protegidos):
            self.usados.add(preferido.upper())
            return preferido
        return self.asignar(None, alternativo)


def anotacion_recurso(origen, codigo):
    """Metadato reversible en ~T cuando el código visible debe cambiar."""
    if origen and origen!=codigo:
        return 'IP-CODIGO-RECURSO: '+origen.encode('utf-8').hex()
    return ''


def origen_recurso(bc3, codigo):
    if bc3.get('programa')=='IngePresupuestos':
        texto=bc3['textos'].get(codigo,'')
        m=re.fullmatch(r'IP-CODIGO-RECURSO: ([0-9a-f]{2,1024})',texto)
        if m:
            try:
                origen=bytes.fromhex(m[1]).decode('utf-8')
                if origen and not any(ord(c)<32 for c in origen):
                    return origen
            except (ValueError,UnicodeError):
                pass
    return codigo
