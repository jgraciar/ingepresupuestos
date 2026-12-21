# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from unittest.mock import patch
from dataclasses import replace
from decimal import Decimal as D
from types import SimpleNamespace
from core.lector_cyp import FormatoCYPInvalido
from core.mediciones_pzh import (MedicionPZH, MedicionPZHAuditada,
    auditar_mediciones_pzh, leer_mediciones_pzh)
from core.relaciones_pzh import auditar_relaciones_pzh, leer_relaciones_pzh, RelacionPZH
from core.auditoria_patrones_presto import (auditar_tabla_fases_pzh,
    leer_tabla_fases_pzh, RegistroFasePZH)
from core.contraste_detalle_medicion_pzh import contrastar_detalle_medicion


def key(i=0):
    return b'CAP'.ljust(13,b' ')+f'U{i}'.encode().ljust(15,b' ')


def relaciones(campos):
    cab=bytearray(600);k=key()
    r=k+campos
    fila=struct.pack('<4I',len(r),0,0,0)+r
    fin=600+len(fila)
    i1=k[:13]+struct.pack('<I',600)
    i2=k[13:26]+struct.pack('<I',600)
    i3=k+struct.pack('<I',600)
    struct.pack_into('<5I',cab,122,1,600,fin,fin+len(i1),fin+len(i1+i2))
    struct.pack_into('<I',cab,214,fin+len(i1+i2+i3))
    return bytes(cab)+fila+i1+i2+i3


def mediciones():
    cab=bytearray(600);filas=[];keys=[];ptrs=[];p=600;n=4
    for i in range(n):
        k=key(i//2)
        r=b'\0'+k+b'\1\x0c'+struct.pack('<d',i+1)
        fila=struct.pack('<3I',len(r),i,i)+r
        keys.append(k);ptrs.append(p);filas.append(fila);p+=len(fila)
    fin=p
    i1=b''.join(k+struct.pack('<I',ptr) for k,ptr in zip(keys,ptrs))
    i2=b''.join(k+b'\1'+struct.pack('<I',ptr) for k,ptr in zip(keys,ptrs))
    a1=keys[2]+struct.pack('<I',2)
    a2=keys[2]+b'\1'+struct.pack('<I',2)
    segundo=fin+len(i1+a1)
    struct.pack_into('<4I',cab,386,n,600,fin,segundo)
    struct.pack_into('<3I',cab,434,1,1,0)
    struct.pack_into('<I',cab,478,segundo+len(i2+a2))
    return bytearray(bytes(cab)+b''.join(filas)+i1+a1+i2+a2),fin+len(i1),segundo+len(i2)


def fase(campos,fase=1):
    cab=bytearray(1800);k=key()+bytes([fase])
    struct.pack_into('<I',cab,38,1800)
    r=k+campos;fila=struct.pack('<3I',len(r),0,0)+r;fin=1800+len(fila)
    i1=k+struct.pack('<I',1800);i2=k[:28]+struct.pack('<I',1800)
    struct.pack_into('<4I',cab,1618,1,1800,fin,fin+len(i1))
    struct.pack_into('<I',cab,1710,fin+len(i1+i2))
    return bytes(cab)+fila+i1+i2


class VariantesPZHTest(unittest.TestCase):
    def test_anotacion_y_bytes_opacos(self):
        for valor in (b'ok\0',b'ins\0',b'MOD\0',b'NUEVA\0'):
            original=relaciones(b'\x0e'+struct.pack('<d',2)+b'\x1d\x06\0\x1f'+valor)
            a,=auditar_relaciones_pzh(original)
            self.assertEqual(a.campos_opacos,((29,b'\x06\0'),(31,valor)))
            self.assertEqual(a.relacion.cantidad_presupuesto,D(2))
            with self.assertRaises(FormatoCYPInvalido):leer_relaciones_pzh(original)

    def test_importacion_ampliada_no_activa_anotaciones(self):
        from core.proyecto_pzh_ampliado import preparar_proyecto_pzh_ampliado
        a,=auditar_relaciones_pzh(relaciones(b'\x1fok\0'))
        modulo='core.proyecto_pzh_ampliado.'
        with patch(modulo+'auditar_pie_pzh',return_value=SimpleNamespace(raiz=b'CAP')), \
             patch(modulo+'auditar_conceptos_economicos_pzh',return_value=()), \
             patch(modulo+'auditar_relaciones_pzh',return_value=(a,)):
            with self.assertRaisesRegex(ValueError,'Anotaciones de relación'):
                preparar_proyecto_pzh_ampliado(b'pzh',b'bc3')

    def test_anotacion_desconocida_o_truncada(self):
        for x in (b'\x1fdesconocido\0',b'\x1fok',b'\x1fok\0\0',b'\x1d\x01\0\x1eok\0'):
            with self.assertRaises(FormatoCYPInvalido):auditar_relaciones_pzh(relaciones(x))

    def test_sufijo_previo_no_cambia(self):
        a,=auditar_relaciones_pzh(relaciones(b'\x1d\x06\0'))
        self.assertEqual(a.sufijo_opaco,b'\x1d\x06\0')

    def test_indices_medicion(self):
        b,_,_=mediciones()
        self.assertEqual(len(auditar_mediciones_pzh(bytes(b))),4)
        with self.assertRaises(FormatoCYPInvalido):leer_mediciones_pzh(bytes(b))

    def test_indices_medicion_corruptos(self):
        for j in (1,2):
            b,*pos=mediciones();b[pos[j-1]]=ord('X')
            with self.assertRaises(FormatoCYPInvalido):auditar_mediciones_pzh(bytes(b))
        b,p,_=mediciones();struct.pack_into('<I',b,p+28,3)
        with self.assertRaises(FormatoCYPInvalido):auditar_mediciones_pzh(bytes(b))
        b,_,_=mediciones();struct.pack_into('<I',b,438,2)
        with self.assertRaises(FormatoCYPInvalido):auditar_mediciones_pzh(bytes(b))

    def test_fase_sin_cantidad_solo_auditoria(self):
        b=fase(b'\x01\x01\0')
        r,=auditar_tabla_fases_pzh(b);self.assertEqual(dict(r.campos),{1:1})
        with self.assertRaises(ValueError):leer_tabla_fases_pzh(b)
        for x in (fase(b'\x01\x02\0'),fase(b'\x01\x01\0',97),fase(b''),b[:-1]):
            with self.assertRaises(ValueError):auditar_tabla_fases_pzh(x)


def caso():
    k=(b'CAP',b'U0');cs=tuple(SimpleNamespace(codigo=x) for x in k)
    r=RelacionPZH(*k,0,0,0,{14:D('2')},False)
    m1=MedicionPZH(*k,0,b'A',D(2),None,None,None,estado=1)
    m2=MedicionPZH(*k,1,b'',None,D(4),None,D(3),indicador=2,estado=1,valor_auxiliar=D(2))
    ms=tuple(MedicionPZHAuditada(m,0) for m in (m1,m2))
    fs=(RegistroFasePZH(*k,1,0,0,((1,1),(2,D(2)),(7,D(2))),False),)
    campos=[b'',b'A',b'2',b'',b'',b'',b'1',b'',b'',b'4',b'',b'3']
    bc=b'~V|S|FIEBDC-3/2002|\n~M|CAP#\\U0|1|2|'+b'\\'.join(campos)+b'\\|\n'
    return cs,(r,),ms,fs,bc


class ContrasteDetalleTest(unittest.TestCase):
    def test_ausencia_de_unidades_y_subtotal(self):
        x=contrastar_detalle_medicion(*caso())
        c=x['conteos']
        self.assertEqual((c['lineas_exactas'],c['subtotal_conciliado'],c['hipotesis_unidades_ausentes_necesaria']),(2,1,1))
        self.assertFalse(x['importacion_autorizada'])
        self.assertEqual(x['grupos'][0][3:5],(D(14),D(2)))

    def test_rechaza_detalle_distinto(self):
        cs,rs,ms,fs,bc=caso()
        for otro in (bc.replace(b'\\4\\',b'\\5\\'),bc.replace(b'\\A\\',b'\\B\\')):
            x=contrastar_detalle_medicion(cs,rs,ms,fs,otro)
            self.assertEqual(x['conteos']['detalle_no_conciliado'],1)

    def test_no_ignorar_fila_final_invalida(self):
        cs,rs,ms,fs,bc=caso()
        mas=ms+(replace(ms[-1],marca=1),)
        x=contrastar_detalle_medicion(cs,rs,mas,fs,bc)
        self.assertEqual(x['conteos']['detalle_no_conciliado'],1)

    def test_no_confunde_subtotal_erroneo_con_total_valido(self):
        cs,rs,ms,fs,bc=caso()
        mal=(ms[0],replace(ms[1],medicion=replace(ms[1].medicion,valor_auxiliar=D(3))))
        x=contrastar_detalle_medicion(cs,rs,mal,fs,bc)
        self.assertEqual(x['conteos']['total_hipotesis_no_conciliado'],1)

    def test_bc3_duplicado_y_marca_no_contrastada(self):
        cs,rs,ms,fs,bc=caso()
        for otro in (bc+bc.splitlines()[1]+b'\n',bc.replace(b'\\1\\\\',b'\\2\\\\')):
            with self.assertRaises(FormatoCYPInvalido):contrastar_detalle_medicion(cs,rs,ms,fs,otro)


if __name__=='__main__':unittest.main()
