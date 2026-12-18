# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from decimal import Decimal as D
from core.lectura_dbz import leer_dbz, auditar_certificaciones_dbz
from core.certificacion_nativa_v6 import VarianteNoContrastada
from test_certificacion_nativa_v6 import condiciones, resumen, medicion


def componentes(registros):
    idx=bytearray(b'\xff\xff\x04\0\xff\xff'+struct.pack('<II',sum(map(len,registros.values())),len(registros)))
    dat=bytearray()
    for k,b in registros.items():
        idx+=struct.pack('<H',len(k))+k+struct.pack('<III',len(dat),len(b),0)
        dat+=b
    return bytes(idx+bytes(8)),bytes(dat)


def dbz(estados, modificar=None):
    f=BytesIO();rvq=bytearray(struct.pack('<HI',5,len(estados)))
    archivos={}
    for i, estado in enumerate(estados):
        idx,dat=componentes(estado)
        archivos[f'obra.i{i:02}']=idx;archivos[f'obra.d{i:02}']=dat
        rvq+=struct.pack('<IdH',1600000000+i,0.,0)
        for t in ('revisión '+str(i),'v1'):
            s=t.encode('utf-16-le');rvq+=struct.pack('<I',len(s)//2)+s
    archivos['obra.rvq']=bytes(rvq)
    if modificar:modificar(archivos)
    with ZipFile(f,'w',ZIP_DEFLATED) as z:
        for nombre,b in archivos.items():z.writestr(nombre,b)
    return f.getvalue()


def estado(periodos, cantidad=0):
    return {b'DG_DATOSBDARQ':condiciones(), b'DG_DATCERTIF':resumen(periodos),
            b'MEDIC_00000001':medicion(5+len(periodos),cantidad=cantidad)}


class TestDBZ(unittest.TestCase):
    def test_pares_y_registros(self):
        org=estado([],1); b=dbz([org])
        l=leer_dbz(b)
        self.assertEqual(len(l.revisiones),1)
        self.assertEqual(l.revisiones[0].descripcion,'revisión 0')
        self.assertEqual({k:bytes(v[0]) for k,v in l.revisiones[0].registros.items()},org)
        self.assertFalse(l.importacion_autorizada)
    def test_componente_faltante_extra_o_ruta(self):
        for mod in (lambda a:a.pop('obra.d00'),lambda a:a.update({'otro.d00':b''}),
                    lambda a:a.update({'../obra.i00':b''})):
            with self.assertRaises(VarianteNoContrastada):leer_dbz(dbz([estado([])],mod))
    def test_rvq_truncado(self):
        with self.assertRaises(VarianteNoContrastada):
            leer_dbz(dbz([estado([])],lambda a:a.update({'obra.rvq':a['obra.rvq'][:-1]})))
    def test_indice_invalido(self):
        with self.assertRaises(VarianteNoContrastada):
            leer_dbz(dbz([estado([])],lambda a:a.update({'obra.d00':b'corto'})))
    def test_certificacion_por_revision(self):
        uno=[(1260131,37.02)]
        dos=uno+[(1260228,49.36)]
        a=auditar_certificaciones_dbz(leer_dbz(dbz([estado([]),estado(uno,3),estado(dos,4)])))
        self.assertEqual([x['importe_calculado'] for x in a],[D(0),D('37.02'),D('49.36')])
        self.assertEqual(a[-1]['incremento_calculado'],D('12.34'))
        self.assertEqual(a[-1]['diferencia_incremento'],D(0))
    def test_no_reescribe_historial(self):
        uno=[(1260131,37.02)]
        dos=[(1260131,38.),(1260228,49.36)]
        with self.assertRaises(VarianteNoContrastada):
            auditar_certificaciones_dbz(leer_dbz(dbz([estado([]),estado(uno,3),estado(dos,4)])))
    def test_diferencias_se_preservan(self):
        a=auditar_certificaciones_dbz(leer_dbz(dbz([estado([]),estado([(1260131,40)],3)])))
        self.assertEqual(a[-1]['diferencia_acumulada'],D('-2.98'))
