# SPDX-License-Identifier: GPL-3.0-or-later
import io
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from zipfile import ZipFile
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido, leer_base_directa
from core.certificacion_medic_cyp import leer_medic_v3,auditar_medic_v3,auditar_copias_dbz


def registro(n=5, clave=b"MEDIC_00000000"):
    b=b"\xff\xff\x03\x00"+struct.pack("<I",n)
    for i,q in enumerate((100,25,0,10,25)[:n]):
        b+=b"\0"+struct.pack("<dd",q,0)+b"\0"
    if n<=2:
        b+=bytes(10)
    else:
        b+=struct.pack("<d",2.5)
        b+=(b"\x01\x01"+bytes(6)+b"\x01\0\0" if n==4 else
            b"\x01\x02"+bytes(6)+b"\x01\0\0\x01\0\x01\0\0")
    return RegistroCYP(clave,memoryview(b),memoryview(b""))


def componentes(n=5,*,hueco=False):
    r=registro(n)
    b=bytes(r.principal)
    dat=(b"?" if hueco else b"")+b
    idx=b"\xff\xff\x04\x00\xff\xff"+struct.pack("<II",len(dat),1)
    idx+=struct.pack("<H",len(r.clave))+r.clave
    idx+=struct.pack("<III",int(hueco),len(b),0)+bytes(8)
    return idx,dat


class MedicV3Test(unittest.TestCase):
    def test_acumulado_usa_ultimo_puesto_no_el_intermedio(self):
        for n,importe in ((4,"25.00"),(5,"62.50")):
            m=leer_medic_v3(registro(n))
            self.assertEqual(m.importe_acumulado,D(importe))
            self.assertEqual(m.cantidades[1].cantidad,D(25))
        self.assertIsNone(leer_medic_v3(registro(2)).importe_acumulado)

    def test_auditoria_huecos_sin_autorizar_importacion(self):
        idx,dat=componentes(hueco=True)
        with self.assertRaises(FormatoCYPInvalido):
            leer_base_directa(b"descriptor",idx,dat)
        b=leer_base_directa(b"descriptor",idx,dat,auditar_huecos=True)
        self.assertEqual(b.huecos_no_indexados,((0,1),))
        r=auditar_medic_v3(b)
        self.assertEqual(r["acumulado"],D("62.50"))
        self.assertFalse(r["importacion_autorizada"])
        # Un bloque libre que solapa el registro nunca se acepta.
        malo=idx[:-8]+struct.pack("<III",1,1,1)+bytes(4)
        with self.assertRaises(FormatoCYPInvalido):
            leer_base_directa(b"descriptor",malo,dat,auditar_huecos=True)

    def test_copias_independientes(self):
        f=io.BytesIO()
        with ZipFile(f,"w") as z:
            for j,n in enumerate((4,5)):
                idx,dat=componentes(n,hueco=True)
                z.writestr(f"obra.i{j:02}",idx)
                z.writestr(f"obra.d{j:02}",dat)
        f.seek(0)
        r=auditar_copias_dbz(f,b"descriptor")
        self.assertEqual([x["acumulado"] for x in r],[D(25),D("62.50")])
        self.assertTrue(all(not x["importacion_autorizada"] for x in r))

    def test_historial_declarado_y_contraste(self):
        from core.certificacion_medic_cyp import leer_resumen_certificaciones_v5
        b=b"\xff\xff\x05\x00\x01\x00\x00\x01"+bytes(24)+struct.pack("<I",2)
        for importe in (25,62.5):
            b+=b"\x03"+struct.pack("<dd",18,importe)+bytes(29)
        b+=bytes(18)+struct.pack("<H",3)+b"Ref"
        r=RegistroCYP(b"DG_DATCERTIF",memoryview(b),memoryview(b""))
        self.assertEqual([(n,i) for n,i,_ in leer_resumen_certificaciones_v5(r)],
                         [(1,D(25)),(2,D("62.5"))])
        m=registro()
        base=SimpleNamespace(registros={m.clave:m,r.clave:r},huecos_no_indexados=())
        self.assertEqual(auditar_medic_v3(base)["diferencia_resumen"],D(0))

    def test_rechaza_truncamiento(self):
        r=registro()
        with self.assertRaises(FormatoCYPInvalido):
            leer_medic_v3(RegistroCYP(r.clave,r.principal[:-1],r.secundario))


if __name__=="__main__":
    unittest.main()
