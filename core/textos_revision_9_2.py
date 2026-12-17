# SPDX-License-Identifier: GPL-3.0-or-later
"""Textos editables por concepto, con contraste documental no sustitutivo."""
from dataclasses import dataclass
import hashlib
from core.textos_modernos import leer_textos_modernos
from core.rtf_texto_moderno import extraer_texto_rtf

@dataclass(frozen=True)
class Texto92:
    codigo: bytes
    texto: str
    sha256_rtf: str
    contraste: str

def normalizar(t):
    return ' '.join(t.translate(str.maketrans('“”‘’','""\'\'')).split())

def leer_textos_92(datos,bc3=None):
    """El original manda: el contraste no sustituye un texto por otro."""
    rtf=leer_textos_modernos(datos)
    ref={}
    if bc3 is not None:
        for l in bc3.split(b'~'):
            f=l.strip().split(b'|')
            if f[0]!=b'T':continue
            k=f[1].rstrip(b'#')
            if k in ref:raise ValueError('Texto BC3 duplicado.')
            ref[k]=f[2].decode('cp1252')
    salida=[]
    for k,b in sorted(rtf.items()):
        texto=extraer_texto_rtf(b)
        if bc3 is None:estado='sin_contraste'
        elif k not in ref:estado='no_exportado'
        elif normalizar(texto)==normalizar(ref[k]):estado='coincide'
        else:estado='texto_exportado_diferente'
        salida.append(Texto92(k,texto,hashlib.sha256(b).hexdigest(),estado))
    return tuple(salida)
