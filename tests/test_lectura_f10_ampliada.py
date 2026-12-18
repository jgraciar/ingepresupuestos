# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.campos_conceptos_modernos import _prefijo
from core.proyeccion_revision_9_2 import proyectar_jerarquia


class LecturaF10AmpliadaTest(unittest.TestCase):
    def test_precio_adicional_y_limites(self):
        def leer(f,indices):
            base=bytes(12 if f==10 else 16)
            payload=b'\x01U\0' if f==10 else b'\x01\x01U\0'
            tag=10 if f==10 else 7
            for i,v in indices:payload+=bytes((tag,i))+struct.pack('<d',v)
            b=base+payload
            c=N(posicion=0,fin_registro=len(b),fin_anexo=len(b),codigo=b'U',identificador=0)
            return _prefijo(b,c,f)
        r=leer(10,[(0,12),(3,7.6)])
        self.assertEqual(r.precio_0,D(12));self.assertIsNone(r.precio_1)
        self.assertEqual(r.precios_adicionales,((3,D('7.6')),))
        for f,ls in ((10,[(3,1),(3,2)]),(10,[(2,1)]),(12,[(3,1)]),(10,[(3,float('nan'))])):
            with self.subTest(f=f,ls=ls),self.assertRaises(ValueError):leer(f,ls)

    def test_jerarquia_con_indices_adicionales_solo_lectura(self):
        def c(k,cl,p):return N(codigo=k,clase=cl,precio_0=D(p) if p is not None else None)
        def r(a,b,n,v):return N(padre=a,hijo=b,posicion=n,referencia_completa=True,valores_5=tuple((i,D(q)) for i,q in v),campos_adicionales=())
        cs=[c(b'R',None,20),c(b'C',4,20),c(b'U',5,4),c(b'Z',5,None)]
        rs=[r(b'R',b'C',1,[(i,1) for i in range(5)]),r(b'C',b'U',2,[(0,5)]),r(b'C',b'Z',3,[])]
        for rev in (0,2):
            with self.assertRaises(ValueError):proyectar_jerarquia(cs,rs,raiz=b'R',familia=10,revision=rev)
            j=proyectar_jerarquia(cs,rs,raiz=b'R',familia=10,revision=rev,ampliar_f10=True)
            self.assertEqual(j.presupuesto.calculado,D(20));self.assertFalse(j.importacion_autorizada)
            self.assertEqual(j.relaciones[0].valores,rs[0].valores_5)
            self.assertIsNone(j.presupuesto.filas[-1].precio_nativo)
            self.assertIsNone(j.presupuesto.filas[-1].cantidad_nativa)
        rs[0].valores_5=((0,D(1)),(3,D(2)))
        with self.assertRaises(ValueError):proyectar_jerarquia(cs,rs,raiz=b'R',familia=10,revision=0,ampliar_f10=True)
        rs[0].valores_5=((0,D(1)),(3,D(1)))
        cs[1].precio_0=D(21)
        with self.assertRaises(ValueError):proyectar_jerarquia(cs,rs,raiz=b'R',familia=10,revision=0,ampliar_f10=True)

    def test_medicion_sin_acumulado_solo_si_concilia(self):
        from core.mediciones_revision_9_2 import proyectar_mediciones_92
        f=N(padre=b'C',codigo=b'U',titulo=False,cantidad_nativa=D(5),cantidad_proyectada=D(5))
        j=N(familia=10,revision=2,presupuesto=N(filas=[f]))
        def linea(n,q,acum=()):
            m=N(padre=b'C',hijo=b'U',identificador=n,ordinal=None,posicion=n,
                referencia_completa=True,dimensiones=(D(q),None,None,None),comentario=b'',fin_registro=10)
            r=N(medicion=m,indicadores=((0,1),),subtotales=(),acumulados=acum,parcial=None)
            return N(registro=r,fin_interpretado=10,expresion=None,factor=None)
        ls=[linea(1,2),linea(2,3)]
        self.assertEqual(len(proyectar_mediciones_92(j,ls).archivados),2)
        out=proyectar_mediciones_92(j,ls,ampliar_f10=True)
        self.assertEqual([x.parcial for x in out.grupos[0][1]],[D(2),D(3)])
        self.assertEqual(out.archivados,())
        for filas in ([linea(1,2),linea(2,4)],[linea(1,2,((0,D(2)),)),linea(2,3)]):
            self.assertEqual(len(proyectar_mediciones_92(j,filas,ampliar_f10=True).archivados),2)
        f.cantidad_nativa=None
        self.assertEqual(len(proyectar_mediciones_92(j,ls,ampliar_f10=True).archivados),2)

    def test_pie_textual_con_relleno_solo_lectura(self):
        from unittest.mock import patch
        from core import pie_nativo_moderno as p
        r=b'\x01PorGastosGenerales\0\x0213   \0\x03Descripcion\0\x04\x05\x05\x08\x06\x01\x00'
        with patch.object(p,'leer_indice_conceptos',return_value=N(familia=10,revision=2)),              patch.object(p,'_tablas',return_value={31:[r]}),              patch.object(p,'_registros',side_effect=lambda b,t,f:t):
            with self.assertRaises(ValueError):p.leer_pie_nativo(b'')
            self.assertEqual(p.leer_pie_nativo(b'',ampliar_f10=True).gg,D(13))


if __name__=='__main__':unittest.main()
