# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.contraste_precios_pzh import contrastar_precios_pzh
from core.importes_certificados_pzh import leer_conceptos_economicos_pzh,leer_precios_pzh
from core.mediciones_pzh import leer_mediciones_pzh,leer_certificaciones_pzh
from core.lector_cyp import FormatoCYPInvalido


def muestra(*filas, cabecera=600):
    cab=bytearray(cabecera);rs=[];idx=[];p=len(cab)
    for i,(k,campos) in enumerate(filas):
        k=k.ljust(13,b' ');r=k+campos;reg=struct.pack('<II',len(r),i)+r
        rs.append(reg);idx.append(k+struct.pack('<I',p));p+=len(reg)
    struct.pack_into('<IIII',cab,34,len(filas),len(cab),p,0)
    struct.pack_into('<I',cab,126,p+17*len(filas))
    return bytes(cab)+b''.join(rs+idx)


class ContrastePreciosPZHTest(unittest.TestCase):
    def test_precio_y_colision_preservados(self):
        k=b'1234567890123'
        d=muestra((k,b'\x03A\0\x05ud\0\x06Uno\0\x09'+struct.pack('<d',3.5)),
                  (k,b'\x05ud\0\x06Dos\0\x1a'+struct.pack('<d',1)+b'\x3d\x02'))
        a,b=leer_conceptos_economicos_pzh(d)
        self.assertEqual((a.precio,b.precio),(D('3.5'),None))
        self.assertEqual(dict(a.campos_previos)[3],b'A')
        self.assertEqual(dict(b.campos_previos)[26],struct.pack('<d',1))
        with self.assertRaises(FormatoCYPInvalido):leer_precios_pzh(d)
        bc=b'~V|origen|\n~C|12345678901231|ud|Uno|3.5|\n~C|12345678901232|ud|Dos|0|\n'
        r=contrastar_precios_pzh(d,bc)
        self.assertEqual([x.estado for x in r.conceptos],['conciliado','ausente_frente_a_cero'])
        self.assertFalse(r.importacion_autorizada)
        self.assertEqual([x.codigo_bc3 for x in r.conceptos],[k+b'1',k+b'2'])
        r=contrastar_precios_pzh(d,bc.replace(b'3.5',b'3.6'))
        self.assertEqual(r.conceptos[0].estado,'discrepancia')
        r=contrastar_precios_pzh(d,bc.replace(b'|ud|Dos|',b'|m|Dos|'))
        self.assertEqual(r.conceptos[1].estado,'identidad_no_conciliada')
        with self.assertRaises(FormatoCYPInvalido):contrastar_precios_pzh(d,bc+bc.splitlines()[1]+b'\n')

    def test_descriptor_ausente_y_validacion_indice(self):
        d=muestra((b'U',b'\x06Uno\0'))
        self.assertEqual(leer_certificaciones_pzh(d),())
        with self.assertRaises(FormatoCYPInvalido):leer_certificaciones_pzh(d[:-1]+b'\xff')
        with self.assertRaises(FormatoCYPInvalido):leer_certificaciones_pzh(bytes(600))
        with self.assertRaises(FormatoCYPInvalido):leer_conceptos_economicos_pzh(muestra((b'U',b'\x3d\x03')))

    def test_medicion_con_directorio_extendido(self):
        d=bytearray(muestra((b'U',b'\x06Uno\0'),cabecera=1800))
        p=len(d);k=b'A'.ljust(13,b' ')+b'U'.ljust(15,b' ')
        r=b'\x00'+k+b'\x01\x0c'+struct.pack('<d',2)
        reg=struct.pack('<III',len(r),0,0)+r
        f=p+len(reg);s=f+32;end=s+33
        struct.pack_into('<IIII',d,386,1,p,f,s)
        d.extend(reg+k+struct.pack('<I',p)+k+b'\x01'+struct.pack('<I',p)+bytes(12))
        struct.pack_into('<IIII',d,1618,1,end,end+4,end+8)
        self.assertEqual(leer_mediciones_pzh(bytes(d))[0].parcial,D(2))
        struct.pack_into('<I',d,1622,end+1)
        with self.assertRaises(FormatoCYPInvalido):leer_mediciones_pzh(bytes(d))

    def test_orden_y_ausencias_no_se_equivalen(self):
        from types import SimpleNamespace as N
        from unittest.mock import patch
        from core.contraste_precios_pzh import auditar_relaciones_economicas_pzh
        d=muestra((b'C',b'\x06Cap\0'),(b'U',b'\x06Uno\0'),(b'V',b'\x06Dos\0'))
        bc=b'~V|origen|\n~C|C#||Cap|0|\n~C|U||Uno|0|\n~C|V||Dos|0|\n~D|C|V\\1\\1\\U\\1\\0\\|\n'
        rs=[N(identificador=0,padre=b'C',hijo=b'U',orden=0,cantidad_presupuesto=None),
            N(identificador=1,padre=b'C',hijo=b'V',orden=1,cantidad_presupuesto=None)]
        with patch('core.contraste_precios_pzh.leer_relaciones_pzh',return_value=rs),              patch('core.contraste_precios_pzh.contrastar_relaciones_pzh',return_value=N(relaciones=())):
            r=auditar_relaciones_economicas_pzh(d,bc)
            self.assertEqual(r['estados'],{'ausente_frente_a_cero':1,'discrepancia':1})
            self.assertEqual(r['grupos_orden_distinto'],(b'C',))
            self.assertEqual(r['discrepancias'][0][-2:],(None,D(1)))
            self.assertFalse(r['importacion_autorizada'])


if __name__=='__main__':unittest.main()
