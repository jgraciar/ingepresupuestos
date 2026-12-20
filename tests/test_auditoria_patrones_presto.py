# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch
from core import auditoria_patrones_presto as a


def muestra():
    key=b'PADRE'.ljust(13)+b'HIJO'.ljust(15)
    recs=[]
    for i in range(2):
        tags=(b'\1\1\0\2'+struct.pack('<d',3) if i==0 else b'')
        r=key+bytes([i+1])+tags+b'\7'+struct.pack('<d',3)
        recs.append(struct.pack('<III',len(r),i,i)+r)
    inicio=2000
    fin=inicio+sum(map(len,recs))
    idx=fin+33*3
    end=idx+32*3
    b=bytearray(end)
    struct.pack_into('<I',b,38,inicio)
    struct.pack_into('<4I',b,1618,2,inicio,fin,idx)
    struct.pack_into('<2I',b,1666,1,1)
    struct.pack_into('<I',b,1710,end)
    offsets=(inicio,inicio+len(recs[0]))
    b[inicio:fin]=b''.join(recs)
    b[fin:idx]=b''.join(key+bytes([i+1])+struct.pack('<I',p) for i,p in enumerate(offsets))+key+b'\2'+struct.pack('<I',1)
    b[idx:end]=b''.join(key+struct.pack('<I',p) for p in offsets)+key+struct.pack('<I',0)
    return bytes(b),fin,idx


class PatronesPrestoTest(unittest.TestCase):
    def test_fecha(self):
        self.assertEqual(a.fecha_pzh(b'\1\0'),date(1980,1,1))
        self.assertIsNone(a.fecha_pzh(b'\xff\xff'))
        self.assertIsNone(a.fecha_pzh(b'\0\0'))
        self.assertIsNone(a.fecha_pzh(b'\1'))
        self.assertEqual(a.fecha_moderno(b'20240229'),date(2024,2,29))
        self.assertIsNone(a.fecha_moderno(b'20230229'))
        self.assertIsNone(a.fecha_moderno(b'2024-229'))

    def test_contraste_identidad(self):
        c=SimpleNamespace(codigo=b'C',unidad=b'm',resumen=b'Cable',campos_previos=((2,b'\x08'),(8,b'\1\0')))
        with patch.object(a,'auditar_conceptos_economicos_pzh',return_value=[c]):
            cab=b'~V|RIB|FIEBDC-3/2020|||ANSI|\n'
            fila=b'~C|C#\\ALIAS|m|Cable|2|010180|3|\n'
            r=a.auditar_conceptos(bytes(4),cab+fila)
            self.assertEqual(r['fechas_codigo_y_textos'],{'coincide':1})
            self.assertEqual(r['clase_naturaleza'],{'8/3':1})
            self.assertFalse(r['importacion_autorizada'])
            r=a.auditar_conceptos(bytes(4),cab+fila+fila)
            self.assertEqual(r['identidades'],{'ambiguo':1})
            r=a.auditar_conceptos(bytes(4),cab+fila.replace(b'Cable',b'Otro'))
            self.assertEqual(r['identidades'],{'solo_codigo':1})
            self.assertEqual(r['fechas_codigo_y_textos'],{})

    def test_bc3_resumen_multilinea(self):
        c=SimpleNamespace(codigo=b'C',unidad=b'm',resumen=b'Cable\nblindado',
                          campos_previos=((2,b'\x08'),(8,b'\1\0')))
        with patch.object(a,'auditar_conceptos_economicos_pzh',return_value=[c]):
            cab=b'~V|RIB|FIEBDC-3/2020|||ANSI|\r\n'
            fila=b'~C|C|m|Cable\nblindado|2|010180|3|\r\n'
            r=a.auditar_conceptos(bytes(4),cab+fila)
            self.assertEqual(r['fechas_codigo_y_textos'],{'coincide':1})

    def test_fases_no_sumar(self):
        b,_,_=muestra()
        xs=a.leer_tabla_fases_pzh(b)
        self.assertEqual([x.fase for x in xs],[1,2])
        self.assertEqual([x.seleccionado for x in xs],[False,True])
        self.assertEqual([dict(x.campos)[7] for x in xs],[Decimal(3),Decimal(3)])
        r=SimpleNamespace(relacion=SimpleNamespace(padre=b'PADRE',hijo=b'HIJO',campos={14:Decimal(3)}))
        with patch.object(a,'auditar_relaciones_pzh',return_value=[r]):
            audit=a.auditar_fases_pzh(b)
            self.assertEqual(audit['contraste']['7_vs_14_igual'],2)
            self.assertEqual(audit['parejas_con_campo7_variable'],0)
            self.assertFalse(audit['importacion_autorizada'])

    def test_indices_corruptos(self):
        b,fin,idx=muestra()
        for pos in (fin+28,fin+29,fin+66+29,idx+28,idx+64+28):
            r=bytearray(b);r[pos]^=0x40
            with self.subTest(pos=pos),self.assertRaises(ValueError):
                a.leer_tabla_fases_pzh(bytes(r))
        with self.assertRaises(ValueError):
            a.leer_tabla_fases_pzh(b[:-1])


if __name__=='__main__':
    unittest.main()
