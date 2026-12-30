# Infinitos de FSCALE,2026-11-06

El [manual Intel iAPX86/88 de agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/),
S-73 tablaS-27, define iguales respuestas para IC proyectivo y afin:
infinito escalado por factor finito valido conserva infinito y su signo;
un factor infinito con ST0 no nulo normal o infinito produce I. La respuesta
I enmascarada es real indefinido, conforme S-79. Con I sin mascara no se escribe.
Un NaN canonico con infinito produce I y propaga el NaN exacto, segun el texto
NaNs de S-73 y la tablaS-32 de S-79. No se fuerza quiet-bit ni se redondea.

Se admite solo infinito canonico, tagSPECIAL, y parejas coherentes del dominio
normal finito, infinito o NaN canonico. Para devolver infinito con factor normal
se mantiene el rango anterior -32768<=factor<32768 y magnitud>=1; cero se
resuelve antes por etiqueta. No se infiere que un factor normal fuera de ese
dominio sea valido por existir un infinito en ST0.

ZERO conserva prioridad antes de RAM: cero escalado por infinito sigue siendo
ese cero con signo; infinito con factor cero conserva ST0. EMPTY/SPECIAL,
denormals, unnormal, pseudoencodings, empates NaN opuestos y factores indefinidos
mantienen su exclusion. S-70 no especifica FSCALE con unnormal: no se aplica
la regla de FPREM ni se toma una FPU posterior como sustituto. Las codificaciones
no canonicas de NaN requieren aclarar el alcance del texto/tabla original.

Solo cambia numeric_slice: deteccion sobre los operandos capturados y selector
antes del rechazo de casos especiales. Se reutilizan las diez lecturas y cinco
escrituras/respuestas existentes; I sin mascara suprime publicacion. No se
adelantan flags, tags, CC ni respuesta antes de esas respuestas de RAM.
TOP/ST1/CW/DP y los otros registros permanecen intactos. IP/opcode avanzan,
CC bruto se conserva sin calificar. Ningun RTL de bus ni acuse cambia.

La matriz literal prueba6144 contextos,24 parejas y256 controles, ambos IC,
I/D con/sin mascara, PC/RC/IEM y TOP circular. Incluye retorno infinito,
indefinido, NaN/infinito, atajos cero y fronteras excluidas. El banco inspecciona
todos los80 bits de los ocho registros, tags, CW/SW, punteros, pausas/retencion
y cancelaciones compartidas. La base exacta24bc087 y ocho mutaciones compiladas
fallan por asercion, no por timeout. El perfil por pines toma96 contextos por
ocho configuraciones continuas8086/8088,3/5 o24/5, READY libre/variable;
768 casos y2304 comandos. Cabecera FRSTOR y primera palabra capturada se
comprueban antes de operar; retorno1CLK despues de T4. No son tiempos nativos.

La auditoria de modelos propios conserva exactamente77856 vectores primitivos
y todos los inputs integrados. Frente a24bc087 solo192 respuestas integradas
pasan de fuera de cobertura a las nuevas filas. El auditor acumulado frente
a9b09979 incluye352 expansiones NaN/infinito y no cambia el dominio finito.
Los recibos anteriores conservan sus fuentes y conclusiones historicas.

La campana agrega2304 filas IFX solo con inputs conocidos, sin resultados
esperados. IEM1, PC24/53/64, RC/IC/mascaras I/D, cuerpo FRSTOR/FSCALE sin WAIT
con recuperacion acotada; incluye preguntas D/pseudo/unnormal aun excluidas.
Conserva todos los casos previos y el colector ASM. No hay ejecucion PCS86.
Se mantiene la reserva16MB de resultados. Transporte y arnes interceptan toda
FPU y no proporcionan respuestas, flags ni relojes originales.

Reproducir con tools/check_scale_infinity.py, tools/check_scale_infinity_pins.py,
tools/audit_scale_infinity_delta.py, auditor acumulado audit_scale_nan_delta.py
y las regresiones numericas/EMPTY/bus/lint. Evidencias scale-infinity-*.json.
Quedan dominios originales, hardware, tiempos por instruccion, FPGA final y
fit/STA; no es una candidata fiel completa.

Correccion de preparacion DOS,2026-11-06: S-23 exige sincronizar la NEU.
Las recetas actuales son FRSTOR94 -> WAIT -> operacion. Se prueba que la imagen
entrante tiene B/IR claros y todos sus flags enmascarados; WAIT es seguro antes
de la operacion aunque I/D de esta queden sin mascara. No se agrega WAIT despues
de ella. El constructor solo permite esa excepcion de montaje de siete bytes;
el observador ejecutado requiere el WAIT y detecta su sustitucion por NOP.
Los paquetes anteriores de seis bytes no deben usarse para contraste fisico;
se conservan inmutables como historia de construccion/simulacion. La nueva
campana conserva IDs e inputs, con CRC/codigo recompilados para la sincronizacion.

Seguimiento2026-11-06: la [pareja canonica desnormal/NaN](scale-denormal-nan.md)
ya distingue D previa y D+I tras enmascarar D. Su orden se mantiene inferido,
pendiente de chip. Las restantes combinaciones D y las codificaciones no
canonicas conservan sus limites; los recibos de esta etapa no se reescriben.
