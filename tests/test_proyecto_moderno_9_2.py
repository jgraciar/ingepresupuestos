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
        self.assertEqual(motivos_acu(grupo(linea(codigo=b'F01'),porcentaje(b'F%CI'))),())
        self.assertIn('base_porcentual_no_equivalente',
                      motivos_acu(grupo(linea(codigo=b'X01'),porcentaje(b'F%CI'))))

    def test_redondeo_distinto_se_convierte_solo_si_concilia(self):
        a=linea(precio=D('12.35'),parcial=D('12.35'))
        p=replace(porcentaje(base=D('12.35'),tasa=D(7),parcial=D('.87')),
                  diferencia_redondeo=True)
        self.assertEqual(motivos_acu(grupo(a,p)),())
        incorrecto=replace(p,parcial=D('.88'))
        self.assertIn('redondeo_porcentual',motivos_acu(grupo(a,incorrecto)))

    def test_motor_conserva_reglas_historicas_y_edicion(self):
        from core import database as db
        from unittest.mock import patch
        a={'id':1,'cantidad':1,'precio':12.35,'unidad':'ud','tipo':'MAT'}
        p={'id':2,'cantidad':7,'precio':0,'unidad':'%prev3','tipo':'SC'}
        with patch.object(db,'_DECIMALES_PPTO',2),patch.dict(db._DECIMALES_CANT_ACU,{'MAT':3}):
            self.assertEqual(db._pu_desde_items([a,p]),13.22)
            self.assertEqual(db._pu_desde_items([a,dict(p,unidad='%prev')]),13.21)
            self.assertEqual(db._pu_desde_items([a,dict(p,cantidad=9)]),13.47)
            self.assertEqual(db._pu_desde_items([a,dict(p,cantidad=9,unidad='%prev')]),13.46)
            self.assertEqual(db._pu_desde_items([dict(p,unidad='%ci_prev3'),a]),13.22)

    def test_cero_explicito_no_es_ausencia(self):
        z=linea(cantidad=D(0),parcial=D(0))
        self.assertEqual(motivos_acu(grupo(z)),())
        a=replace(z,cantidad_nativa=None,requiere_revision=True)
        self.assertIn('dato_ausente',motivos_acu(grupo(a)))

    def test_mascara_selecciona_y_recalcula(self):
        from core import database as db
        from unittest.mock import patch
        a={'id':1,'codigo':'F01','cantidad':1,'precio':12.35,'unidad':'ud','tipo':'MAT'}
        b=dict(a,id=2,codigo='M01',precio=100)
        p={'id':3,'codigo':'F%10','cantidad':10,'precio':0,'unidad':'%prev3:F','tipo':'SC'}
        with patch.object(db,'_DECIMALES_PPTO',2),patch.dict(db._DECIMALES_CANT_ACU,{'MAT':3}):
            self.assertEqual(db._pu_desde_items([a,b,p]),113.59)
            self.assertEqual(db._pu_desde_items([dict(a,precio=20),b,p]),122)
            self.assertEqual(db._pu_desde_items([dict(a,codigo='f01'),b,p]),112.35)
            with self.assertRaises(ValueError):
                db._pu_desde_items([dict(a,codigo=None),b,p])

    def test_coeficiente_inicial_ausente_se_deriva_sin_inventarlo(self):
        a=replace(porcentaje(base=D(0),tasa=D(10),parcial=D(0)),
                  cantidad_nativa=None,base_observada=None,requiere_revision=True)
        self.assertEqual(motivos_acu(grupo(a,linea())),())
        self.assertIn('dato_ausente',motivos_acu(grupo(linea(),a)))
        self.assertIsNone(a.cantidad_nativa)

    def test_clase_9_ordinaria_y_unidad_ausente(self):
        a=replace(linea(),clase=9,unidad=b'Ud.')
        self.assertEqual(motivos_acu(grupo(a)),())
        vacia=replace(a,unidad=None)
        self.assertEqual(motivos_acu(grupo(vacia)),())
        pct=replace(a,codigo=b'%CI',unidad=b'%')
        self.assertIn('clase_no_contrastada',motivos_acu(grupo(pct)))
        self.assertIn('unidad_no_contrastada',motivos_acu(grupo(pct)))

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
        self.assertEqual(activos,(b'SUB',b'A'))
        self.assertEqual(auxiliares,())
        self.assertEqual(archivados,())

    def test_rechazar_ciclo(self):
        a=grupo(replace(linea(codigo=b'B'),auxiliar=True))
        b=replace(grupo(replace(linea(codigo=b'A'),auxiliar=True)),codigo=b'B')
        activos,auxiliares,archivados=seleccionar_acus((a,b),{b'A'})
        self.assertEqual((activos,auxiliares),((),()))
        self.assertEqual(len(archivados),2)

class ContrasteAusenciasTest(unittest.TestCase):
    def preparar(self, *, discrepancia=False, precio=b'0', cantidad=b'0'):
        from types import SimpleNamespace as N
        a=replace(linea(cantidad=D(0),precio=D(0),parcial=D(0)),
                  cantidad_nativa=None,precio_nativo=None,requiere_revision=True)
        g=replace(grupo(a),declarado=D(1) if discrepancia else D(0))
        f=N(codigo=b'A',padre=b'R',cantidad_proyectada=D(1),precio_proyectado=g.declarado)
        j=N(presupuesto=N(raiz=b'R',declarado=g.declarado,filas=(f,)))
        v=str(g.declarado).encode('ascii')
        b=(b'~C|R##||Raiz|'+v+b'|~C|A|ud|Partida|'+v+
           b'|~C|M|ud|Recurso|'+precio+b'|~D|R|A\\1\\1\\|~D|A|M\\1\\'+cantidad+b'\\|')
        return j,g,b

    def test_ausencia_proyectada_no_muta_fuente(self):
        from core.contraste_ausencias_92 import proyectar_ausencias_con_bc3
        j,g,b=self.preparar()
        gs,t=proyectar_ausencias_con_bc3(j,(g,),b)
        self.assertEqual(len(t),1)
        self.assertEqual(gs[0].estado,'conciliado')
        self.assertIsNone(g.lineas[0].precio_nativo)
        self.assertIsNone(g.lineas[0].cantidad_nativa)

    def test_cero_no_explicito_no_autoriza(self):
        from core.contraste_ausencias_92 import proyectar_ausencias_con_bc3
        j,g,b=self.preparar(precio=b'')
        self.assertEqual(proyectar_ausencias_con_bc3(j,(g,),b),((g,),()))

    def test_discrepancia_no_se_compensa(self):
        from core.contraste_ausencias_92 import proyectar_ausencias_con_bc3
        j,g,b=self.preparar(discrepancia=True)
        self.assertEqual(proyectar_ausencias_con_bc3(j,(g,),b),((g,),()))

    def test_bc3_distinto_rechazado(self):
        from core.contraste_ausencias_92 import proyectar_ausencias_con_bc3
        j,g,b=self.preparar(precio=b'9')
        with self.assertRaises(ValueError):proyectar_ausencias_con_bc3(j,(g,),b)

if __name__=='__main__':unittest.main()


