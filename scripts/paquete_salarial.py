#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Preparar, verificar, instalar y restaurar paquetes salariales. No publica.

La clave privada debe ser un PEM Ed25519 cifrado; se solicita su contraseña
de forma interactiva, nunca mediante argumentos de la línea de comandos.
La clave pública se proporciona por un canal de confianza independiente.
"""
import argparse
from getpass import getpass
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))

from cryptography.hazmat.primitives import serialization
from core.paquetes_salariales import (
    crear_paquete, leer_paquete, PaqueteSalarialInvalido)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    comandos=parser.add_subparsers(dest="accion",required=True)
    crear=comandos.add_parser("crear")
    crear.add_argument("--version",required=True,type=int)
    crear.add_argument("--publicado",required=True)
    crear.add_argument("--clave-privada",required=True,type=Path)
    crear.add_argument("--salida",required=True,type=Path)
    crear.add_argument("catalogos",nargs="+",type=Path)
    verificar=comandos.add_parser("verificar")
    verificar.add_argument("--clave-publica",required=True,type=Path)
    verificar.add_argument("paquete",type=Path)
    instalar=comandos.add_parser("instalar")
    instalar.add_argument("paquete",type=Path)
    restaurar=comandos.add_parser("restaurar")
    restaurar.add_argument("version",type=int)
    comandos.add_parser("versiones")
    args=parser.parse_args()
    try:
        if args.accion=="crear":
            if args.salida.exists():
                raise ValueError("La salida ya existe.")
            if len(args.catalogos)>200:
                raise ValueError("Demasiados catálogos.")
            archivos={}
            for p in args.catalogos:
                if p.name in archivos:
                    raise ValueError("Nombre de catálogo repetido.")
                with p.open("rb") as f:
                    archivos[p.name]=f.read(4*1024*1024+1)
            clave=serialization.load_pem_private_key(
                args.clave_privada.read_bytes(),getpass("Contraseña de la clave privada: ").encode("utf-8"))
            paquete=crear_paquete(archivos,args.version,args.publicado,clave)
            with args.salida.open("xb") as f:
                f.write(paquete)
            print("Paquete firmado. No instalado ni publicado.")
        elif args.accion=="verificar":
            clave=serialization.load_pem_public_key(args.clave_publica.read_bytes())
            p=leer_paquete(args.paquete,clave)
            print(f"Firma verificada. Versión {p.version}, {p.referencias} referencias.")
            print(f"Huella de clave: {p.clave_id}")
            print(f"SHA-256 del paquete: {p.sha256}")
            print("La autenticidad del emisor no sustituye al cotejo documental.")
        else:
            from core import config
            from core.almacen_salarial import abrir_almacen_local
            from core.salarios_territoriales import catalogo_territorial_versionado
            almacen=abrir_almacen_local(config.USER_DATA_DIR/"salarios_paquetes")
            if args.accion=="versiones":
                activo=almacen.activo()
                for p in almacen.versiones():
                    print(f"{p.version} | {p.publicado} | {p.sha256}"
                          +(" | activa" if activo and p.sha256==activo.sha256 else ""))
                if activo is None:
                    print("Sin paquete activo.")
            else:
                base=catalogo_territorial_versionado(incluir_paquete=False)
                if args.accion=="instalar":
                    with args.paquete.open("rb") as f:
                        p=almacen.instalar(f.read(16*1024*1024+1),base)
                else:
                    p=almacen.restaurar(args.version,base)
                print(f"Paquete activo: versión {p.version}, SHA-256 {p.sha256}.")
                print("No se han modificado presupuestos ni exportaciones anteriores.")
    except (OSError,ValueError,TypeError) as e:
        print(f"Operación rechazada: {e}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
