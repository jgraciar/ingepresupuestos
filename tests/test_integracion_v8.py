# SPDX-License-Identifier: GPL-3.0-or-later
"""Conjunto binario sintético íntegro; no contiene material de terceros."""
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from core.catalogo_v8 import leer_catalogo_v8
from core.paquete_v8 import preparar_paquete


def p16(p,offset,n):
    struct.pack_into("<H",p,offset,n)


def direccion(pagina,offset):
    n=pagina*512+offset-2
    return struct.pack("<HH",n>>16,n&65535)


def referencia(pagina,slot):
    return b"\x00"+struct.pack("<H",pagina)+bytes([slot])


def pagina(tipo,numero):
    p=bytearray(512)
    p[:2]=tipo
    p16(p,2,numero)
    return p


def variable(numero,registros):
    p=pagina(b"\x00V",numero)
    p16(p,10,len(registros))
    pos=12
    p16(p,510,pos)
    for i,r in enumerate(registros):
        bloque=b"\xff"*4+r
        p[pos:pos+len(bloque)]=bloque
        pos+=len(bloque)
        p16(p,508-i*2,pos)
    if pos>512-2*(len(registros)+1):
        raise AssertionError("Muestra sintética demasiado grande.")
    return p


def construir_tabla(esquema,paginas,obsoletas=()):
    cab=bytearray(512)
    cab[:8]=b"FC\x00\x00\x01\x00\x00\x00"
    p16(cab,8,512)
    struct.pack_into("<HHH",cab,20,*esquema)
    p16(cab,76,1)
    actual=bytearray(cab)
    struct.pack_into("<I",actual,4,2)
    pp=bytearray(512)
    pp[:2]=b"PP"
    struct.pack_into("<HH",pp,2,1,2)
    for i,p in enumerate(paginas):
        logica=struct.unpack_from("<H",p,2)[0]
        off=8+4*(logica-1)
        pp[off:off+2]=p[:2]
        p16(pp,off+2,3+i)
    return bytes(cab+actual+pp+b"".join(paginas)+b"".join(obsoletas))


def concepto(tipo,unidad,resumen,precio=None):
    r=b"\x02"+bytes([tipo])
    if unidad:
        r+=b"\x05"+unidad+b"\x00"
    r+=b"\x06"+resumen+b"\x00"
    if precio is not None:
        r+=b"\x09"+struct.pack("<d",precio)
    return r+b"\x3a\x01"


def tabla_c():
    idx=pagina(b"\x00\x80",1)
    d=pagina(b"\x00D",2)
    cs=[(b"RAIZ",concepto(4,b"",b"Catalogo")),
        (b"U01",concepto(5,b"ud",b"Partida",10)),
        (b"M01",concepto(8,b"ud",b"Material",5))]
    p16(idx,6,len(cs))
    for j,(k,r) in enumerate(cs):
        clave=k.ljust(13,b" ")
        a=16+21*j
        b=8+19*j
        idx[a:a+13]=clave
        idx[a+13:a+17]=direccion(2,b)
        d[b:b+13]=clave
        d[b+13:b+17]=referencia(3,j)
        p16(d,b+17,1)
    v=variable(3,[r for _,r in cs])
    vieja=variable(3,[cs[0][1],concepto(5,b"ud",b"Partida",99),cs[2][1]])
    return construir_tabla((1,13,19),(idx,d,v),(vieja,))


def tabla_r():
    idx=pagina(b"\x00\x82",1)
    padres=pagina(b"\x00\x80",2)
    d=pagina(b"\x00D",3)
    rs=[(b"RAIZ",b"U01",b"\x01\x04\x00"),
        (b"RAIZ",b"M01",b"\x01\x04\x00"),
        (b"U01",b"M01",b"\x0e"+struct.pack("<d",2))]
    p16(idx,6,len(rs))
    p16(padres,6,2)
    refs=[direccion(3,8+50*j) for j in range(len(rs))]
    fin=b"\xff"*4
    for j,(p,h,_) in enumerate(rs):
        clave=p.ljust(13,b" ")+h.ljust(13,b" ")+b"  "
        a=16+36*j
        b=8+50*j
        idx[a:a+28]=clave
        idx[a+28:a+32]=refs[j]
        d[b:b+28]=clave
        d[b+28:b+32]=referencia(4,j)
        d[b+32:b+36]=refs[0] if j==1 else fin
        d[b+36:b+40]=refs[1] if j==0 else fin
        p16(d,b+48,1)
    for j,(k,a,b) in enumerate(((b"RAIZ",refs[0],refs[1]),(b"U01",refs[2],refs[2]))):
        off=16+25*j
        padres[off:off+13]=k.ljust(13,b" ")
        padres[off+13:off+17]=a
        padres[off+17:off+21]=b
    return construir_tabla((3,28,50),(idx,padres,d,variable(4,[r for _,_,r in rs])))


def tabla_b():
    idx=pagina(b"\x00\x80",1)
    d=pagina(b"\x00D",2)
    clave=b"\x03"+b"U01".ljust(13,b" ")
    texto=b"Descripcion completa"
    p16(idx,6,1)
    idx[16:30]=clave
    idx[30:34]=direccion(2,8)
    d[8:22]=clave
    struct.pack_into("<I",d,26,len(texto))
    d[42:46]=referencia(3,0)
    p16(d,54,1)
    return construir_tabla((1,34,48),(idx,d,variable(3,[texto])))


class IntegracionV8Test(unittest.TestCase):
    def test_zip_nativo_hasta_paquete(self):
        with TemporaryDirectory() as d:
            origen=Path(d)/"origen.zip"
            destino=Path(d)/"resultado.zip"
            with ZipFile(origen,"w") as z:
                z.writestr("obra.pz8",b"8.0 ")
                z.writestr("obraB.pt8",tabla_b())
                z.writestr("obraC.pt8",tabla_c())
                z.writestr("obraR.pt8",tabla_r())
            inicial=origen.read_bytes()
            r=leer_catalogo_v8(origen)
            self.assertEqual(len(r.economia.conceptos),2)
            self.assertEqual(r.economia.conceptos[b"U01"].precio,10)
            self.assertEqual(r.directorios["C"],(2,1,3))
            self.assertEqual(len(r.relaciones.relaciones),3)
            self.assertTrue(r.conciliaciones[b"U01"].coincide)
            self.assertEqual(r.textos.textos[b"U01"],b"Descripcion completa")
            informe=preparar_paquete(origen,destino,divisa="EUR")
            self.assertTrue(informe["importacion_autorizada"])
            self.assertEqual(origen.read_bytes(),inicial)
            with ZipFile(destino) as z:
                b=z.read("catalogo.bc3")
                self.assertIn(b"~C|U01|ud|Partida|10.0||0|",b)
                self.assertIn(b"~T|U01|Descripcion completa|",b)
                self.assertIn(b"~D|U01|M01\\1\\2.0\\|",b)


if __name__=="__main__":
    unittest.main()
