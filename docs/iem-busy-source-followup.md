# FNDISI/BUSY y flanco FNINIT: contraste de originales, 2026-11-04

La contradiccion documental permanece abierta. Conservamos la politica del
manual sin cambiar RTL, validacion de cabecera ni acuses. La revision de
originales descarta una explicacion cronologica sencilla; no demuestra una
revision distinta del chip ni identifica el flanco de aborto. Base de entrada:
`b863dd77da542ae329acdfa0dbcb23cc94f8437f`, rama `main` de palim8087.

## Fuentes y alcance

| Publicacion Intel | Paginas originales revisadas visualmente | Hallazgo documentado |
| --- | --- | --- |
| [Numerics Supplement](https://mark-ogden.uk/files/intel/publications/121586-001%20The%208086%20Family%20Users%20Manual%20Numerics%20Supplement-Jul80.pdf), julio1980, 121586-001 RevA | Portada; S-27 (PDF41); S-39 (PDF53) | IEM1 no libera BUSY por excepcion pendiente; WAIT puede habilitar INT pese a IEM. INIT conserva sincronizacion y puede abortar ciclos activos. |
| [iAPX86/88 User's Manual](https://bitsavers.trailing-edge.com/components/intel/8086/1981_iAPX_86_88_Users_Manual.pdf), agosto1981, 210201-001 | Portada/fecha; S-27 (PDF710); S-39 (PDF722) | Repite ambas descripciones anteriores, sin precisar el flanco de aborto. |
| [AP-113](https://www.ardent-tool.com/CPU/docs/Intel/808x/8087/appnotes/AP-113.pdf), febrero1981 | Ademas de la revision anterior, p28 (PDF31) y p29 (PDF32) | Su apendice A atribuye a IEM la inhibicion de BUSY/INT por error y recomienda FNDISI antes de un guardado con espera para evitar bloqueo. El ejemplo repite esa justificacion. |

PDF significa pagina del archivo contando desde1. Los hashes, URLs, ediciones, metodo
y renders consultados figuran en `evidence/iem-busy-source-followup.json` y
`sources.json`. Solo referencias y hallazgos propios entran en Git; scans y derivados
quedan en consulta temporal fuera del repositorio. No se presentan como material
GPL-3.0-or-later.

**Inferencia:** el texto contrario de AP-113 no es una palabra aislada de OCR;
la instruccion de guardado depende de el. Pero el perfil BUSY retenido aparece
tanto antes como despues de esa nota. Las fechas por si solas no justifican
atribuir el desacuerdo a una transicion del silicio. Una errata documental o
una diferencia de revision siguen siendo hipotesis, sin elegir una como hecho.

En las secciones revisadas de los dos manuales no hay una onda FNINIT/READY
que identifique aceptacion interna, retirada de strobe y retorno RQGT. La
descripcion funcional de aborto no decide entre terminar un ciclo anunciado
o truncarlo. Las fuentes adicionales ya acotadas en
[la investigacion previa](fninit-abort-investigation.md) tampoco proporcionan
ese flanco. No se afirma que tal evidencia no exista en otra fuente.

## Decision de implementacion

Se mantiene IR retenido hasta borrado explicito; IEM gobierna INT y WAIT lo
puede sobrepasar; BUSY incluye actividad o IR. Es la interpretacion elegida de
los manuales de 1980/1981, **no un resultado de hardware**. No se introduce un
modo alternativo sin revision identificada y evidencia que permita seleccionarlo.

Para FNINIT se mantiene la politica conservadora existente: retirar publicacion
logica, drenar un ciclo ya anunciado respetando READY y conservar propiedad
ajena/intercambios RQGT emitidos. QS/E3 es consumo de prefetch, no aceptacion
interna del chip. No se traslada la temporizacion de RESET ni de FCLEX a FNINIT.
Los acuses de datos cancelados siguen prohibidos; un acuse interno tampoco es
un pin del 8087 que pueda localizarse directamente en una captura nativa.

## Observaciones nuevas preparadas

El grupo DOS **IEM** agrega30 casos, conservando entradas e IDs anteriores:
24 cruzan division por cero/invalid, excepcion pendiente IEM1 o enmascarada
IEM0/1, y FNDISI/NOP/FNCLEX/FNINIT; seis controles sin error prueban
FNDISI/FNENI/NOP con ambas IEM y todas las excepciones enmascaradas.

Cada cuerpo tiene31 bytes. Carga una direccion de demora entera en BX y hace
cuatro llamadas acotadas. Guarda SW/CW antes y despues en offsets0/2/4/6,
mas el centinela de dos bytes a8. No se ejecutan WAIT ni FNENI con excepcion
sin mascara pendiente. Las demoras no certifican la terminacion del silicio:
antes de interpretar un caso se comprobara su estado inicial capturado.

`tools/plan_control_observations.py` verifica el inventario y los bytes compilados,
las cuatro demoras, acciones, direcciones y limites. Ocho alteraciones deliberadas
deben rechazarse. El arnes DOS verifica los30 juegos de palabras con su stub
etiquetado sintetico: valida recoleccion y offsets, **no contesta por el chip**. El
analizador de resultados nativos sigue conservando valores brutos sin imponer las
respuestas del stub. Se prepara todo en la campana acumulativa P87ALL.

## Captura que discrimina las hipotesis

1. Confirmar excepcion/IR, IEM1 y ausencia de ejecucion ordinaria/WAIT usando
   los snapshots y la secuencia observada. Medir BUSY e INT en los pines,
   con CLK/QS y las escrituras de snapshots. BUSY retenido favorece el perfil
   de los manuales; BUSY inhibido favorece la descripcion de AP-113 para esa
   muestra. SW.B por si solo no decide el estado electrico de BUSY.
2. En un montaje preparado para controlar READY, consumir DB E3 durante un
   ciclo8087 detenido en Tw. Registrar QS, CLK, S/ALE, strobes, READY, RQGT y
   bytes realmente escritos. Un fin de strobe mientras READY aun impide
   completar normalmente discrimina contra el drenaje actual. Repetir fases;
   separar decodificacion, aborto y retorno. No deducir un flanco interno de
   una coincidencia unica ni conectar un montaje de prueba supuesto al PCS86.

La matriz emitida por el plan es una especificacion de captura, no un fixture
fisico ejecutable. Ambos veredictos nativos siguen **INCONCLUSIVE**. Revision
de chip, reloj efectivo, placa y ruta de interrupcion deben constar al medir.
No hay nueva sintesis, ocupacion, frecuencia ni cualificacion en placa.

## Validacion local y recibos

Campana `2324AB5F6DB633FB`:50 modulos,22749 filas, incluyendo1072 BCD.
El arnes sintetico completa la recogida y comprueba los30 snapshots,28
marcadores de puntero,56 escenarios del modelo parcial de batch y ocho fallos
de integridad/recuperacion. El batch no se ha ejecutado en DOS real. La carpeta
descomprimida ocupa880640 bytes en el calculo FAT12: necesita mas de un disco
de datos720KB, igual que la campana acumulativa anterior.

Regresion de control:180440 comprobaciones. Colisiones pin completas:
152 casos,283468 comprobaciones a8/12 flancos de servicio por CLK,8086/8088;
diez mutaciones rechazadas y fallo anterior de frontend reproducido. Incluyen
la prohibicion de acuses antiguos tras INIT y la preservacion del prefijo
fisicamente escrito. No cambian los fuentes RTL respecto a la base.

Recibos separados: `iem-control-suite-preservation.json`,
`iem-control-suite-runner.json`, `iem-control-native-plan.json`,
`iem-control-rtl.json` e `iem-control-collisions.json`, bajo `evidence/`.
El ZIP DOS queda en `build/iem-control-suite/P87DOS.zip`, fuera de Git.
La configuracion CI agrega el validador del plan; no se afirma una ejecucion
remota nueva. Todos los resultados anteriores son locales y sinteticos.
