# FSCALE con fuente EMPTY,2026-11-06

Se implementa I para las etiquetas ST0/ST1 (EMPTY,VALID), (VALID,EMPTY)
y (EMPTY,EMPTY). El atajo previo ZERO conserva su prioridad: si cualquiera
es ZERO no se leen operandos ni se produce I. (EMPTY,SPECIAL) y
(SPECIAL,EMPTY) permanecen fuera de cobertura; no se presupone la prioridad
entre D de una fuente y el fallo de pila. VALID/EMPTY se refiere a etiquetas,
no a una reclasificacion del contenido retenido del registro vacio.

Intel agosto1981 S-54 lista I/O/U; S-79 tablaS-32 establece I por fuente vacia
y real indefinido si esta enmascarada. S-18 contiene la regla general de pila.
Se revisaron visualmente esas paginas del original registrado, sin importar
el manual al repositorio. La narrativa de [Ken Shirriff sobre FSCALE](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html)
se reconsulto para conservar ZERO antes de EMPTY y delimitar SPECIAL.
Hubo exposicion a microcodigo mostrado; no se copio ni tradujo. El
[manual Intel iAPX86/88 de agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/)
es la especificacion principal. No se ejecutaron PCS86 ni otro8087.

La ruta nueva captura I sin leer payloads. Si I esta enmascarada, escribe
las cinco palabras de `FFFF:C000000000000000` en ST0, espera cada respuesta
y despues publica tag SPECIAL y flags. ST1, TOP, CW y los otros registros
se conservan. Con I sin mascara no se escriben payloads y se usa la respuesta
previa a excepcion. IP/opcode avanzan; DP se conserva. IEM y el estado IR/B
siguen la politica de control seleccionada previamente, pendiente de contraste
fisico. No se inventan ciclos del8087 ni se adelantan acuses.

La matriz propia cruza4096 CW y siete pares de etiquetas:28672 casos,
4368181 comprobaciones. Incluye PC reservado para la ruta de etiquetas,
mascaras, RC, IEM/IC, TOP circular, flags previos, CC indefinidos, pausas,
respuestas retenidas y FNINIT durante escritura/retirada. Comprueba todos
los80 bits de los ocho registros y que nunca se lea un payload de entrada.
El RTL anterior falla por resultado fuera de cobertura; diez mutaciones
compiladas fallan por asercion dirigida, sin usar timeout como deteccion.

La prueba por pines usa56 contextos en ocho perfiles continuos8086/8088,
3/5 y24/5, READY libre/variable. Cada uno ejecuta FNINIT, FRSTOR y FSCALE:
1344 comandos,448 casos. Se corrompe memoria despues de capturar la primera
palabra CPU; el resultado debe seguir usando la capturada. Se inspeccionan
los ocho registros, CW/SW/TOP/tags/IP/DP y la ruta IEM. FRSTOR requiere
cabecera validada y sus ciclos completos; FSCALE de registro no adquiere bus.
La cadencia es de la simulacion propia, no una medicion de MHz o ciclos nativos.
Ondas comprimidas sin perdida conservan hashes brutos y comprimidos.

Reproducir: `tools/check_scale_empty.py`, `tools/check_scale_empty_pins.py`,
`tools/check_scale.py`, `tools/check_scale_mutations.py`, `tools/check_remainder.py`,
`tools/check_pin_bus.py` y `tools/check_lint.py`, con herramientas indicadas en
los recibos. Los resultados se conservan en `evidence/scale-empty-*.json`.

La campana DOSC20BC326CF018635 agrega1344 filas SKE y conserva las26415
anteriores:27759 filas,66 modulos. Observa siete pares, TOP0..7, PC24/53/64,
cuatro RC y mascara I, todos IEM1 con recuperacion acotada sin WAIT.
SPECIAL incluye denormal, NaN e infinito reales, correlacionados con PC para
recoger fronteras de clase; no se infiere comportamiento numerico de PC.
SPECIAL/EMPTY sigue siendo observacion bruta sin respuesta de conformidad.
El arnes DOS intercepta toda FPU; solo valida el colector, nunca el chip.
FPGA final, fit/STA, recursos y tiempos de instrucciones siguen pendientes.

Seguimiento DOS del mismo dia: `tools/check_scale_empty_transport.py` ejecuta
los tres COM SKE y verifica en sus direcciones efectivas los94 bytes de FRSTOR,
CW/SW y los ocho payloads inmediatamente antes de FSCALE. Las1344 entradas
llegan intactas. Tres corrupciones de COM (direccion, FRSTOR, FSCALE) fallan
por la asercion especifica. No se ejecuta ninguna FPU nativa: el stub no sirve
como oraculo numerico ni de tags/tiempos. No cambia el paquete DOS preparado.
El recibo `evidence/scale-empty-DOS-transport.json` identifica binarios, listados,
fuentes y biblioteca Unicorn. Los recibos anteriores conservan su snapshot de9432cb4.

Correccion de preparacion DOS,2026-11-06: S-23 exige sincronizar la NEU.
Las recetas actuales son FRSTOR94 -> WAIT -> operacion. Se prueba que la imagen
entrante tiene B/IR claros y todos sus flags enmascarados; WAIT es seguro antes
de la operacion aunque I/D de esta queden sin mascara. No se agrega WAIT despues
de ella. El constructor solo permite esa excepcion de montaje de siete bytes;
el observador ejecutado requiere el WAIT y detecta su sustitucion por NOP.
Los paquetes anteriores de seis bytes no deben usarse para contraste fisico;
se conservan inmutables como historia de construccion/simulacion. La nueva
campana conserva IDs e inputs, con CRC/codigo recompilados para la sincronizacion.
