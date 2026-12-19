# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría coordinada, de solo lectura, de bases nativas desindexadas."""
import re
from core.certificacion_nativa_v6 import VarianteNoContrastada, exigir, auditar_v6
from core.certificacion_historica_mixta import auditar_certificaciones_mixtas
from core.economia_nativa_v24 import (
    leer_economia_v24, leer_economia_v19_catalogo, contrastar_economia_v24_bc3,
)
from core.mediciones_tblme import auditar_tablas_medicion
from core.vinculos_medicion_ic17 import (
    auditar_vinculos_medicion_ic17, contrastar_vinculos_ic17_bc3,
)
from core.lectura_dbz import leer_dbz, _registros
from core.contraste_presupuesto_ic17 import contrastar_presupuesto_ic17
from core.presupuesto_historico_mixto import contrastar_presupuesto_historico
from core.catalogo_ic17 import leer_catalogo_ic17
from core.descompuestos_obra_ic import contrastar_descompuestos_obra
from core.indice_relaciones_ic import auditar_indice_relaciones_ic
from core.documentos_conceptos_ic import auditar_documentos_conceptos_ic
from core.estructuras_alternativas_ic17 import contrastar_estructuras_alternativas_ic17
from core.proyeccion_certificaciones_nativas import (
    proyectar_certificaciones_historicas, proyectar_certificaciones_revisiones,
)


def auditar_estado_nativo(registros, *, decimales, bc3=None):
    """Conserva resultados parciales por subsistema, sin inferir ausencias.

    Los registros son pares primario/secundario de una sola instantánea.
    La precisión de medición se explicita. El BC3 opcional debe
    corresponder a esa instantánea; no se reutiliza por defecto en DBZ.
    """
    exigir(type(decimales) is int and 0<=decimales<=6,'Precisión de medición inválida.')
    economia={'estado':'ausente'}
    if b'DG_DATOSBDARQ' in registros:
        b=bytes(registros[b'DG_DATOSBDARQ'][0])
        try:
            v=int.from_bytes(b[:4],'little')
            e=leer_economia_v19_catalogo(b) if v==19 else leer_economia_v24(b)
            economia={'estado':'leida','version':v,'datos':e}
            if bc3 is not None and v==24:
                try:
                    economia['contraste_bc3']=contrastar_economia_v24_bc3(e,bc3)
                except VarianteNoContrastada as exc:
                    economia['contraste_bc3']={'estado':'pendiente','motivo':str(exc)}
        except VarianteNoContrastada as exc:
            economia={'estado':'pendiente','motivo':str(exc)}
    presupuesto={'estado':'sin_raiz_o_configuracion'}
    catalogo={'estado':'no_identificado'}
    if b'IC\x01' in registros and b'DG_DATOSBDARQ' in registros:
        try:
            primarios={k:bytes(v[0]) for k,v in registros.items()}
            if any(re.fullmatch(rb'MEDCER[ 0-9]{8}',k) for k in primarios):
                presupuesto=contrastar_presupuesto_historico(primarios)
                if bc3 is not None:
                    presupuesto['contraste_bc3']={'estado':'pendiente',
                        'motivo':'Sin par histórico BC3 contrastado para esta variante.'}
            else:
                presupuesto=contrastar_presupuesto_ic17(primarios,bc3=bc3)
        except VarianteNoContrastada as exc:
            presupuesto={'estado':'pendiente','motivo':str(exc)}
            if not any(re.fullmatch(rb'MED(?:IC_[0-9]{8}|CER[ 0-9]{8})',k) for k in primarios):
                try:
                    catalogo=leer_catalogo_ic17(primarios)
                    presupuesto={'estado':'no_aplica_catalogo'}
                    if bc3 is not None:
                        catalogo['contraste_bc3']={'estado':'pendiente',
                            'motivo':'Sin catálogo BC3 homónimo contrastado.'}
                except VarianteNoContrastada as error_catalogo:
                    catalogo={'estado':'pendiente','motivo':str(error_catalogo)}
    descompuestos={'estado':'no_aplica'}
    if presupuesto.get('filas') and presupuesto.get('capitulos'):
        try:
            descompuestos=contrastar_descompuestos_obra(primarios,presupuesto=presupuesto,bc3=bc3)
        except VarianteNoContrastada as exc:
            descompuestos={'estado':'pendiente','motivo':str(exc)}
    try:
        indice_relaciones=auditar_indice_relaciones_ic(registros,presupuesto=presupuesto,
                                                     descompuestos=descompuestos,catalogo=catalogo)
    except VarianteNoContrastada as exc:
        indice_relaciones={'estado':'pendiente','motivo':str(exc)}
    alternativas={'estado':'no_aplica'}
    if presupuesto.get('filas') and not presupuesto.get('version_mixta'):
        try:
            alternativas=contrastar_estructuras_alternativas_ic17(primarios,presupuesto=presupuesto)
        except VarianteNoContrastada as exc:
            alternativas={'estado':'pendiente','motivo':str(exc)}
    documentos=auditar_documentos_conceptos_ic(descompuestos=descompuestos,catalogo=catalogo,bc3=bc3)
    tablas=auditar_tablas_medicion(registros,decimales=decimales)
    vinculos=auditar_vinculos_medicion_ic17(registros)
    if bc3 is not None:
        try:
            vinculos['contraste_bc3']=contrastar_vinculos_ic17_bc3(vinculos,bc3)
        except VarianteNoContrastada as exc:
            vinculos['contraste_bc3']={'estado':'pendiente','motivo':str(exc)}
    cert={'estado':'sin_cabecera','periodos':None}
    if b'DG_DATCERTIF' in registros:
        # Se excluye únicamente la configuración de medición con clave
        # exacta; se conserva en 'tablas', sin interpretar como medición.
        r={k:bytes(v[0]) for k,v in registros.items()
           if (k in (b'DG_DATCERTIF',b'DG_DATOSBDARQ') or
               k.startswith((b'MEDCER',b'TBLME',b'MEDIC_')))
           and not re.fullmatch(rb'MEDIC_[0-9]{8}_CFG',k)}
        b=r[b'DG_DATCERTIF'];v=int.from_bytes(b[2:4],'little')
        try:
            if v==6:
                exigir(not any(k.startswith(b'MEDCER') for k in r),
                       'Familias de certificación simultáneas no contrastadas.')
                exigir(b'DG_DATOSBDARQ' in r,'Falta cabecera económica v24.')
                a=auditar_v6(r)
                dif=(a['diferencia'],)
            elif v==5:
                exigir(not any(k.startswith(b'MEDIC_') for k in r),
                       'Familias de certificación simultáneas no contrastadas.')
                a=auditar_certificaciones_mixtas(r)
                dif=a['diferencias']
            else:
                raise VarianteNoContrastada('Resumen de certificación no contrastado.')
            estado=('sin_periodos' if not a['periodos'] else
                    'conciliada' if all(x==0 for x in dif) else 'diferencia')
            cert={'estado':estado,'version':v,'periodos':a['periodos'],'datos':a}
        except VarianteNoContrastada as exc:
            cert={'estado':'pendiente','version':v,'periodos':None,'motivo':str(exc)}
    if cert.get('version')==5 and cert['estado'] in ('conciliada','diferencia'):
        try:
            cert['proyeccion']=proyectar_certificaciones_historicas(registros)
        except VarianteNoContrastada as exc:
            cert['proyeccion']={'estado':'pendiente','motivo':str(exc)}
    return {'economia':economia,'presupuesto':presupuesto,'catalogo':catalogo,'descompuestos_obra':descompuestos,
            'indice_relaciones_ic':indice_relaciones,'estructuras_alternativas_ic17':alternativas,
            'documentos_conceptos_ic':documentos,
            'tablas':tablas,'vinculos':vinculos,
            'certificaciones':cert,'decimales_medicion':decimales,
            'importacion_autorizada':False}


def auditar_componentes_nativos(idx, dat, *, decimales, bc3=None):
    """Valida el índice y conserva los intervalos libres externos."""
    r,reserva=_registros(idx,dat)
    return {'auditoria':auditar_estado_nativo(r,decimales=decimales,bc3=bc3),
            'reservas_externas':reserva,'importacion_autorizada':False}


def auditar_revisiones_nativas(dbz, *, decimales):
    """Audita cada instantánea DBZ sin mezclar periodos ni cantidades."""
    l=leer_dbz(dbz)
    salida=[]
    for rev in l.revisiones:
        salida.append({'revision':rev.indice,'descripcion':rev.descripcion,
                       'reservas_externas':rev.reservas_externas,
                       'auditoria':auditar_estado_nativo(rev.registros,decimales=decimales)})
    resultado={'revisiones':tuple(salida),'rvq':l.rvq,'importacion_autorizada':False}
    if len(salida)>=2 and any(r['auditoria']['certificaciones'].get('version')==6 for r in salida):
        try:
            resultado['serie_certificaciones']=proyectar_certificaciones_revisiones(l)
        except VarianteNoContrastada as exc:
            resultado['serie_certificaciones']={'estado':'pendiente','motivo':str(exc)}
    return resultado
