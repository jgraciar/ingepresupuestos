# SPDX-License-Identifier: GPL-3.0-or-later
"""Extrae texto del subconjunto RTF contrastado, sin ejecutar contenido.

El RTF original debe conservarse aparte. No es un motor RTF general.
"""
import re
from core.lector_cyp import FormatoCYPInvalido

_CONTROL = re.compile(rb"\\([a-zA-Z]+)(-?[0-9]+)? ?")
_DESTINOS = set(b"fonttbl colortbl header footer headerl headerr headerf footerl footerr footerf generator".split())
_FORMATO = set(b"rtf ansi deftab paperw paperh margl margt margr margb gutter sectd cols colsx plain pard fi li ri ql qj sb sa sl f fs b i ulnone strike cf fswiss fprq fcharset red green blue deff viewkind lang nouicompat deflang sect highlight tx tqdec rtlch ltrch trowd trgaph trleft trrh trpaddl trpaddr trpaddfl trpaddfr cellx intbl clbrdrb clbrdrl clbrdrr clbrdrt brdrw brdrs brdrcf".split())


def extraer_texto_rtf(datos):
    if not isinstance(datos, bytes) or not datos.startswith(b'{\\rtf') or len(datos)>4*1024*1024:
        raise FormatoCYPInvalido('RTF fuera del subconjunto contrastado.')
    pila=[]
    ignorar=False
    uc=1
    omitir=0
    texto=[]
    i=0

    def emitir(s):
        nonlocal omitir
        if ignorar:
            return
        if omitir:
            omitir-=1
        else:
            texto.append(s)

    while i<len(datos):
        b=datos[i];i+=1
        if b in (10,13):
            continue
        if b==123:
            if len(pila)>=128 or (not pila and i!=1):
                raise FormatoCYPInvalido('Grupos RTF incoherentes.')
            pila.append((ignorar,uc));continue
        if b==125:
            if not pila or (omitir and not ignorar):
                raise FormatoCYPInvalido('Grupo o alternativa Unicode truncados.')
            ignorar,uc=pila.pop();continue
        if not pila:
            if b==0 and i==len(datos):continue
            if b in (9,32):continue
            raise FormatoCYPInvalido('Datos después del documento RTF.')
        if b!=92:
            if b<32 and b!=9:
                raise FormatoCYPInvalido('Carácter de control no contrastado.')
            if not ignorar:
                try:emitir(bytes((b,)).decode('cp1252'))
                except UnicodeError as e:raise FormatoCYPInvalido('Codificación RTF no contrastada.') from e
            continue
        if i>=len(datos):raise FormatoCYPInvalido('Control RTF truncado.')
        c=datos[i]
        if c==39:
            if not re.fullmatch(rb'[0-9a-fA-F]{2}',datos[i+1:i+3]):
                raise FormatoCYPInvalido('Escape hexadecimal inválido.')
            if not ignorar:
                try:emitir(bytes((int(datos[i+1:i+3],16),)).decode('cp1252'))
                except UnicodeError as e:raise FormatoCYPInvalido('Codificación RTF no contrastada.') from e
            i+=3;continue
        if c in (42,92,123,125,126,95,45):
            i+=1
            if c==42:ignorar=True
            else:emitir({92:'\\',123:'{',125:'}',126:'\u00a0',95:'\u2011',45:'\u00ad'}[c])
            continue
        m=_CONTROL.match(datos,i-1)
        if not m:raise FormatoCYPInvalido('Control RTF no contrastado.')
        w,num=m.groups();i=m.end()
        if w==b'bin':raise FormatoCYPInvalido('Objeto binario RTF no contrastado.')
        if w in _DESTINOS:ignorar=True
        if ignorar:continue
        if num and len(num)>10:raise FormatoCYPInvalido('Parámetro RTF fuera de límite.')
        n=int(num) if num else None
        if w==b'ansicpg':
            if n!=1252:raise FormatoCYPInvalido('Página de códigos no contrastada.')
        elif w==b'uc':
            if n is None or not 0<=n<=16:raise FormatoCYPInvalido('Alternativa Unicode no contrastada.')
            uc=n
        elif w==b'u':
            if n is None or not -32768<=n<=65535 or omitir:
                raise FormatoCYPInvalido('Código Unicode incoherente.')
            texto.append(chr(n%65536));omitir=uc
        elif w in (b'par',b'line',b'tab',b'cell',b'row'):
            emitir('\t' if w in (b'tab',b'cell') else '\n')
        elif w in (b'ldblquote',b'rdblquote',b'lquote',b'rquote'):
            emitir({b'ldblquote':'\u201c',b'rdblquote':'\u201d',b'lquote':'\u2018',b'rquote':'\u2019'}[w])
        elif w not in _FORMATO:
            raise FormatoCYPInvalido('Control RTF no contrastado: '+w.decode('ascii'))
    if pila or omitir:raise FormatoCYPInvalido('Documento RTF truncado.')
    try:return ''.join(texto).encode('utf-16le','surrogatepass').decode('utf-16le')
    except UnicodeError as e:raise FormatoCYPInvalido('Secuencia Unicode no válida.') from e
