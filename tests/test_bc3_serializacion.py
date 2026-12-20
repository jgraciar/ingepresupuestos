# SPDX-License-Identifier: GPL-3.0-or-later
from decimal import Decimal as D

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from core.bc3_exporter import (
    Concepto, Componente, Medicion, ErrorExportacionBC3,
    generar_bc3, guardar_bc3,
)
from core.bc3_importer import leer_bc3, detectar_bc3


def modelo():
    conceptos = [
        Concepto('OBRA##','','Obra de prueba',D('35.00')),
        Concepto('CAP#','','Capítulo de albañilería',D('35.00')),
        Concepto('P1','m²','Tabique',D('17.50'),texto='Descripción técnica\nSegunda línea'),
        Concepto('MO1','h','Oficial',D('20'),1),
        Concepto('MAT1','ud','Material',D('7.50'),3),
    ]
    descomp = {
        'OBRA':[Componente('CAP')],
        'CAP':[Componente('P1',cantidad=D('2'))],
        'P1':[Componente('MO1',cantidad=D('.5')),Componente('MAT1')],
    }
    mediciones = [Medicion('CAP','P1',(1,1),D('2'))]
    return conceptos,descomp,mediciones


def comprobar_relectura_presupuesto(tmp_path):
    ruta=tmp_path/'prueba.bc3'
    guardar_bc3(ruta,*modelo())
    raw=ruta.read_bytes()
    assert raw.startswith(b'~V|') and raw.endswith(b'\r\n\x1a')
    assert b'\xb2' in raw
    bc3=leer_bc3(str(ruta))
    assert bc3['version']=='FIEBDC-3/2024'
    assert bc3['divisa']=='EUR'
    assert bc3['raiz']=='OBRA' and 'CAP' in bc3['capitulos']
    assert set(bc3['conceptos'])=={'OBRA','CAP','P1','MO1','MAT1'}
    assert bc3['textos']['P1']=='Descripción técnica\nSegunda línea'
    assert len(bc3['mediciones'])==1
    assert bc3['descomp']['P1'][0][:3]==('MO1',1.0,0.5)
    assert bc3['descomp']['CAP'][0][:3]==('P1',1.0,2.0)


def comprobar_base_sin_mediciones(tmp_path):
    cs=[Concepto('BASE##','','Base de precios',D('5')),
        Concepto('R1','ud','Recurso',D('5'),3)]
    p=tmp_path/'base.bc3'
    guardar_bc3(p,cs,{'BASE':[Componente('R1')]},presupuesto=False)
    m=leer_bc3(str(p))
    assert m['tipo_info']=='1' and not m['mediciones']


def comprobar_rechaza_perdida_y_conserva_archivo(tmp_path,defecto):
    from dataclasses import replace
    cs,ds,ms=modelo()
    if defecto=='precio':
        cs[2]=replace(cs[2],precio=D('18'))
    elif defecto=='referencia':
        ds['P1']=[Componente('NO_EXISTE')]
    elif defecto=='ciclo':
        ds['MAT1']=[Componente('P1')]
    elif defecto=='duplicado':
        cs.append(cs[-1])
    elif defecto=='precision':
        cs[-1]=replace(cs[-1],precio=D('7.501'))
    elif defecto=='texto':
        cs[-1]=replace(cs[-1],resumen='Material|inválido')
    elif defecto=='codificacion':
        cs[-1]=replace(cs[-1],resumen='Material 漢')
    elif defecto=='medicion':
        ms=[replace(ms[0],total=D('3'))]
    elif defecto=='sin_medicion':
        ms=[]
    elif defecto=='posicion':
        ms=[replace(ms[0],posicion=(2,1))]
    p=tmp_path/'existente.bc3'
    p.write_bytes(b'original')
    with unittest.TestCase().assertRaises(ErrorExportacionBC3):
        guardar_bc3(p,cs,ds,ms)
    assert p.read_bytes()==b'original'
    assert list(tmp_path.iterdir())==[p]


def comprobar_porcentajes_relectura_dinamica(tmp_path):
    from dataclasses import replace
    from core.bc3_importer import _Calculo
    cs,ds,ms=modelo()
    cs[0]=replace(cs[0],precio=D('37.70'))
    cs[1]=replace(cs[1],precio=D('37.70'))
    cs[2]=replace(cs[2],precio=D('18.85'))
    cs.extend([Concepto('%CI_1','%','Costes indirectos',D('2')),
               Concepto('%P_2','%','Herramientas',D('10'))])
    ds['P1']=[Componente('MO1',cantidad=D('.5'),porcentajes=('%CI_1','%P_2')),
              Componente('MAT1',porcentajes=('%CI_1',)),
              Componente('%CI_1',cantidad=D('.02')),
              Componente('%P_2',cantidad=D('.1'))]
    p=tmp_path/'porcentajes.bc3'
    guardar_bc3(p,cs,ds,ms)
    calc=_Calculo(leer_bc3(str(p)))
    assert calc.precio_calculado('P1')==18.85
    items=calc.items_acu('P1')
    assert [it['unidad'] for it in items[-2:]]==['%ci','%mo']
    assert [it['cantidad'] for it in items[-2:]]==[2,10]
    # Al cambiar un precio se recalculan ambos porcentajes.
    calc.bc3['conceptos']['MO1']['precio']=40
    nuevo=_Calculo(calc.bc3)
    assert nuevo.precio_calculado('P1')==30.05


def comprobar_naturalezas_subcontrata_y_auxiliar(tmp_path):
    from core.bc3_importer import _Calculo
    cs=[Concepto('OBRA##','','Obra',D('25')),
        Concepto('P1','ud','Partida',D('25')),
        Concepto('SC_1','ud','Servicio externo',D('10'),0),
        Concepto('A3_1','m3','Auxiliar de materiales',D('15'),3),
        Concepto('R1','kg','Material',D('5'),3)]
    ds={'OBRA':[Componente('P1')],
        'P1':[Componente('SC_1'),Componente('A3_1')],
        'A3_1':[Componente('R1',cantidad=D('3'))]}
    ruta=tmp_path/'naturalezas.bc3'
    guardar_bc3(ruta,cs,ds,[Medicion('OBRA','P1',(1,),D('1'))])
    calc=_Calculo(leer_bc3(str(ruta)))
    assert calc.precio_calculado('P1')==25
    assert [(i['tipo'],i['precio']) for i in calc.items_acu('P1')]==[('SC',10),('MAT',15)]
    # La convención de códigos propia no modifica importaciones de terceros.
    calc.bc3['programa']='Otro productor'
    assert calc.tipo_de('SC_1')=='MAT'


def comprobar_precision_declarada_en_registro_k(tmp_path):
    """Verificar el archivo bruto, sin depender del lector BC3 propio.
    FIEBDC-3/2024, registro K y esquema de precisiones (págs. 5-7)."""
    cs=[Concepto('OBRA##','','Obra',D('10.13')),
        Concepto('P1','ud','Partida',D('10.13')),
        Concepto('MAT1','ud','Material',D('10'),3),
        Concepto('%P_1','%','Medios auxiliares',D('1.25'))]
    ds={'OBRA':[Componente('P1')],
        'P1':[Componente('MAT1',porcentajes=('%P_1',)),
              Componente('%P_1',cantidad=D('.0125'))]}
    ms=[Medicion('OBRA','P1',(1,),D('1'),(('Zona',1,None,None,None,1),))]
    for dr in (3,4,6):
        ruta=tmp_path/f'precision-{dr}.bc3'
        guardar_bc3(ruta,cs,ds,ms,dm=3,dr=dr)
        registros=[x.strip().split('|') for x in ruta.read_bytes().decode('cp1252').split('~') if x.strip()]
        k=next(x for x in registros if x[0]=='K')
        corto=k[1].split('\\')
        largo=k[3].split('\\')
        assert int(largo[4])==max(dr,4)
        assert int(corto[3])>=int(largo[4])
        assert int(largo[11])==3
        for reg in registros:
            if reg[0]=='D':
                es_acu=reg[1]=='P1'
                for campo,paso in [(reg[2],3)]+([(reg[3],4)] if len(reg)>4 and reg[3] else []):
                    valores=campo.rstrip('\\').split('\\')
                    for i in range(0,len(valores),paso):
                        assert len(valores[i+1].partition('.')[2])<=int(largo[3])
                        assert len(valores[i+2].partition('.')[2])<=int(largo[4] if es_acu else largo[11])
            if reg[0]=='M':
                assert len(reg[3].partition('.')[2])<=int(largo[11])
                valores=reg[4].rstrip('\\').split('\\')
                for i,v in enumerate(valores):
                    if v and i%6 in (2,3,4,5):
                        assert len(v.partition('.')[2])<=int(largo[9] if i%6==2 else largo[10])
        assert leer_bc3(str(ruta))['conceptos']['OBRA']['precio']==10.13


def comprobar_asignador_codigos_no_fusiona_apariciones():
    from core.bc3_codigos import CodigosBC3, codigo_origen
    assert codigo_origen('Código BC3: E01#\n\nTexto')=='E01'
    c=CodigosBC3(['E01','E02','E02','E03','e03','R1','SC_1'],reservados=['OBRA'])
    assert c.asignar('E01','P1')=='E01'
    assert c.asignar('E02','P2')=='P2'
    assert c.asignar('E02','P3')=='P3'
    assert c.asignar('E03','P4')=='P4'
    assert c.asignar('e03','P5')=='P5'
    assert c.asignar(None,'R1')=='R1_1'
    assert c.asignar('R1','P6')=='R1'
    assert c.asignar('SC_1','P7')=='P7'
    assert c.asignar(None,'OBRA')=='OBRA_1'



class TestBC3Serializacion(unittest.TestCase):
    def _temporal(self, funcion, *args):
        with TemporaryDirectory() as carpeta:
            funcion(Path(carpeta), *args)

    def test_relectura(self):
        self._temporal(comprobar_relectura_presupuesto)

    def test_base(self):
        self._temporal(comprobar_base_sin_mediciones)

    def test_rechaza_perdidas(self):
        for defecto in ('precio','referencia','ciclo','duplicado','precision',
                        'texto','codificacion','medicion','sin_medicion','posicion'):
            with self.subTest(defecto=defecto):
                self._temporal(comprobar_rechaza_perdida_y_conserva_archivo, defecto)

    def test_porcentajes(self):
        self._temporal(comprobar_porcentajes_relectura_dinamica)

    def test_naturalezas(self):
        self._temporal(comprobar_naturalezas_subcontrata_y_auxiliar)

    def test_precision(self):
        self._temporal(comprobar_precision_declarada_en_registro_k)

    def test_codigos(self):
        comprobar_asignador_codigos_no_fusiona_apariciones()

    def test_pie_economico(self):
        with TemporaryDirectory() as carpeta:
            destino=Path(carpeta)/'pie.bc3'
            guardar_bc3(destino,*modelo(),gg=D('13'),bi=D('6'),iva=D('21'))
            obra=leer_bc3(str(destino))
            self.assertEqual(obra['k'],{'ci':0.0,'gg':13.0,'bi':6.0,'baja':0.0,'iva':21.0})
            self.assertEqual(obra['conceptos']['OBRA']['precio'],35.0)

    def test_dimensiones_no_representables(self):
        from dataclasses import replace
        for dimension, parcial in [('NaN',2),('Infinity',2),('texto',2),
                                   ('0.1234567',2),(2,'NaN'),(2,'Infinity')]:
            with self.subTest(dimension=dimension, parcial=parcial):
                cs,ds,ms=modelo()
                medicion=replace(ms[0],lineas=(('Zona',dimension,None,None,None,parcial),))
                with TemporaryDirectory() as carpeta:
                    destino=Path(carpeta)/'original.bc3'
                    destino.write_bytes(b'original')
                    with self.assertRaises(ErrorExportacionBC3):
                        guardar_bc3(destino,cs,ds,[medicion])
                    self.assertEqual(destino.read_bytes(),b'original')
                    self.assertEqual(list(Path(carpeta).iterdir()),[destino])

    def test_redondeo_mixto_requiere_autorizacion(self):
        cs=[Concepto('OBRA##','','Obra',D('14.40')),
            Concepto('P1','ud','Partida',D('10'))]
        ds={'OBRA':[Componente('P1',cantidad=D('1.44'))]}
        ms=[Medicion('OBRA','P1',(1,),D('1.44'),
              (('Zona 1',D('.715'),None,None,None,D('.72')),
               ('Zona 2',D('.715'),None,None,None,D('.715'))))]
        with TemporaryDirectory() as carpeta:
            destino=Path(carpeta)/'original.bc3'
            destino.write_bytes(b'original')
            with self.assertRaisesRegex(ErrorExportacionBC3,'Redondeo mixto'):
                guardar_bc3(destino,cs,ds,ms,dsp=3)
            self.assertEqual(destino.read_bytes(),b'original')
            # La modalidad explícita conserva dimensiones y expresión
            # en el archivo; no implica que su edición posterior sea reversible.
            guardar_bc3(destino,cs,ds,ms,dsp=3,permitir_redondeo_mixto=True)
            data=destino.read_bytes().decode('cp1252')
            self.assertIn('IP-COMENTARIO: Zona 1',data)
            self.assertIn('ROUND(a, 2)',data)
            self.assertIn('ROUND(a, 3)',data)


if __name__ == '__main__':
    unittest.main()
