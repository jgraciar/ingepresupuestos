# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste documental de certificaciones IC congeladas, sin emitir ni pagar.

Solo se lee la plantilla francesa «Décompte avec retenue» comprobada. El
original PDF se conserva como evidencia separada; no corrige el histórico.
"""
from datetime import date
from decimal import Decimal as D
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import re

from core.certificacion_nativa_v6 import exigir, centimos, VarianteNoContrastada
from core.economia_nativa_v24 import leer_economia_v24
from core.persistencia_nativa_ic import releer_estado_nativo, _transaccion
from core.valorizaciones_nativas_ic import verificar_valorizaciones_nativas

MAX_PDF=10*1024*1024
_NUM=r'-?(?:\d{1,3}(?:[. ]\d{3})+|\d+),\d{2}'
_QTY=r'-?(?:\d{1,3}(?:[. ]\d{3})+|\d+),\d{1,6}'
_PCT=r'\d+(?:[,.]\d+)?'
_MESES=('janvier','février','mars','avril','mai','juin','juillet','août',
        'septembre','octobre','novembre','décembre')


def _decimal(s):
    return D(s.replace(' ','').replace('.','').replace(',','.'))


def _pct(s):
    return D(s.replace(',','.'))


def _unico(patron,texto):
    vals=re.findall(patron,texto,re.MULTILINE|re.IGNORECASE)
    exigir(len(vals)==1,'Campo del documento económico ausente o ambiguo: '+patron[:60])
    return vals[0]


def _importe(etiqueta,texto):
    return _decimal(_unico(r'^\s*'+etiqueta+r'[^\n]*?\s+('+_NUM+r')\s*$',texto))


def _tipo_importe(etiqueta,texto,antes=True):
    e=r'('+_PCT+r')\s*%\s*'+etiqueta if antes else etiqueta+r'\s+('+_PCT+r')\s*%'
    t,v=_unico(r'^\s*'+e+r'[^\n]*?\s+('+_NUM+r')\s*$',texto)
    t=_pct(t)
    exigir(0<=t<=100,'Porcentaje documental fuera de alcance.')
    return t,_decimal(v)


def _item(s):
    return '.'.join(str(int(x)) for x in s.split('.'))


def leer_texto_decompte(paginas):
    """Parser acotado: exige una portada, un único resumen y todas las líneas."""
    exigir(len(paginas)>=2,'Documento de certificación incompleto.')
    paginas=[p.replace('\xa0',' ').replace('\u202f',' ') for p in paginas]
    cabe=_unico(r'^\s*Liste de décomptes chiffrés N[º°]\s*(\d+)\s+MOIS DE ([A-ZÉÛÔÎÀÈ]+)\s+(\d{4})\s*$',paginas[0])
    resumen=paginas[-1]
    exigir(re.search(r'\bEUROS?\b',resumen,re.I),'Moneda documental en euros no acreditada.')
    cab2=_unico(r'^\s*Résumé Liste de décomptes chiffrés N[º°]\s*(\d+)\s+MOIS DE ([A-ZÉÛÔÎÀÈ]+)\s+(\d{4})\s*$',resumen)
    exigir(tuple(x.casefold() for x in cabe)==tuple(x.casefold() for x in cab2),'Número o mes incoherente en el PDF.')
    dia,mes,anio=_unico(r'^\s*,\s*le\s+(\d{1,2})\s+([A-Za-zéûôîàèÉÛÔÎÀÈ]+)\s+(\d{4})\s*$',resumen)
    exigir(mes.lower() in _MESES and mes.casefold()==cabe[1].casefold() and anio==cabe[2],'Fecha documental incoherente.')
    try: fecha=date(int(anio),_MESES.index(mes.lower())+1,int(dia))
    except ValueError as exc:raise VarianteNoContrastada('Fecha documental inválida.') from exc
    gg,imp_gg=_tipo_importe('Frais généraux',resumen)
    bi,imp_bi=_tipo_importe('Bénéfice industriel',resumen)
    iva,imp_iva=_tipo_importe('TVA',resumen,False)
    ret,imp_ret=_tipo_importe('Retenue de garantie',resumen,False)
    # La base de retención se exige explícita; otras plantillas se rechazan.
    exigir(re.search(r'Retenue de garantie\s+'+_PCT+r'\s*%\s+s/ Total des coûts directs imputables au',resumen,re.I),
           'Base de retención no contrastada.')
    coe=_pct(_unico(r"^.*Coef\. écart prix de l'offre:\s*("+_PCT+r")\s*$",paginas[0]))
    coef2,cantidad=_unico(r"^\s*Pourcentage d'écart du prix de l'offre\s*\(("+_PCT+r")\)[^\n]*?\s+("+_NUM+r")\s*$",resumen)
    exigir(0<coe<=10 and coe==_pct(coef2),'Coeficiente documental incoherente.')
    datos=dict(numero=int(cabe[0]),fecha=fecha.isoformat(),moneda_documental='EUR',gg_pct=gg,bi_pct=bi,
        iva_pct=iva,retencion_pct=ret,coeficiente=coe,
        directo=_importe('Total des coûts directs imputables au chantier',resumen),
        gastos_generales=imp_gg,beneficio_industrial=imp_bi,
        subtotal=_importe('Somme',resumen),base_imponible=_decimal(cantidad),
        iva=imp_iva,retencion=imp_ret,
        liquido_origen=_importe("Total liquide à l'origine",resumen),
        liquido_anterior=_importe('Total liquide dans décompte précédent',resumen),
        liquido_periodo=_importe('Total liquide mois actuel',resumen))
    exigir(_importe(r'Total\s*[.…]+',resumen.split('Pourcentage d\'écart du prix de l\'offre',1)[1])==datos['base_imponible'],
           'Base imponible repetida incoherente.')
    lineas={};actual=None
    for p in paginas[:-1]:
        for ln in p.splitlines():
            item=re.match(r'^\s*(\d+(?:\.\d+){2,})\s+([A-Za-z0-9_-]+)\s+\S+',ln)
            valores=re.fullmatch(r'\s*('+_QTY+r')\s+('+_NUM+r')\s+('+_NUM+r')\s*',ln)
            if item:
                exigir(actual is None,'Falta importe de una partida del PDF.')
                actual=(_item(item[1]),item[2])
            elif valores:
                exigir(actual is not None and actual not in lineas,'Línea económica sin identidad o duplicada.')
                lineas[actual]=tuple(_decimal(x) for x in valores.groups())
                actual=None
    exigir(actual is None and lineas,'Líneas del documento incompletas.')
    datos['lineas']=lineas
    return datos


def leer_pdf_decompte(contenido):
    exigir(isinstance(contenido,bytes) and 0<len(contenido)<=MAX_PDF and contenido.startswith(b'%PDF-'),
           'Se requiere un PDF de hasta 10 MB.')
    from pypdf import PdfReader
    try:
        p=PdfReader(BytesIO(contenido))
        exigir(not p.is_encrypted and 1<len(p.pages)<=100,'PDF cifrado o fuera del límite de páginas.')
        textos=[x.extract_text(extraction_mode='layout') or '' for x in p.pages]
    except VarianteNoContrastada:raise
    except Exception as exc:raise VarianteNoContrastada('No se pudo leer el PDF económico.') from exc
    exigir(sum(map(len,textos))<=4_000_000,'Texto de PDF demasiado extenso.')
    return leer_texto_decompte(textos)


def _calcular(base,gg,bi,coef,iva,ret):
    g=centimos(base*gg/100); b=centimos(base*bi/100); sub=base+g+b
    neto=centimos(sub*coef); impuesto=centimos(neto*iva/100)
    retencion=centimos(base*ret/100)
    return dict(gastos_generales=g,beneficio_industrial=b,subtotal=sub,
        base_imponible=neto,iva=impuesto,retencion=retencion,
        liquido_origen=neto+impuesto-retencion)


def conciliar_decompte(doc,nativo,anterior=None):
    """Compara todos los importes y cantidades de partidas, sin redefinir el PU.

    El líquido anterior impreso no se sustituye por una reconstrucción con
    condiciones actuales. Se muestra la diferencia hipotética por separado.
    """
    exigir(doc['numero']==nativo['ordinal'] and doc['fecha']==nativo['fecha'],
           'El PDF no corresponde al período nativo seleccionado.')
    exigir(doc['directo']==D(nativo['acumulado_nativo']) and doc['iva_pct']==D(nativo['impuesto_periodo']),
           'Importe directo acumulado o impuesto del PDF distinto del original.')
    esperadas={}
    for f in nativo['partidas']:
        codigo=bytes.fromhex(f['hijo'])
        exigir(codigo.startswith(b'IC'),'Código IC no contrastado.')
        k=(_item(f['item_original']),codigo[2:].decode('cp1252'))
        exigir(k not in esperadas,'Identidad nativa duplicada.')
        esperadas[k]=(D(f['cantidad_acumulada']),D(f['precio']),D(f['importe_acumulado']))
    exigir(set(doc['lineas'])<=set(esperadas) and
           {k for k,(q,_,m) in esperadas.items() if q or m}<=set(doc['lineas']),
           'Las partidas del PDF no coinciden con la certificación nativa.')
    precios_distintos=0
    for k,(q,pu,m) in doc['lineas'].items():
        nq,npu,nm=esperadas[k]
        exigir((q,m)==(nq,nm),'Cantidad o importe documental diferente en partida '+k[0])
        precios_distintos+=pu!=npu
    exigir(sum((v[2] for v in doc['lineas'].values()),D(0))==doc['directo'],'Total documental de partidas incoherente.')
    calc=_calcular(doc['directo'],doc['gg_pct'],doc['bi_pct'],doc['coeficiente'],doc['iva_pct'],doc['retencion_pct'])
    exigir(all(doc[k]==v for k,v in calc.items()),'El pie económico del PDF no reconcilia al céntimo.')
    exigir(doc['liquido_periodo']==doc['liquido_origen']-doc['liquido_anterior'],
           'El líquido del período no coincide con la diferencia documentada.')
    hipot=None
    if anterior:
        hipot=_calcular(D(anterior['acumulado_nativo']),doc['gg_pct'],doc['bi_pct'],
                        doc['coeficiente'],D(anterior['impuesto_periodo']),doc['retencion_pct'])['liquido_origen']
    return {**{k:v for k,v in doc.items() if k!='lineas'},'partidas_conciliadas':len(doc['lineas']),
            'pu_documental_distinto':precios_distintos,'anterior_hipotetico':hipot,
            'diferencia_anterior_hipotetico':None if hipot is None else doc['liquido_anterior']-hipot,
            'estado':'conciliado_documental','aprobacion_acreditada':False,'pago_acreditado':False}


def crear_tabla_evidencias(conn):
    if 'nativa_ic_evidencias_huella' not in {r[1] for r in conn.execute('PRAGMA table_info(proyectos)')}:
        conn.execute('ALTER TABLE proyectos ADD COLUMN nativa_ic_evidencias_huella TEXT')
    conn.execute("""CREATE TABLE IF NOT EXISTS nativa_ic_evidencias_economicas(
        id INTEGER PRIMARY KEY,
        valorizacion_id INTEGER NOT NULL REFERENCES valorizaciones(id) ON DELETE CASCADE,
        nombre TEXT NOT NULL, huella_pdf TEXT NOT NULL CHECK(length(huella_pdf)=64),
        huella_certificacion TEXT NOT NULL CHECK(length(huella_certificacion)=64),
        pdf BLOB NOT NULL CHECK(length(pdf)>0 AND length(pdf)<=10485760),
        UNIQUE(valorizacion_id,huella_pdf))""")
    for accion in ('UPDATE','DELETE'):
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_nativa_evidencia_{accion.lower()}
            BEFORE {accion} ON nativa_ic_evidencias_economicas
            WHEN EXISTS(SELECT 1 FROM valorizaciones v JOIN proyectos p ON p.id=v.proyecto_id
                        WHERE v.id=OLD.valorizacion_id)
             AND (SELECT * FROM pragma_foreign_keys)=1
            BEGIN SELECT RAISE(ABORT,'Evidencia documental congelada.'); END""")


def _serie_operativa(conn,pid):
    historicas=verificar_valorizaciones_nativas(conn,pid)
    return historicas,{r['id']:r['nativa_ic_huella'] for r in conn.execute(
        'SELECT id,nativa_ic_huella FROM valorizaciones WHERE proyecto_id=?',(pid,))}


def _contrastar_fila(f,h,huellas):
    vid=f['valorizacion_id']
    exigir(vid in h and f['huella_certificacion']==huellas.get(vid),'Evidencia sin vínculo con certificación original.')
    exigir(sha256(f['pdf']).hexdigest()==f['huella_pdf'],'PDF económico archivado alterado.')
    n=h[vid];prev=next((x for x in h.values() if x['ordinal']==n['ordinal']-1),None)
    r=conciliar_decompte(leer_pdf_decompte(f['pdf']),n,prev)
    return {**r,'nombre':f['nombre'],'huella_pdf':f['huella_pdf']}


def _filas_evidencias(conn,pid):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='nativa_ic_evidencias_economicas'").fetchone():return []
    return conn.execute("""SELECT e.* FROM nativa_ic_evidencias_economicas e JOIN valorizaciones v
        ON v.id=e.valorizacion_id WHERE v.proyecto_id=? ORDER BY e.id""",(pid,)).fetchall()


def _manifiesto(filas):
    if not filas:return None
    datos=sorted((f['huella_certificacion'],f['huella_pdf'],f['nombre']) for f in filas)
    return sha256(json.dumps(datos,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()


def verificar_evidencias_economicas(conn,pid):
    filas=_filas_evidencias(conn,pid)
    p=conn.execute('SELECT * FROM proyectos WHERE id=?',(pid,)).fetchone()
    huella=p['nativa_ic_evidencias_huella'] if p and 'nativa_ic_evidencias_huella' in p.keys() else None
    exigir(huella==_manifiesto(filas),'Manifiesto de evidencias económicas alterado o incompleto.')
    if not filas:return {}
    h,huellas=_serie_operativa(conn,pid)
    resultado={}
    for f in filas:
        resultado.setdefault(f['valorizacion_id'],[]).append(_contrastar_fila(f,h,huellas))
    return resultado


def archivar_decompte(conn,pid,val_id,contenido,*,nombre,propietario_id):
    """Acción explícita del propietario. Rechazo completo si el PDF no concilia."""
    with _transaccion(conn):
        exigir(conn.execute('SELECT 1 FROM proyectos p JOIN usuarios u ON u.id=p.usuario_id '
                'WHERE p.id=? AND p.usuario_id=? AND u.activo=1',(pid,propietario_id)).fetchone(),
               'Solo el propietario activo puede archivar evidencia económica.')
        verificar_evidencias_economicas(conn,pid)
        h,huellas=_serie_operativa(conn,pid)
        exigir(val_id in h,'Solo se admite evidencia en certificaciones nativas congeladas.')
        exigir(isinstance(contenido,bytes) and 0<len(contenido)<=MAX_PDF,'PDF fuera de alcance.')
        huella=sha256(contenido).hexdigest()
        f=dict(valorizacion_id=val_id,nombre=Path(nombre).name,huella_pdf=huella,
               huella_certificacion=huellas[val_id],pdf=contenido)
        r=_contrastar_fila(f,h,huellas)
        existente=conn.execute("SELECT * FROM nativa_ic_evidencias_economicas WHERE valorizacion_id=? AND huella_pdf=?",(val_id,huella)).fetchone()
        if existente is not None:
            return _contrastar_fila(existente,h,huellas)
        conn.execute("""INSERT INTO nativa_ic_evidencias_economicas
            (valorizacion_id,nombre,huella_pdf,huella_certificacion,pdf) VALUES (?,?,?,?,?)""",
            (val_id,f['nombre'],huella,f['huella_certificacion'],contenido))
        conn.execute('UPDATE proyectos SET nativa_ic_evidencias_huella=? WHERE id=?',
                     (_manifiesto(_filas_evidencias(conn,pid)),pid))
        return r


def consultar_economia_ic(conn,pid,val_id):
    """Observaciones de origen y evidencias; no aplica el pie ni calcula pagos."""
    h,_=_serie_operativa(conn,pid)
    if val_id not in h:return None
    n=h[val_id]
    iid=conn.execute('SELECT instantanea_id FROM nativa_ic_proyectos WHERE proyecto_id=?',(pid,)).fetchone()[0]
    dato=releer_estado_nativo(conn,iid)
    exigir(dato['coincide_auditoria_archivada'],'Archivo económico de origen no conciliado.')
    regs=dato['registros'];contexto='configuración del estado archivado; no acredita el contrato de cada período'
    if n['modo']=='revisiones_dbz_v6':
        from core.lectura_dbz import leer_dbz
        l=leer_dbz(dato['fuentes']['dbz'])
        exigir(n['ordinal']<=dato['revision'],'Revisión de certificación fuera del estado archivado.')
        regs=l.revisiones[n['ordinal']].registros
        contexto='configuración de la revisión correspondiente al período; no acredita aplicación contractual'
    cfg=None
    if b'DG_DATOSBDARQ' in regs:
        try:
            e=leer_economia_v24(bytes(regs[b'DG_DATOSBDARQ'][0]))
            cfg={'gg_pct':e.gastos_generales,'bi_pct':e.beneficio_industrial,'impuesto_pct':e.impuesto,
                 'etiqueta_impuesto':e.etiqueta_impuesto.decode('cp1252') or 'Sin etiqueta',
                 'retencion_pct':e.retencion}
        except VarianteNoContrastada:pass
    return {'numero':n['ordinal'],'fecha':n['fecha'],'importe_periodo':D(n['incremento_nativo']),
            'importe_acumulado':D(n['acumulado_nativo']),'impuesto_original_pct':D(n['impuesto_periodo']),
            'configuracion':cfg,'contexto_configuracion':contexto,
            'evidencias':verificar_evidencias_economicas(conn,pid).get(val_id,[]),
            'aviso':'Datos históricos y contraste documental; no acreditan aprobación, pago ni revisión de precios.'}

# Etiquetas comunes: informe, diálogo y exportación. Los porcentajes y los
# importes permanecen en Decimal hasta el límite de presentación.
def filas_evidencia(r):
    return [
        ('PDF original',r['nombre']),('SHA-256',r['huella_pdf']),
        ('Moneda documental',r['moneda_documental']),
        ('Partidas contrastadas',r['partidas_conciliadas']),
        ('PU impresos distintos del PU nativo',r['pu_documental_distinto']),
        ('Coste directo acumulado',r['directo']),
        ('Gastos generales (%)',r['gg_pct']),('Gastos generales',r['gastos_generales']),
        ('Beneficio industrial (%)',r['bi_pct']),('Beneficio industrial',r['beneficio_industrial']),
        ('Subtotal',r['subtotal']),('Coeficiente documentado',r['coeficiente']),
        ('Base imponible',r['base_imponible']),('Impuesto (%)',r['iva_pct']),('Impuesto',r['iva']),
        ('Retención sobre coste directo (%)',r['retencion_pct']),('Retención',r['retencion']),
        ('Líquido acumulado documentado',r['liquido_origen']),
        ('Líquido anterior documentado',r['liquido_anterior']),
        ('Líquido del período documentado',r['liquido_periodo']),
        ('Anterior hipotético con criterio de retención actual',r['anterior_hipotetico']),
        ('Diferencia anterior documentado – hipotético',r['diferencia_anterior_hipotetico']),
    ]
