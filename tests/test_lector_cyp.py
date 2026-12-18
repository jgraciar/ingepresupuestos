# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas sintéticas: no distribuyen bases de precios ni archivos de terceros."""
import gzip
import struct
import unittest
from core.lector_cyp import leer_cyp, auditar_cyp_v1, FormatoCYPInvalido


def u(n, ancho=4):
    return n.to_bytes(ancho, "little")


def entrada(clave, offset, tam, tam2=0, offset2=0):
    return u(len(clave), 2) + clave + struct.pack("<III", offset, tam, tam2) + (u(offset2) if tam2 else b"")


def indice(datos, entradas, libres=(), cola=0):
    return (b"\xff\xff\x04\x00\xff\xff" + u(len(datos)) + u(len(entradas))
            + b"".join(entradas) + u(len(libres))
            + b"".join(struct.pack("<II", *x) for x in libres) + u(cola))


def contenedor(version, partes, extra=b""):
    codificacion = "cp1252" if version == 1 else "utf-16-le"
    autor="Prueba".encode(codificacion)
    b=u(version)+u(1)+u(len(autor))+autor+u(0)+u(len(partes))
    for nombre, datos in partes:
        n=nombre.encode(codificacion)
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

    def test_auditoria_v1_aislada(self):
        dat = b"ABCxyDEF"
        cola = u(1) + u(5, 2) + b"Autor" + bytes(22)
        idx = indice(dat, [entrada(b"IC01", 0, 3, 3, 5)], [(3, 2)])[:-4] + cola
        b = auditar_cyp_v1(ejemplo(1, idx))
        self.assertEqual((b.version, b.version_indice, len(b.registros)), (1, 4, 1))
        self.assertEqual(b.metadatos_indice, cola)
        self.assertEqual(bytes(b.registros[b"IC01"].secundario), b"DEF")
        self.assertEqual(auditar_cyp_v1(ejemplo(1)).metadatos_indice, b"")
        with self.assertRaises(FormatoCYPInvalido):
            leer_cyp(ejemplo(1, idx))

    def test_auditoria_v1_rechaza_corrupcion(self):
        dat = b"ABCxyDEF"
        idx = indice(dat, [entrada(b"IC01", 0, 3, 3, 5)], [(3, 2)])[:-4]
        cola = u(1) + u(5, 2) + b"Autor" + bytes(22)
        casos = [ejemplo(1, idx + cola[:-1]), ejemplo(1, idx + cola + b"x"),
                 ejemplo(1, idx + u(2)), ejemplo(1, idx + u(1) + u(0, 2) + bytes(22)),
                 ejemplo(1, extra=b"x"), ejemplo(2),
                 contenedor(1, [("a.dbd", b"a"), ("b.idx", b"b"), ("a.dat", b"c")]),
                 contenedor(1, [("a.dbd", b"a"), ("a.idx", b"b"), ("a.dat", b"c"), ("a.dat", b"c")])]
        for datos in casos:
            with self.subTest(datos=datos[:10]), self.assertRaises(FormatoCYPInvalido):
                auditar_cyp_v1(datos)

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


class BaseDirectaTest(unittest.TestCase):
    def componentes(self,version):
        dat=b"ABCxyDEF"
        clave=b"IC01"
        cab=b"\xff\xff"+u(version,2)+u(14,2)+u(len(dat))+u(1)
        if version==3:
            idx=cab+u(1)+clave.ljust(14,b" ")+struct.pack("<IIII",0,3,3,5)
        else:
            idx=cab+entrada(clave,0,3,3,5)+u(1)
        idx+=struct.pack("<II",3,2)+b"\x00\x00\x00\x00"
        return b"descriptor",idx,dat

    def test_indices_directos(self):
        from core.lector_cyp import leer_base_directa
        for version in (3,4):
            b=leer_base_directa(*self.componentes(version))
            self.assertEqual((b.version,b.version_indice),(0,version))
            self.assertEqual(bytes(b.registros[b"IC01"].principal),b"ABC")
            self.assertEqual(bytes(b.registros[b"IC01"].secundario),b"DEF")
            self.assertEqual((b.bloques_libres,b.bytes_libres),(1,2))
            self.assertEqual(b.metadatos_indice,bytes(4))

    def test_archivos_contiguos(self):
        from core.lector_cyp import leer_base_desde_dbd
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            p=Path(d)/"base.dbd"
            for ext,datos in zip(("dbd","IDX","DAT"),self.componentes(3)):
                p.with_suffix("."+ext).write_bytes(datos)
            self.assertEqual(leer_base_desde_dbd(p).version_indice,3)
            p.with_suffix(".DAT").unlink()
            with self.assertRaises(FormatoCYPInvalido):
                leer_base_desde_dbd(p)

    def test_rechaza_datos_incongruentes(self):
        from core.lector_cyp import leer_base_directa
        for version in (3,4):
            dbd,idx,dat=self.componentes(version)
            for i,d in ((idx,dat+b"x"),(idx[:20],dat),
                        (idx[:4]+b"xx"+idx[6:],dat)):
                with self.assertRaises(FormatoCYPInvalido):
                    leer_base_directa(dbd,i,d)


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


class EconomiaCYPTest(unittest.TestCase):
    def registro(self, codigo, precio, tipo=48, hijos=(), alias=b"", reservado=bytes(27)):
        from core.lector_cyp import RegistroCYP
        def campo(s):
            return u(len(s),2)+s
        datos=(u(17)+u(0)+campo(b"ud")+bytes((0,tipo,0,0,0,1,0))
               +campo(b"Resumen")+campo(b"Descripcion extensa")+bytes(5)
               +struct.pack("<d",precio)+bytes(17)+u(0)+campo(alias)+u(0)+u(len(hijos)))
        for clave,coef in hijos:
            datos+=b"\x01"+campo(clave)+b"\x00\x00\x02\x00"+struct.pack("<d",coef)+reservado
        return RegistroCYP(b"IC"+codigo,memoryview(datos),memoryview(b""))

    def test_importes_coeficientes_y_alias(self):
        from core.economia_cyp import leer_economia, conciliar_economia
        from decimal import Decimal as D
        a=leer_economia(self.registro(b"001",10))
        b=leer_economia(self.registro(b"002",2.5))
        c=leer_economia(self.registro(b"003",22.5,2,((b"001",2),(b"002",1)),b"003"))
        self.assertEqual(c.alias,b"003")
        self.assertEqual(c.descripcion,b"Descripcion extensa")
        self.assertEqual(c.componentes[0].coeficiente,D(2))
        r=conciliar_economia({x.clave:x for x in (a,b,c)})[0]
        self.assertEqual(r.estado,"conciliado")
        self.assertEqual(r.calculado,D("22.5"))

    def test_diferencias_redondeos_y_faltantes(self):
        from core.economia_cyp import leer_economia, conciliar_economia
        from decimal import Decimal as D
        a=leer_economia(self.registro(b"001",3.333))
        b=leer_economia(self.registro(b"002",6.67,2,((b"001",2),)))
        c=leer_economia(self.registro(b"003",5,2,((b"001",2),)))
        d=leer_economia(self.registro(b"004",3,2,((b"999",1),)))
        filas=conciliar_economia({x.clave:x for x in (a,b,c,d)})
        self.assertEqual([x.estado for x in filas],["redondeo total compatible","diferencia","referencias pendientes"])
        self.assertEqual(filas[1].almacenado,D(5))
        self.assertEqual(filas[1].calculado,D("6.666"))
        self.assertEqual(filas[2].faltantes,(b"IC999",))
        self.assertIsNone(filas[2].calculado)

    def test_rechazar_corrupcion(self):
        from core.economia_cyp import leer_economia, catalogar_economia
        from core.lector_cyp import RegistroCYP
        from types import SimpleNamespace
        a=self.registro(b"001",1,2,((b"002",1),))
        truncado=RegistroCYP(a.clave,a.principal[:-1],a.secundario)
        for r in (truncado,self.registro(b"002",float("nan")),
                  self.registro(b"003",1,2,((b"002",1),),reservado=b"x"*27),
                  self.registro(b"004",1,2,()),self.registro(b"005",1,48,((b"002",1),))):
            with self.subTest(clave=r.clave), self.assertRaises(FormatoCYPInvalido):
                leer_economia(r)
        validos,pendientes,grupos=catalogar_economia(SimpleNamespace(registros={a.clave:truncado}))
        self.assertFalse(validos)
        self.assertIn(a.clave,pendientes)
        self.assertFalse(grupos)


class RevisionCatalogoTest(EconomiaCYPTest):
    def base(self, *registros):
        from types import SimpleNamespace
        return SimpleNamespace(registros={r.clave:r for r in registros})

    def test_truncamiento_parcial(self):
        from core.economia_cyp import leer_economia, conciliar_economia
        a=self.registro(b"001",3.39)
        b=self.registro(b"002",0.66,2,((b"001",0.1),(b"001",0.1)))
        cs={r.clave:leer_economia(r) for r in (a,b)}
        fila=conciliar_economia(cs)[0]
        self.assertEqual(fila.estado,"truncamiento parcial compatible")
        from decimal import Decimal
        self.assertEqual(fila.calculado,Decimal("0.678"))

    def test_revision_orden_y_propagacion(self):
        from core.revision_catalogo_nativo import preparar_revision
        a=self.registro(b"001",10,16)
        b=self.registro(b"002",20,2,((b"001",2),))
        c=self.registro(b"003",5,2,((b"002",1),))
        d=self.registro(b"004",10,2,((b"003",2),))
        revision=preparar_revision(self.base(d,c,b,a))
        self.assertEqual(revision.orden_dependencias,(a.clave,b.clave,c.clave,d.clave))
        self.assertEqual(revision.bloqueados,(c.clave,d.clave))
        self.assertEqual(revision.conceptos[a.clave].familia_propuesta,"mano de obra")
        self.assertIn("dependencia con incidencias",revision.conceptos[d.clave].incidencias)
        self.assertFalse(revision.pendientes_lectura)

    def test_revision_ciclo_faltantes_y_precio_cero(self):
        from core.revision_catalogo_nativo import preparar_revision
        a=self.registro(b"001",10,2,((b"002",1),))
        b=self.registro(b"002",10,2,((b"001",1),))
        c=self.registro(b"003",10,2,((b"999",1),))
        d=self.registro(b"004",0)
        revision=preparar_revision(self.base(a,b,c,d))
        self.assertEqual(revision.bloqueados,tuple(sorted((a.clave,b.clave,c.clave,d.clave))))
        self.assertIn("ciclo o dependencia de un ciclo",revision.conceptos[a.clave].incidencias)
        self.assertIn("dependencias no disponibles",revision.conceptos[c.clave].incidencias)
        self.assertIn("precio cero: verificar disponibilidad",revision.conceptos[d.clave].incidencias)


class ConversionBC3Test(unittest.TestCase):
    def revision(self, *, precio=20, codigo=b"003", coef=2, base_precio=10):
        from core.revision_catalogo_nativo import preparar_revision
        from types import SimpleNamespace
        crear=EconomiaCYPTest().registro
        a=crear(b"001",base_precio,16)
        b=crear(codigo,precio,2,((b"001",coef),))
        c=crear(b"004",15,48)
        return preparar_revision(SimpleNamespace(registros={r.clave:r for r in (a,b,c)}))

    def test_conversion_relectura(self):
        from core.conversion_catalogo_bc3 import convertir_catalogo_bc3
        from core.bc3_importer import leer_bc3, detectar_bc3
        from pathlib import Path
        from tempfile import TemporaryDirectory
        resultado=convertir_catalogo_bc3(self.revision(),(b"IC003",),
            divisa="BRL",tipos_confirmados={16:1})
        self.assertEqual(resultado.incluidos,(b"IC001",b"IC003"))
        self.assertEqual(resultado.excluidos,(b"IC004",))
        with TemporaryDirectory() as d:
            ruta=Path(d)/"catalogo.bc3"
            ruta.write_bytes(resultado.contenido)
            datos=leer_bc3(str(ruta))
            self.assertEqual(datos["divisa"],"BRL")
            self.assertEqual(datos["conceptos"]["001"]["tipo"],1)
            self.assertEqual(datos["conceptos"]["003"]["precio"],20)
            self.assertEqual(datos["descomp"]["003"],[("001",1,2,[])])
            self.assertEqual(datos["textos"]["003"],"Descripcion extensa")
            self.assertEqual(detectar_bc3(str(ruta))["tipo"],"base")
            self.assertFalse(datos["mediciones"])

    def test_resumen_largo_adaptado_sin_perdida(self):
        from core.conversion_catalogo_bc3 import convertir_catalogo_bc3
        from core.bc3_importer import leer_bc3
        from dataclasses import replace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        rev=self.revision()
        conceptos=dict(rev.conceptos)
        resumen="Descripción completa de una unidad de obra con más de sesenta y cuatro caracteres."
        conceptos[b"IC003"]=replace(conceptos[b"IC003"],resumen=resumen)
        rev=replace(rev,conceptos=conceptos)
        with self.assertRaises(FormatoCYPInvalido):
            convertir_catalogo_bc3(rev,(b"IC003",),divisa="BRL",tipos_confirmados={16:1})
        r=convertir_catalogo_bc3(rev,(b"IC003",),divisa="BRL",tipos_confirmados={16:1},
                                adaptar_resumenes=True)
        self.assertEqual(r.resumenes_adaptados,(b"IC003",))
        with TemporaryDirectory() as d:
            ruta=Path(d)/"catalogo.bc3"
            ruta.write_bytes(r.contenido)
            datos=leer_bc3(str(ruta))
            self.assertLessEqual(len(datos["conceptos"]["003"]["resumen"]),64)
            self.assertEqual(datos["textos"]["003"],
                             "Resumen original: "+resumen+"\n\nDescripcion extensa")

    def test_conversion_rechazos(self):
        from core.conversion_catalogo_bc3 import convertir_catalogo_bc3
        casos=[
            (self.revision(),(),{16:1}),
            (self.revision(),(b"IC099",),{16:1}),
            (self.revision(),(b"IC003",),{}),
            (self.revision(precio=19),(b"IC003",),{16:1}),
            (self.revision(codigo=b"X%"),(b"ICX%",),{16:1}),
            (self.revision(precio=0.678,coef=0.2,base_precio=3.39),(b"IC003",),{16:1}),
        ]
        for rev,seleccion,tipos in casos:
            with self.subTest(seleccion=seleccion,tipos=tipos), self.assertRaises(FormatoCYPInvalido):
                convertir_catalogo_bc3(rev,seleccion,divisa="BRL",tipos_confirmados=tipos)


class AuditoriaCatalogoTest(unittest.TestCase):
    def test_auditoria_archivo_y_huella(self):
        from core.auditoria_catalogo_nativo import auditar_archivo
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        a = EconomiaCYPTest().registro(b"001", 10, 16)
        b = EconomiaCYPTest().registro(b"002", 19, 2, ((b"001", 2),))
        dat = bytes(a.principal) + bytes(b.principal)
        idx = indice(dat, [entrada(a.clave, 0, len(a.principal)),
                           entrada(b.clave, len(a.principal), len(b.principal))])
        contenido = contenedor(3, [("x.dbd", b"descriptor"),
                                    ("x.idx", idx), ("x.dat", dat)])
        with TemporaryDirectory() as d:
            ruta = Path(d) / "catalogo"
            ruta.write_bytes(contenido)
            informe = auditar_archivo(ruta)
            self.assertEqual(ruta.read_bytes(), contenido)
        self.assertEqual(informe["sha256"], sha256(contenido).hexdigest())
        self.assertEqual(informe["registros"], 2)
        self.assertEqual(informe["conceptos_interpretados"], 2)
        self.assertEqual(informe["conceptos_bloqueados"], 1)
        self.assertEqual(informe["conceptos_sin_incidencias_detectadas"], 1)
        self.assertEqual(informe["estados_economicos"]["diferencia"], 1)
        self.assertFalse(informe["autorizacion_importacion"])
        self.assertNotIn("catalogo", str(informe))

    def test_archivo_corrupto(self):
        from core.auditoria_catalogo_nativo import main
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            ruta = Path(d) / "catalogo"
            ruta.write_bytes(b"formato desconocido")
            salida, errores = StringIO(), StringIO()
            with redirect_stdout(salida), redirect_stderr(errores):
                self.assertEqual(main([str(ruta)]), 2)
            self.assertFalse(salida.getvalue())
            self.assertIn("No se pudo auditar", errores.getvalue())
            self.assertNotIn(str(ruta), errores.getvalue())


if __name__=="__main__":
    unittest.main()
