# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.contraste_presupuesto_ic17 import contrastar_presupuesto_ic17
from core.contraste_certificacion_v17 import leer_capitulo_v17
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.auditoria_obra_nativa import auditar_estado_nativo
from test_contraste_certificacion_v17 import texto,cabecera
from test_economia_nativa_v24 import datos


def relacion(codigo, tipo, cantidad, ref=None):
    f=bytearray(53);f[2]=tipo
    struct.pack_into('<3d',f,6,1,cantidad,cantidad)
    ext=4 if ref is None and tipo in (0x21,0x22,0x23) else 2
    return (b'\1'+texto(codigo)+f+
            (b'\1'+texto(ref)+bytes(2) if ref else b'\0')+bytes(ext))


def cap(tipo, precio, rs):
    h=bytearray(52);struct.pack_into('<3d',h,5,precio,20,30)
    struct.pack_into('<I',h,48,len(rs))
    return cabecera(tipo)+h+b''.join(rs)+bytes(8)


def partida(precio):
    return cabecera(2)+bytes(5)+struct.pack('<3d',precio,3.456,0)


def muestra(q=3, precio=10.05, ci=10, importe=33.18):
    eco=bytearray(datos(729));struct.pack_into('<d',eco,43,ci)
    r={b'DG_DATOSBDARQ':bytes(eco),
       b'IC\x01':cap(7,importe,[relacion(b'01',0x2b,1)]),
       b'IC01':cap(3,importe,[relacion(b'PART',0x21,q)]),
       b'ICPART':partida(precio)}
    return r


def bc3(importe=33.18,q=3,precio=10.05,ci=10):
    return {'raiz':'RAIZ','capitulos':{'RAIZ','01'},
            'conceptos':{'RAIZ':{'precio':importe},'01':{'precio':importe},'PART':{'precio':precio}},
            'descomp':{'RAIZ':[('01',1,1,[])],'01':[('PART',1,q,[])]},
            'k_origen':{k:{'valor':v} for k,v in [('ci',ci),('gg',35),('bi',7),('iva',20)]}}


class TestPresupuestoIC17(unittest.TestCase):
    def test_redondeo_unitario_antes_del_importe(self):
        x=contrastar_presupuesto_ic17(muestra(),bc3=bc3())
        self.assertEqual(x['estado'],'coincide_con_coste_candidato')
        self.assertEqual(x['total_directo'],D('30.15'))
        self.assertEqual(x['filas'][0]['precio_con_coste_candidato'],D('11.06'))
        self.assertEqual(x['total_con_coste_candidato'],D('33.18'))
        self.assertEqual(x['contraste_bc3']['diferencias_estructura_y_precios'],())
        self.assertFalse(x['importacion_autorizada'])
    def test_cero_no_prueba_porcentaje_inactivo(self):
        x=contrastar_presupuesto_ic17(muestra(q=0,importe=0),bc3=bc3(importe=0,q=0,ci=0))
        self.assertEqual(x['estado'],'indeterminado_ambos')
        self.assertEqual(x['contraste_bc3']['configuracion']['porcentajes']['ci']['estado'],'diferencia')
        self.assertEqual(x['configuracion'].porcentajes_costes[0],D(10))
    def test_oferta_aditiva_sin_afirmar_aplicacion(self):
        r=muestra(q=1,precio=8978.20,ci=0,importe=8978.20)
        a=contrastar_presupuesto_ic17(r)['escenario_oferta_sin_verificar_aplicacion']
        self.assertEqual(a['gg'],D('3142.37'))
        self.assertEqual(a['bi'],D('628.47'))
        self.assertEqual(a['sin_impuesto'],D('12749.04'))
    def test_diferencias_encuentra_capitulo_y_precio(self):
        r=muestra();b=bc3(precio=12);b['capitulos'].add('OTRO')
        r[b'IC01']=cap(3,33.17,[relacion(b'PART',0x21,3)])
        x=contrastar_presupuesto_ic17(r,bc3=b)
        self.assertEqual(x['estado'],'diferencia')
        self.assertEqual({y[1] for y in x['contraste_bc3']['diferencias_estructura_y_precios']},
                         {'precio','conjunto_capitulos'})
    def test_capitulos_vacios_y_variante_22(self):
        r=muestra(q=0,importe=0)
        r[b'IC\x01']=cap(7,0,[relacion(b'01',0x29,1),relacion(b'02',0x2b,1)])
        r[b'IC01']=cap(3,0,[relacion(b'PART',0x22,0)])
        r[b'IC02']=cap(3,0,[])
        x=contrastar_presupuesto_ic17(r)
        self.assertEqual(len(x['capitulos']),3)
        self.assertEqual(x['estado'],'indeterminado_ambos')
    def test_ausencia_ciclo_y_medicion_sin_vinculo(self):
        for clave,valor in ((b'IC02',cap(3,0,[])),(b'IC01',cap(3,0,[relacion(b'01',0x29,1)])),
                            (b'MEDIC_00000008',b'')):
            r=muestra();r[clave]=valor
            with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_ic17(r)
        r=muestra();del r[b'ICPART']
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_ic17(r)
    def test_variantes_solo_presupuesto(self):
        r=muestra()
        with self.assertRaises(VarianteNoContrastada):leer_capitulo_v17(r[b'IC01'])
        self.assertEqual(len(leer_capitulo_v17(r[b'IC01'],variantes_presupuesto=True).relaciones),1)
        r[b'IC01']=r[b'IC01'][:-1]
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_ic17(r)
    def test_integrado_sin_persistencia(self):
        r=muestra()
        x=auditar_estado_nativo({k:(v,b'') for k,v in r.items()},decimales=3)
        self.assertEqual(x['presupuesto']['estado'],'coincide_con_coste_candidato')
        self.assertFalse(x['importacion_autorizada'])
        r[b'IC01']=b''
        x=auditar_estado_nativo({k:(v,b'') for k,v in r.items()},decimales=3)
        self.assertEqual(x['presupuesto']['estado'],'pendiente')
        self.assertEqual(x['economia']['estado'],'leida')

    def test_residuo_binario_y_subcentimo_real(self):
        r=muestra(q=1,precio=50.410000000000004,ci=0,importe=50.41)
        x=contrastar_presupuesto_ic17(r)
        self.assertEqual(x['filas'][0]['precios_originales'][0],D('50.410000000000004'))
        self.assertEqual(x['filas'][0]['precio_directo'],D('50.41'))
        r=muestra(q=1,precio=403.583,importe=403.58)
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_ic17(r)
        r=muestra(q=0,precio=403.583,importe=0)
        x=contrastar_presupuesto_ic17(r)
        self.assertEqual(x['filas'][0]['precio_directo'],D('403.583'))
        self.assertIsNone(x['filas'][0]['precio_con_coste_candidato'])
        self.assertEqual(x['total_declarado'],D(0))

    def test_variante_23_sin_medicion(self):
        r=muestra(q=0,importe=0)
        r[b'IC01']=cap(3,0,[relacion(b'PART',0x23,0)])
        self.assertEqual(contrastar_presupuesto_ic17(r)['estado'],'indeterminado_ambos')
