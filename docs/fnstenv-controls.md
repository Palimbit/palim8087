# FNSTENV y fronteras de control sin hardware

Se amplia la cualificacion de FNSTENV con flags registrados enmascarados e
IR=0, conservando el RTL de la base
`7234ed57c1efc443a24c855a78506c966bd11b89` integro. No se encontro un fallo
de implementacion en este dominio. Los acuses y los tiempos digitales no cambian.
FNSTENV con IR pendiente sigue excluido del perfil admitido; su rechazo es
una limitacion del proyecto, no el comportamiento atribuido al 8087 original.

## Reglas documentadas y contradiccion pendiente

El [iAPX86/88 User's Manual de Intel, agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/),
S-40/S-41, describe guardar CW/SW/tags/punteros y despues poner las seis mascaras,
conservando IEM. El entorno corresponde al estado anterior al enmascarado.
Debe terminar antes de otra instruccion8087. S-40 describe FNCLEX y S-27 las
interrupciones. Se reconsultan visualmente esos tres originales ya registrados;
hashes, paginas y custodia en `evidence/fnstenv-source-review.json`.

S-41 garantiza que el WAIT posterior no queda esperando indefinidamente porque
FNSTENV enmascara las excepciones. S-27 describe IR/BUSY retenidos hasta borrado
explicito y enumera CLEX/SAVE/INIT. La primera frase puede indicar una excepcion
especifica de FNSTENV, una inhibicion separada o una imprecision documental;
no decide que ocurre exactamente con IR, SW.B y los pines.
La consulta adicional de indices no aporto una onda original que lo resolviera.
No se traslada una respuesta de una FPU posterior ni se altera FLDCW para
resolverlo por semejanza. Las hipotesis continuan abiertas.

El contraste posterior de E8087 en VM registró 48 entornos. En los 24
con IR y B activos antes de FNSTENV, ambos bits se retienen en el estado
software después de enmascarar las seis excepciones. Se conserva el CW
anterior en la imagen guardada. La medida física de WAIT, BUSY e INT
sigue abierta. La regresión ordinaria de pines pasa 192 escenarios y
detecta tres alteraciones, incluido un acuse de escritura adelantado.
[Recibo conjunto](../evidence/transcendental-boundaries-20261119.json).

## Pruebas funcionales nuevas

El modo FNSTENV_ONLY de los tres bancos existentes conserva su recorrido
anterior por defecto. Reutiliza helpers y fixtures GPL-3.0-or-later propios; no importa CPU,
microcodigo ni vectores de silicio. Las reglas esperadas provienen del contrato
documentado y las imagenes se construyen antes de ejecutar la instruccion.

| Capa | Casos y resultado |
|---|---|
| Palabras/secuenciador | 1458 combinaciones IR=0: todos los pares flags/mascaras sin flag desenmascarado (3^6), ambas IEM;481590 checks incluyendo24 rechazos acotados de IR pendiente |
| Bytes/memoria compartida | 28 guardados con seis flags aislados y conjunto mixto, ambas IEM/alineaciones;392 fallos, uno por cada byte, y448 cancelaciones por frontera;1769847 checks |
| Pines8086/8088 | 192 casos entre8/12 pasos de servicio por CLK:112 guardados/WAIT y80 cancelaciones;1609472 checks |

Se comparan CW anterior, flags, CC, TOP, tags, punteros y su validez, los40
limbs fisicos incluidos registros marcados vacios y el prefijo de memoria.
El enmascarado espera al ultimo dato aceptado y a la retirada habilitada;
una respuesta diagnostica retenida no prolonga BUSY. IEM se conserva.
Tras FNSTENV se verifican FNENI/FNDISI con flags ya enmascarados y FNCLEX,
sin generar pendientes nuevos ni cambiar punteros. Durante el guardado,
los controles siguientes esperan; INIT conserva su via de cancelacion.

Los fallos del backend no aplican mask-all ni inventan excepciones8087.
Conservan prefijo, estado anterior y cuarentena hasta INIT: politica de nuestra
interfaz, no un pin de error del chip. Las cancelaciones de pines se decodifican
desde prefetch con READY, grant y retirada pausados; la FLD1 posterior y sus
cinco limbs sobreviven al drenaje antiguo. Los acuses se comprueban en el
flanco real de aceptacion y tras T4, sin adelantarlos para pasar la prueba.

Once mutaciones de palabras/bytes y tres de pines fallan por assertions,
incluidos enmascarado temprano, IEM alterado, snapshot ya enmascarado o sin
flags, READY ignorado, acuse temprano y cancelacion perdida. La mutacion que
permite escribir FNSTENV pendiente valida el limite del proyecto, no una regla
del chip. Pasan tambien los recorridos anteriores de los bancos modificados.

## Observaciones originales preparadas

P87ALL agrega18 casos EIR: cada flag aislado con IEM0/1 enmascarado y pendiente
IEM1. Cuerpo29 bytes: FLDENV, demoras enteras acotadas, SW previo, FNSTENV,
SW/CW posteriores. No ejecuta WAIT ni FNENI dentro de la ventana pendiente;
el recolector hace FNCLEX antes de su WAIT de limpieza.

La captura22 bytes contiene SW previo a0, entorno14 bytes a2, SW posterior a16,
CW posterior a18 y centinela a20. El validador comprueba instrucciones, offsets,
mascaras y demoras, rechazando ocho corrupciones. El arnes sintetico verifica
recoleccion; su stub no modela mask-all de FNSTENV y no es respuesta esperada
del silicio. Los analizadores nativos conservan los datos brutos.

La demora no demuestra terminacion del original: antes de interpretar hay que
verificar SW previo, cabecera almacenada y snapshots finales. SW.B tampoco
sustituye una captura de BUSY/INT. Se prepara la pregunta sobre un WAIT seguro
como requisito de un montaje instrumentado, sin ejecutar ese WAIT potencialmente
bloqueante en estas sondas DOS.

Version `9893F82F95C8F538`:21813 genericas mas1072 BCD,54 modulos/22885 filas.
Paquete `build/fnstenv-suite/P87DOS.zip`, fuera de Git. Se conserva cada caso
anterior con ID/codigo/CRC/hash y el binario BCD. Sin ejecucion fisica ni nueva
ocupacion, frecuencia, fit o bitstream. Sigue pendiente el solapamiento CU/NEU
completo, la temporizacion original y el flanco nativo de aborto FNINIT.

    python tools/check_fnstenv_controls.py --iverilog-bin PATH --output build/NEW
    python tools/check_fnstenv_pins.py --iverilog-bin PATH --output build/OTHER

Recibos `evidence/fnstenv-*.json`; CI incorpora ambos runners sin afirmar una
ejecucion remota.
