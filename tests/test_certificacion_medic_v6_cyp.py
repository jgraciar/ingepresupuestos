# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.certificacion_medic_v6_cyp import leer_medic_v6,auditar_medic_v6
from core.lector_cyp import FormatoCYPInvalido
from test_resumen_certificaciones_cyp_v6 import registro

def reg(k,p,s=b''):
    return SimpleNamespace(clave=k,principal=p,secundario=s)

def medic(hist=(),price=40.81):
    b=b'\xff\xff\x06\x00'+struct.pack('<I',5+len(hist))
    for q in [67.05,0,0,67.05,0]+[q for _,q in hist]:
        b+=b'\x02\x01'+struct.pack('<2d',q,0)+bytes(3)
    if hist:
        b+=struct.pack('<dBB',price,1,len(hist))+bytes(4)
        b+=b''.join(struct.pack('<H',i-1)+b'\x01\x00\x00' for i,_ in hist)+bytes(4)
    else:
        b+=bytes(14)
    return reg(b'MEDIC_00000006',b)

def grafo(up,down):
    return b''.join(b'\xff\xff\xff\xff\x00'+struct.pack('<I',len(g))+
                    b''.join(bytes([len(c)])+c for c in g) for g in (up,down))

def base(hist=(),total=()):
    m=medic(hist);k=b'IC01';h=b'ICGMB010c'
    pre=struct.pack('<IIH',17,0,0)+b'\x00\x03\x00\x00\x04\x01\x00'+bytes(4)
    pre+=struct.pack('<IB3d',1200211,0,0,0,0)
    pre+=bytes(5)+struct.pack('<I',1)+bytes(10)+struct.pack('<I',1)
    meta=bytes(2)+b'\x23'+bytes(50)
    r=pre+b'\x01'+struct.pack('<H',len(h)-2)+h[2:]+meta+b'\x01\x0e\x00'+m.clave+bytes(4)+bytes(8)
    d={m.clave:m,k:reg(k,r,grafo((),(h,))),h:reg(h,b'',grafo((k,),()))}
    if total:
        d[b'DG_DATCERTIF']=registro([(20,v,1201030+j*100) for j,v in enumerate(total)])
    return SimpleNamespace(registros=d)


class MedicV6Test(unittest.TestCase):
    def test_historial_periodo_y_redondeo(self):
        m=leer_medic_v6(medic(((2,33.525),(3,67.05))))
        self.assertEqual(m.cantidad(1),0)
        self.assertEqual(m.importe(2),D('1368.16'))
        self.assertEqual(m.importe(3),D('2736.31'))
        self.assertEqual(m.importe(3)-m.importe(2),D('1368.15'))

    def test_cola_e_indicadores(self):
        self.assertIsNone(leer_medic_v6(medic()).precio)
        for hist in (((1,1),(3,2)),((2,1),(2,2))):
            with self.assertRaises(FormatoCYPInvalido):leer_medic_v6(medic(hist))
        m=medic(((1,1),));m.principal=m.principal[:-1]
        with self.assertRaises(FormatoCYPInvalido):leer_medic_v6(m)

    def test_asociacion_y_conciliacion(self):
        a=auditar_medic_v6(base(((2,33.525),(3,67.05)),(0,1368.16,2736.31)))
        self.assertEqual(a['referencias'][b'MEDIC_00000006'],(b'IC01',b'ICGMB010c'))
        self.assertEqual(a['periodos'][2]['importe_periodo'],D('1368.15'))
        with self.assertRaises(FormatoCYPInvalido):
            auditar_medic_v6(base(((2,33.525),(3,67.05)),(0,1368.16,2736.32)))
        a=auditar_medic_v6(base(((2,33.525),(3,67.05)),(0,1368.16,2736.32)),exigir_conciliacion=False)
        self.assertEqual(a['periodos'][2]['diferencia'],D('-.01'))

    def test_falta_referencia_o_resumen(self):
        b=base()
        del b.registros[b'ICGMB010c']
        with self.assertRaises(FormatoCYPInvalido):auditar_medic_v6(b)
        with self.assertRaises(FormatoCYPInvalido):auditar_medic_v6(base(((1,1),)))


if __name__=='__main__':unittest.main()
