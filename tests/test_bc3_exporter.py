from decimal import Decimal as D

import pytest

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


def test_relectura_presupuesto(tmp_path):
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


def test_base_sin_mediciones(tmp_path):
    cs=[Concepto('BASE##','','Base de precios',D('5')),
        Concepto('R1','ud','Recurso',D('5'),3)]
    p=tmp_path/'base.bc3'
    guardar_bc3(p,cs,{'BASE':[Componente('R1')]},presupuesto=False)
    m=leer_bc3(str(p))
    assert m['tipo_info']=='1' and not m['mediciones']


@pytest.mark.parametrize('defecto',[
    'precio','referencia','ciclo','duplicado','precision','texto',
    'codificacion','medicion','sin_medicion','posicion',
])
def test_rechaza_perdida_y_conserva_archivo(tmp_path,defecto):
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
    with pytest.raises(ErrorExportacionBC3):
        guardar_bc3(p,cs,ds,ms)
    assert p.read_bytes()==b'original'
    assert list(tmp_path.iterdir())==[p]
