# SPDX-License-Identifier: GPL-3.0-or-later
import sqlite3
import struct
import unittest
from types import SimpleNamespace
from decimal import Decimal as D
from core.auditoria_obra_nativa import auditar_estado_nativo
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.persistencia_nativa_ic import archivar_estado_nativo
from core.proyeccion_presupuesto_nativo_ic import (
    proyectar_presupuesto_nativo, proyectar_presupuesto_archivado, _MONEDAS_EUR,
    contrastar_motor_edicion,
)
from test_descompuestos_obra_ic import registros, compuesto, recurso, linea, externo
from test_contraste_presupuesto_ic17 import cap, relacion


def muestra(*,q=1,importe=2.06,ci=0,moneda=_MONEDAS_EUR[0],**kw):
    r=registros(**kw)
    r[b'IC\x01']=cap(7,importe,[relacion(b'01',0x2b,1)])
    r[b'IC01']=cap(3,importe,[relacion(b'PART',0x21,q)])
    e=bytearray(r[b'DG_DATOSBDARQ']);struct.pack_into('<d',e,43,ci)
    r[b'DG_DATOSBDARQ']=bytes(e)
    if moneda is not None:r[b'DG_MONEDA']=moneda
    return {k:(v,b'') for k,v in r.items()}


def p(r,**kw):
    return proyectar_presupuesto_nativo(r,auditar_estado_nativo(r,decimales=3),**kw)


class TestProyeccionPresupuestoNativoIC(unittest.TestCase):
    def test_presupuesto_monedas_orden_y_acu(self):
        for m in _MONEDAS_EUR:
            with self.subTest(m=m):
                x=p(muestra(moneda=m))
                self.assertEqual(x['estado'],'proyeccion_conciliada')
                self.assertEqual(x['moneda']['iso'],'EUR')
                self.assertEqual(x['moneda']['aplicacion'],'Euros')
                self.assertEqual(x['total_declarado'],D('2.06'))
                self.assertEqual(x['total_recalculado'],D('2.06'))
                self.assertEqual([f['item'] for f in x['partidas']],['01','01.01'])
                self.assertEqual(x['partidas'][0]['importe'],D('2.06'))
                a=x['acus'][b'ICPART']
                self.assertEqual([f['parcial'] for f in a['items']],[D('1.01'),D('1.01'),D('.04')])
                self.assertEqual(a['items'][-1]['cantidad'],D(2))
                self.assertEqual(a['items'][-1]['unidad'],'%prev')
                self.assertEqual(a['items'][-1]['base_porcentaje'],D('2.02'))
                self.assertEqual(a['complementos'],(b'ICopA',))
                self.assertTrue(x['recursos'][b'ICopA']['complemento_no_economico'])
                self.assertFalse(x['importacion_autorizada'])

    def test_moneda_ausente_o_no_identificada(self):
        for m in (None,b'GBP',b'\1\1\3\0EUR\0'):
            x=p(muestra(moneda=m))
            self.assertEqual(x['estado'],'proyeccion_con_bloqueos')
            self.assertIsNone(x['moneda']['iso'])
            self.assertEqual(x['problemas'][0]['clase'],'moneda_no_identificada')

    def test_precision_metrado_y_parcial(self):
        r=muestra(q=1.234,importe=2.54)
        x=p(r)
        self.assertEqual(x['partidas'][-1]['metrado'],D('1.234'))
        self.assertEqual(x['total_edicion'],D('2.53'))
        self.assertEqual({z['clase'] for z in x['problemas']},
                         {'precision_metrado','importe_partida_distinto'})
        y=p(r,decimales_metrado=3)
        self.assertEqual(y['estado'],'proyeccion_conciliada')
        self.assertEqual(y['total_recalculado'],D('2.54'))

    def test_coste_candidato_conciliado(self):
        x=p(muestra(ci=10,importe=2.27))
        self.assertEqual(x['escenario'],'con_coste_candidato')
        f=x['partidas'][-1]
        self.assertEqual(f['precio_directo'],D('2.06'))
        self.assertEqual(f['precio_unitario'],D('2.27'))
        self.assertEqual(f['coste_candidato_importe_unitario'],D('.21'))
        self.assertEqual(x['total_recalculado'],D('2.27'))
        self.assertEqual(x['problemas'],())

    def test_coste_ambiguo_no_infiere_pu(self):
        x=p(muestra(q=0,importe=0,ci=10))
        self.assertEqual(x['estado'],'proyeccion_con_bloqueos')
        self.assertEqual(x['problemas'][0]['clase'],'escenario_pu_ambiguo')
        self.assertEqual(x['partidas'][-1]['precio_candidato'],D('2.27'))

    def test_recurso_tipo_desconocido_no_se_convierte_en_material(self):
        r=muestra()
        r[b'ICR2']=(recurso(0,(2.01,0,0)),b'')
        x=p(r)
        self.assertIsNone(x['recursos'][b'ICR2']['tipo'])
        self.assertIn('tipo_recurso_sin_equivalencia',{z['clase'] for z in x['problemas']})

    def test_ocurrencias_repetidas_capitulo_vacio(self):
        r=muestra(importe=6.18)
        r[b'IC01']=(cap(3,6.18,[relacion(b'PART',0x21,1),relacion(b'PART',0x21,2)]),b'')
        r[b'IC\x01']=(cap(7,6.18,[relacion(b'01',0x2b,1),relacion(b'02',0x29,1)]),b'')
        r[b'IC02']=(cap(3,0,[]),b'')
        x=p(r)
        self.assertEqual(x['ocurrencias'][b'ICPART'],('01.01','01.02'))
        self.assertEqual(x['partidas'][-1]['item'],'02')
        self.assertEqual(x['partidas'][-1]['importe'],0)

    def test_auxiliar_anidado(self):
        r=muestra(importe=2.08)
        r[b'ICPART']=(compuesto(p=(2.08,0,0),base=2.04,hijo=b'AUX'),b'')
        r[b'ICAUX']=(compuesto(),b'')
        x=p(r)
        self.assertEqual(x['acus'][b'ICPART']['items'][0]['subanalisis'],b'ICAUX')
        self.assertEqual(x['acus'][b'ICPART']['items'][0]['parcial'],D('1.03'))
        self.assertEqual(x['acus'][b'ICAUX']['precio_directo'],D('2.06'))
        self.assertEqual(x['total_recalculado'],D('2.08'))
        self.assertEqual(x['problemas'],())

    def test_proyeccion_desde_archivo_no_escribe_proyectos(self):
        with sqlite3.connect(':memory:') as c:
            c.execute('PRAGMA foreign_keys=ON')
            c.execute('CREATE TABLE proyectos(id INTEGER PRIMARY KEY)')
            c.execute('INSERT INTO proyectos VALUES(7)')
            i=archivar_estado_nativo(c,muestra(),origen='prueba',decimales=3)
            x=proyectar_presupuesto_archivado(c,i)
            self.assertEqual(x['instantanea_id'],i)
            self.assertEqual(x['estado'],'proyeccion_conciliada')
            self.assertEqual(c.execute('SELECT * FROM proyectos').fetchall(),[(7,)])
            with self.assertRaises(VarianteNoContrastada):
                proyectar_presupuesto_archivado(c,i+1)

    def test_precision_invalida_y_monto_distinto(self):
        with self.assertRaises(VarianteNoContrastada):p(muestra(),decimales_metrado=7)
        with self.assertRaises(VarianteNoContrastada):p(muestra(),decimales_acu={'MO':4})
        x=p(muestra(),decimales_monto=3)
        self.assertIn('precision_monetaria_distinta',{z['clase'] for z in x['problemas']})

    def test_motor_detecta_diferencias_y_configuracion_distinta(self):
        x=p(muestra())
        motor=SimpleNamespace(get_decimales_metrado=lambda:2,get_decimales_ppto=lambda:2,
                    get_decimales_cant_acu=lambda t:4,_pu_desde_items=lambda items:2.06,
                    parcial_wysiwyg=lambda m,pu:2.06)
        self.assertEqual(contrastar_motor_edicion(x,motor)['estado'],'conciliado')
        motor.parcial_wysiwyg=lambda m,pu:2.05
        y=contrastar_motor_edicion(x,motor)
        self.assertEqual(y['estado'],'diferencia')
        self.assertEqual({z['clase'] for z in y['problemas']},
                        {'motor_importe_partida','motor_total_presupuesto'})
        motor.get_decimales_ppto=lambda:3
        with self.assertRaises(VarianteNoContrastada):contrastar_motor_edicion(x,motor)

    def test_motor_no_sustituye_tipo_ausente(self):
        r=muestra();r[b'ICR2']=(recurso(0,(2.01,0,0)),b'')
        def no_calcular(*a):self.fail('No debe calcular con un tipo inventado.')
        motor=SimpleNamespace(get_decimales_metrado=lambda:2,get_decimales_ppto=lambda:2,
                    get_decimales_cant_acu=lambda t:4,_pu_desde_items=no_calcular,
                    parcial_wysiwyg=no_calcular)
        y=contrastar_motor_edicion(p(r),motor)
        self.assertEqual(y['estado'],'incompleto_tipo_nativo')
        self.assertIsNone(y['total'])

    def test_escenarios_explicitos_y_conservacion_de_procedencia(self):
        r=muestra(q=0,importe=0,ci=10)
        x=p(r,escenario_economico='directo')
        y=p(r,escenario_economico='con_coste_candidato')
        self.assertEqual(x['estado'],'proyeccion_conciliada')
        self.assertEqual(y['estado'],'proyeccion_conciliada')
        self.assertEqual(x['partidas'][-1]['precio_unitario'],D('2.06'))
        self.assertEqual(y['partidas'][-1]['precio_unitario'],D('2.27'))
        self.assertEqual(y['partidas'][-1]['precio_directo'],D('2.06'))
        self.assertEqual(x['partidas'][-1]['precio_candidato'],D('2.27'))
        self.assertEqual(x['procedencia_escenario'],'eleccion_explicita')
        self.assertFalse(y['escenario_nativo_demostrado'])
        self.assertFalse(y['importacion_autorizada'])
        self.assertEqual(x['total_recalculado'],y['total_recalculado'])

    def test_no_admite_eleccion_contraria_a_capitulos(self):
        with self.assertRaises(VarianteNoContrastada):
            p(muestra(ci=10,importe=2.27),escenario_economico='directo')
        with self.assertRaises(VarianteNoContrastada):
            p(muestra(),escenario_economico='inventado')

    def test_exportacion_bc3_no_activa_ni_desactiva_ci_nativo(self):
        r=muestra(q=0,importe=0,ci=10)
        b=externo();b['conceptos']['RAIZ']['precio']=b['conceptos']['01']['precio']=0
        b['descomp']['01']=[('PART',1,0,[])]
        b['k_origen']['ci']={'texto':'0','valor':0}
        a=auditar_estado_nativo(r,decimales=3,bc3=b)
        x=proyectar_presupuesto_nativo(r,a)
        self.assertEqual(x['evidencia_bc3']['estado'],'directo_exportado')
        self.assertEqual(x['estado'],'proyeccion_con_bloqueos')
        y=proyectar_presupuesto_nativo(r,a,escenario_economico='directo_exportado_bc3')
        self.assertEqual(y['procedencia_escenario'],'eleccion_exportacion_bc3')
        self.assertEqual(y['estado'],'proyeccion_conciliada')
        self.assertFalse(y['escenario_nativo_demostrado'])
        self.assertEqual(y['coste_candidato_pct'],D(10))
        for cambio in ('sin_declaracion','estructura_diferente'):
            if cambio=='sin_declaracion':
                b['k_origen']['ci']={'valor':None,'texto':''}
            else:
                b['k_origen']['ci']={'valor':0,'texto':'0'}
                b['descomp']['01']=[('PART',1,1,[])]
            a=auditar_estado_nativo(r,decimales=3,bc3=b)
            with self.assertRaises(VarianteNoContrastada):
                proyectar_presupuesto_nativo(r,a,escenario_economico='directo_exportado_bc3')
        with self.assertRaises(VarianteNoContrastada):
            p(r,escenario_economico='directo_exportado_bc3')

    def test_precio_unitario_tres_decimales_sin_cambiar_monto(self):
        r=muestra(q=0,importe=0,ci=3)
        r[b'ICPART']=(recurso(0,(403.583,0,0),u=b'U'),b'')
        x=p(r,decimales_pu=3)
        self.assertEqual(x['precisiones']['monto'],2)
        self.assertEqual(x['precisiones']['pu'],3)
        self.assertEqual(x['partidas'][-1]['precio_unitario'],D('403.583'))
        self.assertEqual(x['total_declarado'],D('0.00'))
        self.assertEqual({z['clase'] for z in x['problemas']},
                         {'precio_candidato_no_determinado'})
        y=p(r,decimales_pu=3,escenario_economico='directo')
        self.assertEqual(y['estado'],'proyeccion_conciliada')
        with self.assertRaises(VarianteNoContrastada):
            p(r,decimales_pu=3,escenario_economico='con_coste_candidato')

    def test_otro_nativo_no_se_asigna_a_material_o_subcontrata(self):
        r=muestra()
        r[b'ICPART']=(compuesto().replace(linea(b'R2',(.5,0,0)),
                        linea(b'R2',(.5,0,0),t=2),1),b'')
        r[b'ICR2']=(recurso(0,(2.01,0,0)),b'')
        x=p(r)
        self.assertEqual(x['recursos'][b'ICR2']['naturaleza_nativa'],'OTRO')
        self.assertIsNone(x['recursos'][b'ICR2']['tipo'])
        self.assertEqual({z['clase'] for z in x['problemas']},{'categoria_otro_no_soportada'})
        tipos=[]
        def calcular(items):
            tipos.extend(it['tipo'] for it in items)
            return 2.06
        motor=SimpleNamespace(get_decimales_metrado=lambda:2,get_decimales_ppto=lambda:2,
                    get_decimales_cant_acu=lambda t:4,_pu_desde_items=calcular,
                    parcial_wysiwyg=lambda m,pu:2.06)
        y=contrastar_motor_edicion(x,motor)
        self.assertIn('OTRO',tipos)
        self.assertEqual(y['estado'],'conciliado_con_otros_no_persistibles')
        self.assertEqual(y['total'],D('2.06'))
        self.assertEqual(y['otros_no_persistibles'],((b'ICPART',b'ICR2',1),))
        self.assertFalse(y['importacion_autorizada'])

    def test_no_proyecta_presupuesto_ni_descompuestos_no_conciliados(self):
        self.assertEqual(p(muestra(importe=2.05))['estado'],'sin_presupuesto_conciliado')
        self.assertEqual(p(muestra(base=2))['estado'],'sin_descompuestos_conciliados')


if __name__=='__main__':unittest.main()
