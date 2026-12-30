# FPREM parcial y bucles completos,2026-11-06

D9 F8 ya ejecuta un perfil de reduccion parcial de63 bits y permite repetir
hasta C2=0 sobre resultados normales o cero, sin restaurar entre instrucciones.
Se admite dividendo normal o unnormal normalizable, modulo normal finito y
etiquetas coherentes. ST1/TOP se conservan. Las excepciones y exclusiones previas
siguen vigentes. La seleccion del paso esta corroborada por software historico
Intel; su equivalencia con el8087 fisico aun esta pendiente.

Sean D la diferencia de exponentes normalizados, M=abs(ST1), A=abs(ST0).
Para D>=64 se usa M'=M*2^(D-63), Q=floor(A/M') y R=A-Q*M'. Se devuelve R
con signo de ST0, incluido cero negativo. El divisor propio emite64 bits de
cociente y termina: no ejecuta un resto completo de miles de ciclos a escondidas.
La normalizacion y respuesta U reutilizan el camino exacto anterior. No hay P
ni redondeo por PC/RC en la politica matematica seleccionada.

C2 se fija1 en el perfil parcial, tambien para R=0; una ejecucion posterior
completa lo limpia. Esta frontera procede de la observacion E8087 y del analisis
funcional publicado, no de una observacion fisica. El texto general S34 habla de
completar cuando R<M, sin detallar esa frontera; se conserva esa limitacion.
Los otros tres CC brutos toman los bits bajos del coeficiente Q. Se escriben
aunque su validez sea desconocida, porque una instruccion posterior puede
heredarlos; la mascara de conocimiento no puede impedir una escritura real.

El [manual Intel de agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/),
S34/S81/S98, documenta exactitud, bucle software y respuesta diminuta64 bits.
La hoja Intel205835-007,3-99, tablas4a/4b (consulta archivada en las referencias
del proyecto) fue comprobada visualmente: solo C2 queda definido en parcial y
se conserva la historia peculiar de cocientes pequenos. S98/1981 si enumera
bits Q en parcial; se mantiene la politica conservadora de conocimiento y
los bits brutos por separado. No se cambia la comparacion al contrato tardio.

Se reconsultaron en RAM la documentacion y el listado de investigacion
[8087 de Angela McEgo](https://github.com/a-mcego/granite/tree/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc),
con revisiones/SHA ya registrados: ventanaFPREM1586..1647 y selectores.
Hay controles aun opacos; el listado no se ejecuta ni se traduce a RTL.
No se importan ROM, palabras de microcodigo, decoder GPL ni tests externos.
Repositorio GPL-3.0 y derechos Intel del ROM siguen diferenciados. La exposicion
esta registrada; no se afirma un proceso no expuesto.

La pareja Intel E8087 1.3 ya analizada se ejecuta solo en VM entera:
303 observaciones de paso,287 normales coincidentes en datos/CC brutos/tags/flags;
16 diminutas,11 discrepancias retenidas. El unico paso comun entre las
hipotesis32..64 es63. Diez ceros exactos conservan signo y C2=1. Treinta y seis
cadenas adicionales, hasta521 instrucciones, contrastan resto exacto final,
C2/tags/flags; se registran aparte las discrepancias de CC pequenos con la tabla
original. Los resultados diminutos y esa historia del emulador no sustituyen
la especificacion seleccionada ni un contraste de silicio.

Pruebas propias:7232 vectores primitivos y4928 contextos completos, con todos
los bits de normalizacion, ambos signos, fronteras U y mascaras; ocho mutaciones
y la base exacta267f2a5 rechazadas. Seis cancelaciones de la ruta parcial cubren
lectura, calculo y escritura parcial, con respuesta ordinaria y U sin mascara;
la carga nueva tras INIT sobrevive al drenaje. Otros96 bucles reales recorren
3880 instrucciones hasta C2=0 sin FRSTOR intermedio, con resto final racional
independiente y dos mutaciones de historia rechazadas. Por pines:96 casos por
ocho perfiles continuos8086/8088,3/5 y24/5,READY libre/variable;768 casos/2304
comandos. Se mantienen la cabecera completa, primera palabra CPU y acuses.

La auditoria exige los mismos33064 inputs anteriores: solo4176 respuestas
antes excluidas se amplian; todas las respuestas previamente soportadas quedan
iguales. La auditoria acumulada conserva por separado160 cambios C2 de la etapa
anterior. Solo cambia remainder.sv; los otros79 RTL y el colector ASM se conservan.
No se cualifican esos contadores internos como ciclos originales ni hay fit/STA.

La campana unica agrega1008 entradas RMP:576 secuencias de1..522 iteraciones y
432 preguntas diminutas PC/RC. Son inputs94 bytes, nunca respuestas esperadas.
El codigo8086 cabe en12 bytes: FRSTOR, MOV CX,N y bucle WAIT/FPREM/LOOP; todos
los flags enmascarados e IEM1. WAIT precede cada operacion. El transporte ejecutado
comprueba9024 FPREM y cinco corrupciones COM. No es un emulador numerico ni una
prueba original. Se conservan los37743 casos previos, total38751/88 modulos.

Pendientes: confirmar paso/frontera C2 y CC originales en hardware; dividendo
D enmascarado y los bucles que lo alcancen; pseudo-ceros y divisor no normal;
erratas de cociente64^N+1/+2 y comportamiento diminuto original. Las
trascendentales, temporizacion original, FPGA final y placa no quedan cerradas
por esta mejora. Reproducir con check_remainder_partial.py,
check_remainder_loop.py, check_remainder_partial_pins.py y los auditores/sondas
FPREM homonimos; evidence/fprem-partial-*.json separa cada capa.
