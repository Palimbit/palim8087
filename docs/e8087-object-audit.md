# E8087: comprobacion pasiva del formato y la interfaz

Esta pagina describe la fase pasiva anterior. El estado posterior de
custodia, analisis de seguridad, enlace y ejecucion software esta en
[el banco de referencia](e8087-reference-runner.md). Los recibos de esta
pagina se conservan como evidencia historica; sus limites no se reescriben.

Se han leido **en RAM** tres objetos del archivo de Mark Ogden, sin guardar
sus originales, desensamblar instrucciones o ejecutarlos. Los recibos nuevos
son `evidence/e8087-object-audit.json` y `evidence/omf16-check.json`; el registro
anterior `e8087-reference-lead.json` conserva el estado de la busqueda previa.

## Identidad de los bytes consultados

| Objeto del catalogo | Bytes | Registros con encuadre/checksum validos | Modulos |
| --- | ---: | ---: | ---: |
| E8087 1.1 | 20782 | 176 | 1 |
| E8087 1.3 | 21136 | 178 | 1 |
| E8087.LIB 1.3 | 1825 | 69 | 6 |

Cada SHA-256 completo queda fijado en el recibo y en el auditor. La suma de
control interna y los rotulos de version/copyright son comprobaciones de
consistencia; no autentican los bytes como un original Intel ni equivalen
a una comprobacion de seguridad o fidelidad numerica.

## Formato e interfaz observados

La [especificacion Intel 121748-001, 8086 Relocatable Object Module Formats](https://archive.decromancer.ca/bitsavers.org/pdf/intel/ISIS_II/121748-001_8086_Relocatable_Object_Module_Formats_Nov81.pdf)
permite separar cabeceras, nombres, segmentos, simbolos, datos y fixups. El
inspector propio analiza un subconjunto OMF de 16 bits con limites expresos;
no importa un parser externo ni extrae el algoritmo aritmetico.

Ambos E8087 tienen siete segmentos declarados, incluyendo uno vacio, y
publican doce nombres INT20..INT31. El segmento de clase AQMCODE declara
14948 bytes en 1.1 y 15156 en 1.3. Ambos contienen 37 registros de fixups
todavia sin interpretar. No tienen un punto de entrada de programa listo
para lanzar como un COM/EXE de DOS.

La biblioteca 1.3 publica INIT87 e INITFP. Junto al runtime 1.3 hay 27
nombres publicos y sus 18 dependencias por nombre tienen proveedor. Esto
no verifica compatibilidad de tipos, seleccion de modulos, enlace, direccion
de carga o convenio de llamada. Los valores absolutos y direcciones publicas
se registran como metadatos; no se ejecutan como instrucciones.

Hay datos de inicializacion solapados: el inspector cuenta 340 y 360 eventos
de byte solapado en los runtimes 1.1 y 1.3. No se ocultan ni se declaran
corrupcion automaticamente. Se distingue cobertura de direcciones de numero
de escrituras. Los valores solapados y sus reglas de enlace siguen pendientes.

## Inspector y comprobaciones propias

`tools/inspect_omf16.py` comprueba encuadre, checksum, indices, longitudes,
limites de datos y metadatos de nombres/segmentos. Para LIDATA calcula el
tamano expandido sin materializar el codigo. Limita la recursion a 17,
el tamano declarado a 1 MiB y el inventario a un perfil acotado. No aplica
fixups ni carga, exporta o ejecuta las cargas utiles de los objetos.

```text
python tools/check_omf16.py --output build/e8087-format-research-20261030/check.json
python tools/audit_e8087_objects.py --output build/e8087-format-research-20261030/audit.json
```

Pasan 256 comprobaciones sinteticas con datos inventados del proyecto:
truncamientos y alteraciones de cada byte, indices de uno/dos bytes,
limites de segmentos, repeticion/nesting, solapamientos, biblioteca y
separacion de modulos. La inspeccion posterior abarca 423 registros de los
tres objetos fijados, con todos los checksums validos. Las pruebas no usan
respuestas aritmeticas del software Intel ni del 8087.

## Alcance para FPTAN y siguiente trabajo

Esto concreta una posible referencia software adicional, pero aun **no
elige los controles del RTL**. Faltan conservar los originales segun la
politica de custodia, documentar derechos/seguridad, interpretar fixups y
solapamientos, verificar la inicializacion y preparar un entorno de prueba.
No se ejecutara un objeto sin comprobar su seguridad.

Si se obtiene un contraste numerico, seguira identificado como resultado
de una version concreta del emulador, separado de las capturas del chip.
La version 1.3 no se toma como verdad por ser posterior; tampoco se asume
que ambas revisiones reproduzcan todas las peculiaridades del 8087 fisico.
FPTAN numerico sigue fuera de la ISA. No se cambia RTL, P87ALL ni la entrega
al PCS86; no hace falta repetir las pruebas RTL previas en esta fase.
