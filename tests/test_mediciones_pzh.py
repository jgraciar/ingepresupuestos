# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal
from core.lector_cyp import FormatoCYPInvalido
from core.mediciones_pzh import leer_mediciones_pzh, leer_certificaciones_pzh


def muestra(*, certificacion=False):
    cab = bytearray(600)
    struct.pack_into("<I",cab,16,37)
    clave=b"A01".ljust(13,b" ")+b"U01".ljust(15,b" ")
    registros=[]
    offsets=[]
    pos=len(cab)
    for i,campos in enumerate((
        b"\x04Planta baja\x00\x0c"+struct.pack("<d",2)+
        b"\x0d"+struct.pack("<d",3.5)+b"\x0e"+struct.pack("<d",0),
        b"\x04Planta alta\x00\x0c"+struct.pack("<d",-1)+
        b"\x0f"+struct.pack("<d",2.4))):
        fase=5+i if certificacion else 1
        if certificacion and i==0:
            campos=b"\x01\x02\x02\x01"+campos+b"\x10"+struct.pack("<d",99)
        r=b"\x00"+clave+bytes([fase])+campos
        completo=struct.pack("<III",len(r),i,i)+r
        offsets.append(pos)
        pos+=len(completo)
        registros.append(completo)
    i1=b"".join(clave+struct.pack("<I",p) for p in offsets)
    i2=b"".join(clave+bytes([5+i if certificacion else 1])+struct.pack("<I",p)
                for i,p in enumerate(offsets))
    directorio=474 if certificacion else 386
    struct.pack_into("<IIII",cab,directorio,2,len(cab),pos,pos+len(i1))
    struct.pack_into("<I",cab,directorio+92,pos+len(i1)+len(i2))
    return bytes(cab)+b"".join(registros)+i1+i2


class MedicionesPZHTest(unittest.TestCase):
    def test_dimensiones_y_comentarios(self):
        a,b=leer_mediciones_pzh(muestra())
        self.assertEqual((a.padre,a.hijo),(b"A01",b"U01"))
        self.assertEqual((a.comentario,a.unidades,a.longitud,a.anchura,a.altura),
                         (b"Planta baja",Decimal(2),Decimal("3.5"),Decimal(0),None))
        self.assertEqual((b.identificador,b.unidades,b.altura),(1,Decimal(-1),Decimal("2.4")))

    def test_certificaciones_y_valor_auxiliar(self):
        a,b=leer_certificaciones_pzh(muestra(certificacion=True))
        self.assertEqual((a.fase,b.fase),(5,6))
        self.assertEqual((a.indicador,a.estado,a.valor_auxiliar),(2,1,Decimal(99)))
        self.assertEqual(a.parcial,Decimal(0))
        self.assertEqual(b.parcial,Decimal("-2.4"))

    def test_cabecera_horaria_y_presupuesto_sin_mediciones(self):
        for segundo in range(60):
            n=bytearray(muestra(certificacion=True))
            struct.pack_into("<IIII",n,4,14000,23,59,segundo)
            struct.pack_into("<IIII",n,386,0,600,600,600)
            # La tabla vacía termina donde comienza la certificación.
            self.assertEqual(leer_mediciones_pzh(bytes(n)),())
            self.assertEqual(len(leer_certificaciones_pzh(bytes(n))),2)
        for offset,valor in ((8,24),(12,60),(16,60)):
            n=bytearray(muestra(certificacion=True))
            struct.pack_into("<I",n,offset,valor)
            with self.assertRaises(FormatoCYPInvalido):
                leer_certificaciones_pzh(bytes(n))

    def test_variante_2_y_deduccion(self):
        n=bytearray(muestra(certificacion=True))
        struct.pack_into("<I",n,16,2)
        n[600+12+31]=1
        a,b=leer_certificaciones_pzh(bytes(n))
        self.assertEqual(a.indicador,1)
        self.assertEqual(b.parcial,Decimal("-2.4"))

    def test_seleccion_e_identificadores_secundarios(self):
        n=bytearray(muestra(certificacion=True))
        _,inicio,fin,segundo=struct.unpack_from("<IIII",n,474)
        segundo_registro=inicio+12+struct.unpack_from("<I",n,inicio)[0]
        struct.pack_into("<I",n,inicio+8,1)
        struct.pack_into("<I",n,segundo_registro+8,0)
        clave=n[inicio+13:inicio+42]
        n.extend(clave+struct.pack("<I",0))
        struct.pack_into("<II",n,522,1,1)
        struct.pack_into("<I",n,566,len(n))
        a,b=leer_certificaciones_pzh(bytes(n))
        self.assertEqual((a.identificador_secundario,b.identificador_secundario),(1,0))
        n[-5]=3
        with self.assertRaises(FormatoCYPInvalido):
            leer_certificaciones_pzh(bytes(n))

    def test_orden_de_fases_distinto(self):
        n=bytearray(muestra(certificacion=True))
        segundo=struct.unpack_from("<I",n,486)[0]
        n[segundo:segundo+66]=n[segundo+33:segundo+66]+n[segundo:segundo+33]
        a,b=leer_certificaciones_pzh(bytes(n))
        self.assertEqual((a.fase,b.fase),(5,6))

    def test_fase_no_corroborada(self):
        n=bytearray(muestra(certificacion=True))
        n[-5]=3
        with self.assertRaises(FormatoCYPInvalido):
            leer_certificaciones_pzh(bytes(n))

    def test_segundo_indice_incoherente(self):
        n=bytearray(muestra())
        n[-1]^=1
        with self.assertRaises(FormatoCYPInvalido):
            leer_mediciones_pzh(bytes(n))

    def test_campo_no_contrastado(self):
        n=bytearray(muestra())
        n[600+12+30]=0xff
        with self.assertRaises(FormatoCYPInvalido):
            leer_mediciones_pzh(bytes(n))

    def test_truncamiento_y_variante(self):
        n=muestra()
        for datos in (n[:-1],n[:400],n[:16]+b"\xff"*4+n[20:]):
            with self.assertRaises(FormatoCYPInvalido):
                leer_mediciones_pzh(datos)


if __name__=="__main__":
    unittest.main()
