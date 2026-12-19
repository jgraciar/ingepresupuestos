# Persistencia de instantáneas nativas IC — 19/12/2026

## Implementación

Se añade core/persistencia_nativa_ic.py, con archivo transaccional
en SQLite y acceso a la conexión configurada de la aplicación.
Las tablas se crean de forma idempotente al utilizar el archivo
nativo, sin sustituir el esquema de presupuestos:

- nativa_ic_instantaneas: origen, identidad, revisión, precisión,
  metadatos, modelo de contraste BC3 opcional, auditoría comprimida,
  estados de lectura y huellas.
- nativa_ic_registros: clave binaria y referencias a los bloques
  primario y secundario de cada instantánea.
- nativa_ic_fuentes: referencia a los componentes IDX/DAT/DBD
  completos o al ZIP DBZ original.
- nativa_ic_blobs: bloques originales almacenados por SHA-256,
  deduplicados sin mezclar las instantáneas o sus revisiones.

Se conserva el texto, cada magnitud Decimal y cada fecha sin
convertirlos a REAL, reduciendo la posibilidad de que un precio
alternativo o un identificador pierda precisión. La auditoría
se serializa como JSON determinista etiquetado y se comprime.
No se ejecutan clases de un documento persistido ni se usa pickle.
Los bloques binarios y los archivos originales se almacenan sin
modificarlos. La huella comprueba integridad, no autenticidad.

La identidad de una instantánea incluye origen, revisión, precisión,
manifiesto de registros, contraste y huellas de archivos fuente.
Repetir exactamente una importación retorna el mismo ID sin
reemplazar la auditoría histórica. Cambiar una revisión, magnitud,
origen o precisión no reutiliza la misma instantánea.

archivar_archivo_nativo recibe un DBD/IDX/DAT de nombre base
único (IDX y DAT obligatorios), o un DBZ. No extrae archivos
asociados de rutas indicadas dentro de un binario. El DBD
acompañante se guarda si está disponible; no se presupone que
contenga las tablas de datos. Para DBZ se conserva el contenedor
completo una vez y cada revisión como instantánea independiente.
No se aplica un único BC3 a todas las revisiones de un DBZ.

archivar_archivo_nativo_en_aplicacion utiliza core.database.get_db.
El registro se realiza mediante SAVEPOINT; no confirma ni deshace
una transacción ajena. Un fallo en una revisión revierte la serie
completa que se estaba archivando. Se pueden archivar estados
parciales y conservar registros que aún no se interpretan.

releer_estado_nativo comprueba las huellas, lee de nuevo los
registros, reproduce la auditoría y compara el resultado con el
archivado. Si un lector futuro produce otro resultado, informa
de esa diferencia sin sobreescribir la auditoría anterior. Por
defecto también verifica y devuelve los archivos fuente.

## Contraste con binarios originales

Se utilizaron los 24 tripletes DBD/IDX/DAT y 15 contenedores DBZ
que corresponden a las 56 instantáneas estudiadas de los artefactos
17240902989, 17244025091 y 17241122454. En cuatro DBD se incorporó
su modelo BC3 homónimo previamente contrastado. Se cerró la
conexión SQLite, se reabrió la base, se cotejaron cada clave y ambos
bloques con los archivos originales y se ejecutó otra vez la
auditoría. No se limitaron las escrituras al subconjunto de claves
IC y de mediciones utilizado en los análisis anteriores.

| Comprobación | Resultado |
|---|---:|
| Estados de presupuesto | 41 |
| Estados de catálogo | 15 |
| Instantáneas reabiertas y comparadas | 56 |
| Auditorías reproducidas exactamente | 56 |
| Componentes de origen recuperados byte por byte | 87 |
| Registros originales (primario/secundario) | 82768 |
| Registros del subconjunto previamente estudiado | 44226 |
| Registros adicionales conservados | 38542 |
| Bytes lógicos de los registros | 314021053 |
| Bloques y archivos únicos por huella | 23581 |
| Bytes de bloques/archivos únicos | 297786414 |
| Bytes totales de auditorías comprimidas | 5441883 |
| Diferencias de registros o fuentes | 0 |
| PRAGMA integrity_check | ok |
| PRAGMA foreign_key_check | Sin infracciones |

El espacio ocupado por la base temporal fue aproximadamente
323 MB decimales (incluye contenedores completos, bloques
desindexados, auditorías y los índices de SQLite). Las magnitudes
incluyen ocurrencias de revisiones, no obras diferentes.

Entre los registros adicionales existen familias de documentos,
gráficos y configuración; se mantienen en formato binario incluso
cuando su semántica todavía no está contrastada. La auditoría
económica y de catálogo de las 56 instantáneas mantiene su
clasificación anterior.

## Reproducción y límites

El script scripts/comprobar_persistencia_nativa_ic.py reproduce el
contraste con el índice JSON externo y los ZIP originales. Por
ejemplo, desde la raíz del repositorio:

    python -m scripts.comprobar_persistencia_nativa_ic --indice /ruta/indice.json --artefactos /ruta/artefactos --bc3-artefacto 17241122454.zip

El índice enumera source y regs, con código hexadecimal y nombres
de los archivos de bytes primario/secundario del subconjunto ya
estudiado. El script comprueba ese subconjunto y, de manera
independiente, todos los registros del archivo original. La base
temporal se elimina al terminar; no se publican los archivos de
muestra ni una copia de presupuestos de origen.

166 pruebas dirigidas superadas, trece nuevas. Se comprobó la
reapertura en disco, idempotencia, integridad, reversión de
transacciones y fallos simulados durante una revisión, además de
la llamada con conexión configurada de la aplicación sustituida
por una base de pruebas.

La persistencia de procedencia y de la auditoría no equivale a
una importación editable de proyectos: no crea partidas, recursos,
certificaciones operativas ni biblioteca. Aún falta la proyección
al modelo de presupuesto, la vinculación a proyecto y propietario,
y el punto de entrada en la interfaz. El modelo BC3 de contraste se
conserva, no el archivo BC3 binario; los originales DBD/IDX/DAT/DBZ
sí se conservan enteros. No se ejecutó una validación general
ni se fusionó main.
