# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.lector_cyp import FormatoCYPInvalido
from core.relaciones_pzh import auditar_relaciones_pzh, leer_relaciones_pzh
from core.mediciones_pzh import MedicionPZH, MedicionPZHAuditada, auditar_mediciones_pzh, leer_mediciones_pzh
from core.auditoria_pzh_ampliada import contrastar_grupos_medicion
from core.contraste_factor_pzh import contrastar_factores_y_cantidades


def relacion(campos, hijo=b'U'):
    cab=bytearray(600);pa=b'CAP'.ljust(13,b' ');hi=hijo.ljust(15,b' ');key=pa+hi
    r=key+campos;fila=struct.pack('<4I',len(r),0,0,0)+r
    ptr=struct.pack('<I',len(cab));i1=pa+ptr;i2=hi[:13]+ptr;i3=key+ptr
    fin=len(cab)+len(fila)
    struct.pack_into('<5I',cab,122,1,len(cab),fin,fin+len(i1),fin+len(i1+i2))
    struct.pack_into('<I',cab,214,fin+len(i1+i2+i3))
    return bytes(cab)+fila+i1+i2+i3


def medicion(campos):
    cab=bytearray(600);key=b'CAP'.ljust(13,b' ')+b'U'.ljust(15,b' ')
    r=b'\0'+key+b'\x01'+campos;fila=struct.pack('<III',len(r),0,0)+r
    fin=len(cab)+len(fila);ptr=struct.pack('<I',len(cab));i1=key+ptr;i2=key+b'\x01'+ptr
    struct.pack_into('<4I',cab,386,1,len(cab),fin,fin+len(i1))
    struct.pack_into('<I',cab,478,fin+len(i1+i2))
    return bytes(cab)+fila+i1+i2


def num(tag,v):return bytes([tag])+struct.pack('<d',v)
def ref(pa,hi):return b'='+pa.ljust(13,b' ')+hi


class LecturaTest(unittest.TestCase):
    def test_factor_y_marcas_solo_auditoria(self):
        datos=relacion(b'\x08\x01\x00'+num(13,1.015)+num(14,2)+b'\x15\x04')
        a,=auditar_relaciones_pzh(datos)
        self.assertEqual(a.relacion.campos[13],D('1.015'))
        self.assertEqual(a.relacion.cantidad_presupuesto,D(2))
        self.assertEqual(a.campos_opacos,((8,b'\x01\x00'),(21,b'\x04')))
        with self.assertRaises(FormatoCYPInvalido):leer_relaciones_pzh(datos)
        for campos in (b'\x08\x01\x00\x08\x01\x00',b'\x08\x02\x00',b'\x15\x04\x00',num(13,float('nan'))):
            with self.assertRaises(FormatoCYPInvalido):auditar_relaciones_pzh(relacion(campos))

    def test_indice_hijo_truncado_conserva_identidad(self):
        datos=relacion(num(14,1),b'ABCDEFGHIJKLM 0')
        a,=auditar_relaciones_pzh(datos)
        self.assertEqual(a.relacion.hijo,b'ABCDEFGHIJKLM 0')
        with self.assertRaises(FormatoCYPInvalido):leer_relaciones_pzh(datos)
        with self.assertRaises(FormatoCYPInvalido):auditar_relaciones_pzh(datos[:-1])

    def test_referencia_medicion_solo_auditoria(self):
        expresion=ref(b'ORIGEN',b'X')
        datos=medicion(b'\x05'+expresion+b'\0'+num(12,2))
        a,=auditar_mediciones_pzh(datos)
        self.assertEqual(a.referencia_bruta,expresion)
        self.assertEqual(a.referencia,(b'ORIGEN',b'X'))
        self.assertEqual(a.medicion.parcial,D(2)) # factor, no cantidad final
        with self.assertRaises(FormatoCYPInvalido):leer_mediciones_pzh(datos)
        with self.assertRaises(FormatoCYPInvalido):auditar_mediciones_pzh(medicion(b'\x05+abc\0'))


class ReferenciasTest(unittest.TestCase):
    def calcular(self,definiciones):
        ms=[];rs=[];ids={b'CAP'}
        for i,(h,q,m,origen) in enumerate(definiciones):
            ids.add(h);rs.append(N(padre=b'CAP',hijo=h,cantidad_presupuesto=D(q)))
            ms.append(MedicionPZHAuditada(MedicionPZH(b'CAP',h,i,b'',D(m),None,None,None),0,
                ref(b'CAP',origen) if origen else None))
        return {x.hijo:x for x in contrastar_grupos_medicion(ms,rs,[N(codigo=k) for k in ids],decimales=2)}

    def test_encadenada_y_deduccion(self):
        r=self.calcular([(b'A','115.8','115.8',None),(b'B','1737','15',b'A'),(b'C','-1737','-1',b'B')])
        self.assertEqual(r[b'C'].suma_parciales_redondeados,D('-1737'))
        self.assertTrue(all(x.estado=='conciliado_a_precision' for x in r.values()))

    def test_ciclo_faltante_y_origen_no_conciliado(self):
        for defs in ([(b'A','1','1',b'B'),(b'B','1','1',b'A')],
                     [(b'A','1','1',b'Z')],
                     [(b'A','2','3',None),(b'B','2','1',b'A')]):
            r=self.calcular(defs)
            self.assertTrue(any(x.estado=='referencia_no_conciliada' for x in r.values()))

    def test_redondeo_al_final_diferenciado(self):
        ms=[MedicionPZHAuditada(MedicionPZH(b'CAP',b'A',i,b'',D('1.004'),None,None,None),0) for i in range(2)]
        rs=[N(padre=b'CAP',hijo=b'A',cantidad_presupuesto=D('2.01'))]
        r,=contrastar_grupos_medicion(ms,rs,[N(codigo=b'CAP'),N(codigo=b'A')],decimales=2)
        self.assertEqual(r.estado,'conciliado_redondeo_al_final')
        self.assertEqual(r.suma_parciales_redondeados,D(2))


class FactorTest(unittest.TestCase):
    def datos(self):
        cs=[N(codigo=k,precio=D(p),unidad=u) for k,p,u in
            ((b'P','10',b'u'),(b'A','20',b'h'),(b'%X','1.5',b'%'),(b'B','30',b'u'))]
        rs=[N(padre=b'P',hijo=k,campos=f,cantidad_presupuesto=D(q)) for k,f,q in
            ((b'A',{13:D('1.015')},'0.2'),(b'%X',{},'0.0406'),(b'B',{},'0.0875'))]
        bc=b'~V|\n~D|P|A\\1.015\\0.2\\%X\\1\\0.015\\B\\1\\0.088\\|\n'
        return cs,rs,bc

    def test_factor_porcentaje_y_cantidad_redondeada(self):
        cs,rs,bc=self.datos()
        r=contrastar_factores_y_cantidades(cs,rs,bc,decimales_cantidad_bc3=3)
        self.assertEqual(r['estados'],{'conciliado':1,'porcentaje_base_precedente_conciliada':1,'cantidad_redondeada_bc3':1})
        self.assertEqual(r['relaciones'][1].base_porcentual,D('4.06'))
        self.assertFalse(r['importacion_autorizada'])

    def test_base_no_confirmada_si_factor_incorrecto(self):
        cs,rs,bc=self.datos();bc=bc.replace(b'1.015',b'1')
        r=contrastar_factores_y_cantidades(cs,rs,bc)
        self.assertEqual(r['estados'],{'discrepancia':2,'porcentaje_no_conciliado':1})

    def test_no_asume_precision_ni_grupo_parcial(self):
        cs,rs,bc=self.datos()
        self.assertEqual(contrastar_factores_y_cantidades(cs,rs,bc)['estados']['discrepancia'],1)
        self.assertEqual(contrastar_factores_y_cantidades(cs,rs[:-1],bc)['estados'],{'grupo_no_conciliado':2})


if __name__=='__main__':unittest.main()
