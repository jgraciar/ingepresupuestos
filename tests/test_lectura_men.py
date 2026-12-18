# SPDX-License-Identifier: GPL-3.0-or-later
"""Contenedores y tablas creados aquí; no se distribuyen muestras ajenas."""
import struct
import unittest
from decimal import Decimal as D
from core.contenedor_cfb import leer_cfb, CFBInvalido, FIRMA_CFB
from core.lectura_men import leer_men, contrastar_precios, texto_men

F=0xffffffff; E=0xfffffffe; FAT=0xfffffffd


def cfb(streams):
    """Construye un CFB v3 pequeño con FAT, mini FAT y un almacenamiento."""
    # id 0 raíz; id 1..n streams/almacenamientos. Directorio con árbol simple.
    paths=sorted({p[:i] for p in streams for i in range(1,len(p)+1)})
    ids={p:i+1 for i,p in enumerate(paths)}
    blocks=[]; chain=[]; mb=bytearray(); mf=[]
    def regular(b):
        start=len(blocks)
        n=(len(b)+511)//512
        for i in range(n):
            blocks.append(b[i*512:(i+1)*512].ljust(512,b'\0'))
            chain.append(start+i+1 if i+1<n else E)
        return start if n else E
    def allocate(b):
        if len(b)>=4096:return regular(b)
        if not b:return E
        start=len(mf);n=(len(b)+63)//64
        mb.extend(b.ljust(n*64,b'\0'))
        mf.extend(start+i+1 if i+1<n else E for i in range(n))
        return start
    info={p:allocate(streams[p]) for p in streams}
    mini=regular(bytes(mb)); ms=len(mb)
    mini_fat=regular(struct.pack('<'+'I'*len(mf),*mf).ljust(((len(mf)+127)//128)*512,b'\xff')) if mf else E
    def children(p):return [q for q in paths if q[:-1]==p]
    def entry(p,name,t,start,size):
        r=bytearray(128);nb=name.encode('utf-16le')+b'\0\0';r[:len(nb)]=nb
        struct.pack_into('<HBB',r,64,len(nb),t,1)
        siblings=children(p[:-1]) if p else []; idx=siblings.index(p) if p else 0
        right=ids[siblings[idx+1]] if p and idx+1<len(siblings) else F
        ch=children(p);struct.pack_into('<3I',r,68,F,right,ids[ch[0]] if ch else F)
        struct.pack_into('<IQ',r,116,start,size);return r
    rd=entry((),'Root Entry',5,mini,ms)
    for p in paths:
        rd.extend(entry(p,p[-1],2 if p in streams else 1,info.get(p,0),len(streams.get(p,b''))))
    sd=regular(bytes(rd));fs=len(blocks); chain.append(FAT)
    assert len(chain)<=128
    blocks.append(struct.pack('<128I',*(chain+[F]*(128-len(chain)))))
    h=bytearray(512);h[:8]=FIRMA_CFB
    struct.pack_into('<5H',h,24,0x3e,3,0xfffe,9,6)
    struct.pack_into('<9I',h,40,0,1,sd,0,4096,mini_fat,(len(mf)+127)//128,E,0)
    struct.pack_into('<109I',h,76,fs,*([F]*108))
    return bytes(h)+b''.join(blocks)


def concepto(codigo,precio,cantidad=1):
    b=bytearray(148);struct.pack_into('<I',b,0,1);b[4:4+len(codigo)]=codigo
    b[20:22]=b'ud';b[25:31]=b'Prueba';struct.pack_into('<2d',b,124,precio,cantidad)
    return b


def relacion(p,h,k,q):
    b=bytearray(100);struct.pack_into('<3I',b,0,2,p,h);b[12:12+len(k)]=k
    struct.pack_into('<d',b,44,q);return b


def bloques(rows):
    b=bytearray(struct.pack('<8I',123456789,987654321,0,len(rows),0,0,0,0));ix=[]
    for id_,data,original in rows:
        ix.append((id_,len(b)));b.extend(struct.pack('<8I',123456789,987654321,0,id_,original,len(data),0,1));b.extend(data)
        b.extend(bytes((-len(b))%32))
    return bytes(b),b''.join(struct.pack('<2I',*v) for v in ix)


def muestra():
    cr=concepto(b'##',20)+bytes(148)+concepto(b'01#',20)+concepto(b'P',10,2)
    ir=b''.join(struct.pack('<I16s',i,k) for i,k in ((1,b'##'),(3,b'01#'),(4,b'P')))
    rr=relacion(3,4,b'P',2)+bytes(100)+relacion(1,3,b'01#',1)
    # Orden en índice saliente distinto al orden físico de las relaciones.
    rb,ri=bloques(((1,struct.pack('<I',3),4),(3,struct.pack('<I',1),4)))
    tb,ti=bloques(((4,'Medición'.encode('cp1252'),8),))
    mb,mi=bloques(((1,b'\x11\x22',100),))
    return {('30000',):cr,('c30000',):struct.pack('<5I',3,148,16,2,0),('i30000',):ir,
            ('20000',):rr,('c20000',):struct.pack('<4I',2,100,2,0),
            ('40006',):rb,('j40006',):ri,('40000',):tb,('j40000',):ti,
            ('41000',):mb,('j41000',):mi,('50000','GENCAB'):b'cabecera'}


class Contenedor(unittest.TestCase):
    def test_streams_regulares_mini_y_rutas(self):
        s={('C',):b'Uno',('50000','C'):b'Dos',('texto',):b'x'*4097,('vacío',):b''}
        self.assertEqual(leer_cfb(cfb(s)),s)

    def test_fat_ciclica(self):
        b=bytearray(cfb({('texto',):b'x'*4097}));fs=struct.unpack_from('<I',b,76)[0]
        struct.pack_into('<I',b,(fs+1)*512,0)
        with self.assertRaises(CFBInvalido):leer_cfb(bytes(b))

    def test_minifat_solapada(self):
        b=bytearray(cfb({('A',):b'a',('B',):b'b'}));sd=struct.unpack_from('<I',b,48)[0]
        # Ambos streams apuntarían al mismo minisector.
        struct.pack_into('<I',b,(sd+1)*512+2*128+116,0)
        with self.assertRaises(CFBInvalido):leer_cfb(bytes(b))

    def test_directorio_ciclico(self):
        b=bytearray(cfb({('A',):b'a'}));sd=struct.unpack_from('<I',b,48)[0]
        struct.pack_into('<I',b,(sd+1)*512+128+72,1)
        with self.assertRaises(CFBInvalido):leer_cfb(bytes(b))

    def test_jet_se_rechaza(self):
        with self.assertRaises(CFBInvalido):leer_cfb(b'\x00\x01\x00\x00Standard Jet DB'.ljust(512,b'\0'))


class Obra(unittest.TestCase):
    def test_lectura_completa_orden_huecos_y_precios(self):
        x=leer_men(cfb(muestra()));self.assertFalse(x.importacion_autorizada)
        self.assertEqual((len(x.conceptos),len(x.relaciones),x.huecos_conceptos,x.huecos_relaciones),(3,2,1,1))
        self.assertEqual([r.id for r in x.relaciones],[3,1])
        self.assertEqual(dict((k,(a,b)) for k,a,b in contrastar_precios(x))[b'##'],(D(20),D(20)))
        self.assertEqual(texto_men(x.textos[0]),'Medición')
        self.assertTrue(x.bloques_medicion[0].comprimido)
        self.assertIsNone(texto_men(x.bloques_medicion[0]))

    def test_codigo_indice_no_corresponde(self):
        s=muestra();b=bytearray(s['i30000',]);b[4]=ord('X');s['i30000',]=bytes(b)
        with self.assertRaises(CFBInvalido):leer_men(cfb(s))

    def test_huecos_ciclicos(self):
        s=muestra();b=bytearray(s['20000',]);struct.pack_into('<I',b,104,2);s['20000',]=bytes(b)
        with self.assertRaises(CFBInvalido):leer_men(cfb(s))

    def test_indice_salientes_incorrecto(self):
        s=muestra();b=bytearray(s['40006',]);struct.pack_into('<I',b,64,1);s['40006',]=bytes(b)
        with self.assertRaises(CFBInvalido):leer_men(cfb(s))

    def test_bloque_truncado(self):
        s=muestra();s['40000',]=s['40000',][:65]
        with self.assertRaises(CFBInvalido):leer_men(cfb(s))

    def test_referencia_especial_no_inventa_concepto(self):
        s=muestra();b=bytearray(s['20000',]);struct.pack_into('<I',b,8,0xfffffff0);s['20000',]=bytes(b)
        x=leer_men(cfb(s));self.assertFalse(x.relaciones[1].referencia_resuelta)
        self.assertIsNone(dict((k,v) for k,_,v in contrastar_precios(x))[b'01#'])


if __name__=='__main__':unittest.main()
