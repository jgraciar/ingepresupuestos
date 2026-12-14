# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas sintéticas: no distribuyen bases de precios ni archivos de terceros."""
import gzip
import struct
import unittest
from core.lector_cyp import leer_cyp, FormatoCYPInvalido


def u(n, ancho=4):
    return n.to_bytes(ancho, "little")


def entrada(clave, offset, tam, tam2=0, offset2=0):
    return u(len(clave), 2) + clave + struct.pack("<III", offset, tam, tam2) + (u(offset2) if tam2 else b"")


def indice(datos, entradas, libres=(), cola=0):
    return (b"\xff\xff\x04\x00\xff\xff" + u(len(datos)) + u(len(entradas))
            + b"".join(entradas) + u(len(libres))
            + b"".join(struct.pack("<II", *x) for x in libres) + u(cola))


def contenedor(version, partes, extra=b""):
    autor="Prueba".encode("utf-16-le")
    b=u(version)+u(1)+u(len(autor))+autor+u(0)+u(len(partes))
    for nombre, datos in partes:
        n=nombre.encode("utf-16-le")
        b+=u(len(datos),8 if version==3 else 4)+u(len(n))+n+datos
    return gzip.compress(b+extra)


def ejemplo(version, idx=None, extra=b""):
    dat=b"ABCxyDEF"
    if idx is None:
        idx=indice(dat,[entrada(b"IC01",0,3,3,5)],[(3,2)])
    return contenedor(version,[("C:\\origen\\ejemplo.dbd",b"descriptor"),
        ("ejemplo.idx",idx),("ejemplo.dat",dat),("informe.txt",b"ignorado")],extra)


class LecturaCYPTest(unittest.TestCase):
    def test_versiones_y_bloques_libres(self):
        for version in (2,3):
            b=leer_cyp(ejemplo(version))
            self.assertEqual(b.version,version)
            self.assertEqual(b.descriptor,b"descriptor")
            self.assertEqual(b.bytes_datos,8)
            self.assertEqual(b.bloques_libres,1)
            self.assertEqual(b.bytes_libres,2)
            r=b.registros[b"IC01"]
            self.assertEqual(bytes(r.principal),b"ABC")
            self.assertEqual(bytes(r.secundario),b"DEF")
            with self.assertRaises(TypeError):
                b.registros[b"otro"]=r

    def test_rechazar_huecos_solapamientos_y_limites(self):
        dat=b"ABCxyDEF"
        casos=[
            indice(dat,[entrada(b"IC01",0,3,3,5)]),
            indice(dat,[entrada(b"IC01",0,4,3,5)],[(3,2)]),
            indice(dat,[entrada(b"IC01",0,9)]),
            indice(dat,[entrada(b"IC01",0,3),entrada(b"IC01",3,5)]),
            indice(dat,[entrada(b"IC01",0,8)],cola=1),
            indice(dat,[entrada(b"IC01",0,8)])[:-1],
        ]
        for idx in casos:
            with self.subTest(idx=idx), self.assertRaises(FormatoCYPInvalido):
                leer_cyp(ejemplo(3,idx))

    def test_contenedores_invalidos(self):
        for datos in (b"no gzip",ejemplo(3)[:-2],ejemplo(3,extra=b"x"),ejemplo(4),
            contenedor(2,[("a.dbd",b"a"),("b.idx",b"b"),("a.dat",b"c")]),
            contenedor(2,[("a.dbd",b"a"),("a.idx",b"b"),("a.dat",b"c"),("a.dat",b"c")])):
            with self.subTest(datos=datos[:10]), self.assertRaises(FormatoCYPInvalido):
                leer_cyp(datos)
        with self.assertRaises(FormatoCYPInvalido):
            leer_cyp(ejemplo(2),limite=16)


class RelacionesCYPTest(unittest.TestCase):
    @staticmethod
    def bloque(superiores=(), inferiores=(), extension=b""):
        def grupo(claves):
            return b"\xff\xff\xff\xff\x00"+u(len(claves))+b"".join(u(len(k),1)+k for k in claves)
        return grupo(superiores)+grupo(inferiores)+extension

    def base(self, padre, hijo):
        dat=padre+hijo
        entradas=[entrada(b"IC01",0,0,len(padre),0),
                  entrada(b"IC02",0,0,len(hijo),len(padre))]
        return leer_cyp(contenedor(3,[("x.dbd",b"descriptor"),
            ("x.idx",indice(dat,entradas)),("x.dat",dat)]))

    def test_relaciones_y_extension(self):
        from core.relaciones_cyp import reconstruir_grafo
        b=self.base(self.bloque(inferiores=(b"IC02",)),
                    self.bloque(superiores=(b"IC01",),extension=b"\x00\xaa"))
        g=reconstruir_grafo(b)
        self.assertEqual(g.relaciones,((b"IC01",b"IC02"),))
        self.assertEqual(g.con_extension,(b"IC02",))
        self.assertEqual(g.conceptos[b"IC02"].extension,b"\x00\xaa")
        self.assertEqual(g.no_reciprocas,())

    def test_relaciones_incompletas(self):
        from core.relaciones_cyp import reconstruir_grafo
        b=self.base(self.bloque(inferiores=(b"IC02",)),b"")
        with self.assertRaises(FormatoCYPInvalido):
            reconstruir_grafo(b)
        g=reconstruir_grafo(b,exigir_reciprocidad=False)
        self.assertEqual(g.no_reciprocas,((b"IC01",b"IC02"),))
        self.assertEqual(g.sin_bloque,(b"IC02",))

    def test_rechazar_referencias_invalidas(self):
        from core.relaciones_cyp import reconstruir_grafo, leer_relaciones
        for claves in ((b"IC99",),(b"IC01",),(b"IC02",b"IC02"),(b"TD01",)):
            with self.subTest(claves=claves), self.assertRaises(FormatoCYPInvalido):
                reconstruir_grafo(self.base(self.bloque(inferiores=claves),self.bloque()))
        for b in (b"",self.bloque()[:-1],b"error"+self.bloque()):
            with self.assertRaises(FormatoCYPInvalido):
                leer_relaciones(b)


class CabecerasCYPTest(unittest.TestCase):
    def registro(self, relleno=b"", unidad="M²", resumen="Instalación"):
        from core.lector_cyp import RegistroCYP
        def texto(s):
            b=s.encode("cp1252")
            return u(len(b),2)+b
        datos=u(17)+u(2)+u(7)+u(8)+texto(unidad)+b"\x00\x30\x00\x00\x00\x01\x00"+relleno+texto(resumen)+b"\x99\x00"
        return RegistroCYP(b"IC0001",memoryview(datos),memoryview(b""))

    def test_variantes_de_cabecera(self):
        from core.cabeceras_cyp import leer_cabecera
        for relleno in (b"",b"\x00\x00"):
            c=leer_cabecera(self.registro(relleno))
            self.assertEqual((c.codigo,c.unidad,c.resumen),(b"0001","M²","Instalación"))
            self.assertEqual(c.identificadores,(7,8))
            self.assertEqual(c.variante,len(relleno))
            self.assertEqual(bytes(c.resto),b"\x99\x00")

    def test_diagnostico_de_registros_no_reconocidos(self):
        from core.cabeceras_cyp import catalogar_cabeceras,leer_cabecera
        from core.lector_cyp import RegistroCYP
        from types import SimpleNamespace
        r=self.registro()
        malo=RegistroCYP(b"IC0002",r.principal[:15],memoryview(b""))
        base=SimpleNamespace(registros={r.clave:r,malo.clave:malo})
        validos,pendientes=catalogar_cabeceras(base)
        self.assertEqual(tuple(validos),(b"IC0001",))
        self.assertEqual(tuple(pendientes),(b"IC0002",))
        for r in (self.registro(unidad="X"*65),self.registro(resumen=""),malo):
            with self.assertRaises(FormatoCYPInvalido):
                leer_cabecera(r)


if __name__=="__main__":
    unittest.main()
