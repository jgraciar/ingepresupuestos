# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.auditoria_obra_nativa import auditar_estado_nativo
from core.estructuras_alternativas_ic17 import contrastar_estructuras_alternativas_ic17
from core.contraste_presupuesto_ic17 import contrastar_presupuesto_ic17
from test_contraste_certificacion_v17 import texto,cabecera
from test_economia_nativa_v24 import datos


def rel(codigo,t,q=(1,1,1,0)):
    f=bytearray(53);f[2]=t;struct.pack_into('<4d',f,6,*q)
    return b'\1'+texto(codigo)+f+b'\0'+bytes(4 if t==0x21 else 2)


def cap(t,p,rs):
    h=bytearray(52);struct.pack_into('<3d',h,5,*p);struct.pack_into('<I',h,48,len(rs))
    return cabecera(t)+h+b''.join(rs)+bytes(8)


def part(p):
    return cabecera(0)+bytes(5)+struct.pack('<3d',*p)+bytes(23)


def muestra(vacio=False):
    e=bytearray(datos(729));struct.pack_into('<3d',e,43,0,10,20)
    # Primero: 2 * 5 = 10. Segundo: 3 * (10 * 1.10) = 33.
    # Tercero: 4 * (3 * 1.20) = 14.40.
    p=(10,33,14.4);rr=[rel(b'A',0x21,(1,2,3,4))]
    if vacio:p=(10,53,14.4)
    r={b'DG_DATOSBDARQ':bytes(e),b'IC\x01':cap(7,p,[rel(b'01',0x2b)]),
       b'IC01':cap(3,p,rr+([rel(b'02',0x29)] if vacio else [])),
       b'ICA':part((5,10,3))}
    if vacio:r[b'IC02']=cap(3,(0,20,0),[])
    return r


class TestEstructurasAlternativas(unittest.TestCase):
    def test_cantidades_independientes_y_ci(self):
        r=muestra();x=contrastar_estructuras_alternativas_ic17(r,presupuesto=contrastar_presupuesto_ic17(r))
        self.assertEqual(x['estados_recursivos'],('coincide_con_coste_candidato',)*2)
        self.assertEqual(x['totales'][0]['recursivo_con_coste_candidato'],D(33))
        self.assertEqual(x['totales'][1]['recursivo_con_coste_candidato'],D('14.40'))
        self.assertEqual(x['filas'][0]['cuarto_valor_almacenado'],D(4))
        self.assertFalse(x['importacion_autorizada'])

    def test_capitulo_vacio_y_arrastre_local(self):
        r=muestra(True);x=contrastar_estructuras_alternativas_ic17(r,presupuesto=contrastar_presupuesto_ic17(r))
        self.assertEqual(x['capitulos'][b'IC02'][0]['categoria'],'importe_en_capitulo_vacio')
        for k in (b'IC01',b'IC\x01'):
            self.assertEqual(x['capitulos'][k][0]['categoria'],'conciliado_solo_local')
            self.assertEqual(x['capitulos'][k][0]['diferencias'][1],D(20))
        self.assertEqual(x['estados_recursivos'][0],'diferencia')

    def test_integrado_en_el_estado(self):
        x=auditar_estado_nativo({k:(v,b'') for k,v in muestra().items()},decimales=3)
        self.assertEqual(x['estructuras_alternativas_ic17']['estado'],'leido')
        self.assertEqual(x['presupuesto']['estado'],'indeterminado_ambos')

    def test_un_mismo_candidato_en_toda_la_obra(self):
        r=muestra()
        r[b'IC\x01']=cap(7,(20,63,28.8),[rel(b'01',0x2b),rel(b'02',0x2b)])
        r[b'IC02']=cap(3,(10,30,14.4),[rel(b'B',0x21,(1,2,3,4))])
        r[b'ICB']=part((5,10,3))
        x=contrastar_estructuras_alternativas_ic17(r,presupuesto=contrastar_presupuesto_ic17(r))
        self.assertEqual(x['capitulos'][b'IC01'][0]['estado_recursivo'],'coincide_con_coste_candidato')
        self.assertEqual(x['capitulos'][b'IC02'][0]['estado_recursivo'],'coincide_directo')
        self.assertEqual(x['estados_recursivos'][0],'diferencia')
