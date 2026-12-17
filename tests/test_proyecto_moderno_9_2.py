# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del límite de representabilidad de ACU modernos parciales."""
import unittest
from dataclasses import replace
from decimal import Decimal as D
from core.descompuestos_revision_9_2 import GrupoACU, LineaACU
from core.proyecto_moderno_9_2 import motivos_acu, seleccionar_acus


def linea(codigo=b'M',cantidad=D(1),precio=D(100),parcial=D(100)):
    return LineaACU(codigo,8,b'ud',cantidad,precio,((0,cantidad),),
                    False,None,None,parcial,False,False,False,1)


def porcentaje(codigo=b'%CI',base=D(100),tasa=D(5),parcial=D(5)):
    return LineaACU(codigo,9,b'%',base/100,tasa,((0,base/100),),
                    True,base,base,parcial,False,False,False,2)


def grupo(*ls):
    t=sum((x.parcial for x in ls),D(0))
    return GrupoACU(b'A',t,t,ls)


class Representabilidad92Test(unittest.TestCase):
    def test_plano_encadenado(self):
        self.assertEqual(motivos_acu(grupo(linea(),porcentaje())),())

    def test_mascara_aunque_coincida_el_importe(self):
        self.assertIn('base_porcentual_no_equivalente',
                      motivos_acu(grupo(linea(),porcentaje(b'M%CI'))))

    def test_redondeo_distinto_no_se_convierte(self):
        p=replace(porcentaje(),diferencia_redondeo=True)
        self.assertIn('redondeo_porcentual',motivos_acu(grupo(linea(),p)))

    def test_cero_explicito_no_es_ausencia(self):
        z=linea(cantidad=D(0),parcial=D(0))
        self.assertEqual(motivos_acu(grupo(z)),())
        a=replace(z,cantidad_nativa=None,requiere_revision=True)
        self.assertIn('dato_ausente',motivos_acu(grupo(a)))

    def test_auxiliares_no_se_aplanan(self):
        a=replace(linea(),auxiliar=True)
        self.assertIn('auxiliar_anidado',motivos_acu(grupo(a)))

    def test_discrepancia_no_se_corrige(self):
        g=replace(grupo(linea()),declarado=D(101))
        self.assertIn('discrepancia',motivos_acu(g))

    def test_auxiliar_representable_y_orden_topologico(self):
        hijo=replace(grupo(linea()),codigo=b'SUB')
        padre=grupo(replace(linea(codigo=b'SUB'),auxiliar=True))
        activos,auxiliares,archivados=seleccionar_acus((padre,hijo),{b'A'})
        self.assertEqual(activos,(b'A',))
        self.assertEqual(auxiliares,(b'SUB',))
        self.assertEqual(archivados,())

    def test_auxiliar_compartido_con_presupuesto(self):
        hijo=replace(grupo(linea()),codigo=b'SUB')
        padre=grupo(replace(linea(codigo=b'SUB'),auxiliar=True))
        activos,auxiliares,archivados=seleccionar_acus((padre,hijo),{b'A',b'SUB'})
        self.assertEqual(activos,(b'SUB',))
        self.assertEqual(auxiliares,())
        self.assertIn('auxiliar_tambien_presupuestario',dict(archivados)[b'A'])

    def test_rechazar_ciclo(self):
        a=grupo(replace(linea(codigo=b'B'),auxiliar=True))
        b=replace(grupo(replace(linea(codigo=b'A'),auxiliar=True)),codigo=b'B')
        activos,auxiliares,archivados=seleccionar_acus((a,b),{b'A'})
        self.assertEqual((activos,auxiliares),((),()))
        self.assertEqual(len(archivados),2)

if __name__=='__main__':unittest.main()

