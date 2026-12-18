# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from unittest.mock import patch
from decimal import Decimal
from core.certificacion_moderna_f10 import (
    _campos, _registros, leer_fechas_f10, leer_relaciones_fase_f10)


def tabla(payload, keys):
    registro=struct.pack('<4I',len(payload),0,0,0)+payload
    d=bytearray(registro); offsets=[]
    for clave in keys:
        offsets.append(len(d))
        d.extend(clave+bytes(8))
    return bytes(d),(len(keys),0,len(d),1,tuple(offsets))


class CertificacionModernaTest(unittest.TestCase):
    def test_fecha_numerada(self):
        num=b'\x01\0';clase=b'\x05';fecha=b'20110131'
        payload=b'\x01'+fecha+b'\x02'+num+b'\x03'+clase+b'\x06Certificacion\0\x08\x01'+struct.pack('<d',4683.65)+b'\0'
        b,t=tabla(payload,(fecha,num,clase))
        with patch('core.certificacion_moderna_f10._tablas',return_value={3:t}):
            f=leer_fechas_f10(b)[0]
        self.assertEqual((f.fecha,f.numero,f.clase),(fecha,1,5))
        self.assertEqual(dict(f.campos)[8,1],Decimal('4683.65'))

    def test_relacion_por_fase(self):
        ab=b'A'.ljust(18,b' ')+b'U'.ljust(18,b' ')
        fc=b'\x01\0\x02'
        payload=b'\x01A\0\x02U\0\x03'+fc[:2]+b'\x04'+fc[2:]+b'\x06\x01'+struct.pack('<d',26.1)+b'\0'
        b,t=tabla(payload,(ab+fc,ab,fc))
        with patch('core.certificacion_moderna_f10._tablas',return_value={8:t}):
            r=leer_relaciones_fase_f10(b)[0]
            self.assertEqual((r.padre,r.hijo,r.fase,r.clase),(b'A',b'U',1,2))
            self.assertEqual(dict(r.campos)[6,1],Decimal('26.1'))
            with self.assertRaises(ValueError):leer_relaciones_fase_f10(b[:-1])

    def test_rechaza_corrupcion(self):
        for b in (b'\x08\x01'+struct.pack('<d',float('nan'))+b'\0',b'\x08\x01',b'\0X'):
            with self.subTest(b=b),self.assertRaises(ValueError):
                _campos(b,0,{8:9},(),(8,),(8,))
        b,t=tabla(b'\0',(b'12345678',b'\0\0',b'\1'))
        c=bytearray(b);c[-1]=1
        with self.assertRaises(ValueError):list(_registros(bytes(c),t,(16,10,9)))

    def test_fecha_con_campo_adicional_opaco(self):
        num=b'\x01\0';clase=b'\x05';fecha=b'20110131'
        valor=struct.pack('<d',7.4)
        payload=b'\x01'+fecha+b'\x02'+num+b'\x03'+clase+b'\x0c\x01'+valor+b'\0'
        b,t=tabla(payload,(fecha,num,clase))
        with patch('core.certificacion_moderna_f10._tablas',return_value={3:t}):
            with self.assertRaises(ValueError):leer_fechas_f10(b)
            f=leer_fechas_f10(b,ampliar_f10=True)[0]
            self.assertEqual(dict(f.campos)[12,1],valor)


if __name__=='__main__':unittest.main()
