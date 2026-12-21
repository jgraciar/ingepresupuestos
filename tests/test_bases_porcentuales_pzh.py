# SPDX-License-Identifier: GPL-3.0-or-later
"""Variantes de cálculo documental sin modificar cantidades nativas."""
from decimal import Decimal as D
from types import SimpleNamespace as N
import unittest

from core.contraste_bases_porcentuales_pzh import contrastar_bases_porcentuales
from core.lector_cyp import FormatoCYPInvalido


def datos(filas, precio_padre='0', *, precio_padre_bc3=None):
    """(código, clase, precio nativo, precio BC3, cantidad nativa, cantidad BC3)."""
    def d(x):return None if x is None else D(x)
    conceptos=[N(codigo=b'P',unidad=b'u',resumen=b'Partida',precio=d(precio_padre),
                 campos_previos=((2,b'\x05'),))]
    rs=[]
    p=precio_padre if precio_padre_bc3 is None else precio_padre_bc3
    cs=[b'~C|P|u|Partida|'+str(p).encode()+b'|']
    ds=[]
    for i,(k,cl,p,pb,q,qb) in enumerate(filas):
        k=k.encode()
        # Clase 9 con unidad ud también puede representar porcentaje.
        conceptos.append(N(codigo=k,unidad=b'ud',resumen=k,precio=d(p),
                           campos_previos=((2,bytes([cl])),)))
        rs.append(N(padre=b'P',hijo=k,orden=len(filas)-i,cantidad_presupuesto=d(q),campos={}))
        cs.append(b'~C|'+k+b'|ud|'+k+b'|'+str(pb).encode()+b'|')
        ds.extend((k,b'1',str(qb).encode()))
    bc=b'~V|S|FIEBDC-3/2002|\n'+b'\n'.join(cs)+b'\n~D|P|'+b'\\'.join(ds)+b'\\|\n'
    return conceptos,rs,bc


class BasesPorcentualesTest(unittest.TestCase):
    def contrastar(self,filas,p,**kwargs):
        return contrastar_bases_porcentuales(*datos(filas,p),**kwargs)

    def test_prefijos_porcentajes_encadenados_y_orden_bc3(self):
        r=self.contrastar([
            ('A1',8,'100','100','1','1'),
            ('B1',6,'50','50','1','1'),
            ('A%P',9,'10','10','1','.1'),
            ('A%Q',9,'5','5','1.1','.05'),
            ('%TOTAL',9,'2','2','1.655','.02'),
            ('AJUSTE',9,'1','1','.01','.01')], '168.82')
        # A%Q incluye A%P; %TOTAL incluye ambos porcentajes y B1.
        x={a.hijo:a for a in r['relaciones']}
        self.assertEqual((x[b'A%P'].base,x[b'A%Q'].base,x[b'%TOTAL'].base),
                         (D(100),D(110),D('165.50')))
        self.assertEqual(x[b'AJUSTE'].estado,'cantidad_conciliada')
        self.assertEqual(r['grupos'][0].total_hipotesis,D('168.82'))
        self.assertEqual(r['grupos'][0].estado,'conciliada')
        self.assertEqual(r['grupos_orden_distinto'],1)
        self.assertFalse(r['importacion_autorizada'])

    def test_precision_tres_cantidad_dos_precio_y_parcial(self):
        filas=[('A',8,'13.2','13.2','.594','.594'),
               ('%P',9,'3','3','.0784','.03'),
               ('%Q',9,'6','6','.08070000000000001','.06')]
        r=self.contrastar(filas,'8.56')
        a,b,c=r['relaciones']
        self.assertEqual((a.parcial_hipotesis,b.parcial_hipotesis,c.base,c.parcial_hipotesis),
                         (D('7.84'),D('.23'),D('8.07'),D('.49')))
        self.assertEqual(r['grupos'][0].estado,'conciliada')
        otro=self.contrastar(filas,'8.56',decimales_cantidad=4)
        self.assertEqual(otro['relaciones'][-1].estado,'porcentaje_base_no_conciliada')
        self.assertIsNone(otro['grupos'][0].total_hipotesis)

    def test_empate_de_redondeo_con_ruido_binario(self):
        r=self.contrastar([('A',8,'14.25','14.25','1','1'),
                           ('%P',9,'45','45','.14249999999999998','.45')],'20.69')
        self.assertEqual(r['relaciones'][1].cantidad_nativa,D('.14249999999999998'))
        self.assertEqual(r['relaciones'][1].cantidad_hipotesis,D('.1425'))
        self.assertEqual(r['relaciones'][1].parcial_hipotesis,D('6.44'))
        self.assertEqual(r['grupos'][0].estado,'conciliada')

    def test_precio_nativo_redondeado_antes_del_producto(self):
        r=self.contrastar([('A',8,'79.441','79.44','1','1'),
                           ('%P',9,'30','30','.7944','.3')],'103.26')
        self.assertEqual(r['relaciones'][0].precio_nativo,D('79.441'))
        self.assertEqual(r['relaciones'][1].parcial_hipotesis,D('23.82'))
        self.assertEqual(r['grupos'][0].estado,'conciliada')

    def test_ausencia_preservada_y_condiciones_propagadas(self):
        r=self.contrastar([('A1',8,None,'0','1','1'),
                           ('A%P',9,'10','10',None,'.1'),
                           ('B1',8,'5','5',None,'0'),
                           ('%Q',9,'2','2','0','.02')],'0')
        a,b,c,d=r['relaciones']
        self.assertIsNone(a.precio_nativo)
        self.assertIsNone(b.cantidad_nativa)
        self.assertIsNone(c.cantidad_nativa)
        self.assertEqual(b.estado,'porcentaje_base_cero_cantidad_ausente')
        self.assertEqual(c.estado,'cantidad_ausente_bc3_cero')
        self.assertEqual(d.base,D(0))
        self.assertEqual(set(d.condiciones),{'precio_nativo_ausente_bc3_cero',
            'cantidad_porcentual_ausente_base_cero','cantidad_nativa_ausente_bc3_cero'})
        self.assertEqual(r['grupos'][0].estado,'conciliada_condicionada')

    def test_error_no_contamina_prefijo_ajeno_pero_bloquea_global(self):
        r=self.contrastar([('A1',8,'10','10','1','2'),
                           ('B1',8,'50','50','1','1'),
                           ('B%P',9,'10','10','.5','.1'),
                           ('%Q',9,'2','2','.55','.02')],'0')
        a,b,c,d=r['relaciones']
        self.assertEqual(a.estado,'cantidad_no_conciliada')
        self.assertEqual(c.estado,'porcentaje_base_conciliada')
        self.assertEqual(d.estado,'base_incompleta')
        self.assertIsNone(r['grupos'][0].total_hipotesis)

    def test_tasa_clase_y_diferencia_no_ieee_rechazadas(self):
        for clase,qn,qb,estado in ((8,'.1','.1','tasa_o_naturaleza_no_conciliada'),
                                 (9,'.1','.11','tasa_o_naturaleza_no_conciliada'),
                                 (9,'.10001','.1','porcentaje_base_no_conciliada')):
            r=self.contrastar([('A',8,'10','10','1','1'),
                               ('%P',clase,'10','10',qn,qb)],'11')
            self.assertEqual(r['relaciones'][1].estado,estado)
            self.assertIsNone(r['relaciones'][1].parcial_hipotesis)

    def test_precio_diferente_y_padre_no_ajustado(self):
        r=self.contrastar([('A',8,'10','10','1','1')],'20')
        self.assertEqual(r['grupos'][0].estado,'precio_padre_distinto_de_suma')
        self.assertEqual(r['grupos'][0].total_hipotesis,D(10))
        r=self.contrastar([('A',8,'10','11','1','1')],'10')
        self.assertEqual(r['relaciones'][0].estado,'precio_no_conciliado')
        self.assertIsNone(r['grupos'][0].total_hipotesis)

    def test_identidad_y_relaciones_ambiguas_rechazadas(self):
        cs,rs,bc=datos([('A',8,'10','10','1','1')],'10')
        for c,r,b in ((cs+[cs[-1]],rs,bc),
                      (cs,rs+[rs[0]],bc),
                      (cs,rs,bc.replace(b'|ud|A|',b'|ud|Otro|'))):
            x=contrastar_bases_porcentuales(c,r,b)
            self.assertEqual(x['estados_grupos'],{'grupo_no_univoco':1})
            self.assertFalse(x['relaciones'])

    def test_factor_sin_contraste_y_precision_invalida(self):
        cs,rs,bc=datos([('A',8,'10','10','1','1')],'10')
        rs[0].campos={13:D('1.01')}
        r=contrastar_bases_porcentuales(cs,rs,bc)
        self.assertEqual(r['relaciones'][0].estado,'factor_no_contrastado')
        for val in (True,-1,9,None):
            with self.assertRaises(FormatoCYPInvalido):
                contrastar_bases_porcentuales(cs,rs,bc,decimales_cantidad=val)


if __name__=='__main__':unittest.main()
