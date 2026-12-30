# Aritmetica especial desde los pines de CPU y memoria

Base `ad4ab1b4113d58da41ad4ef707893ad80de4f08d`. Se enlaza la ampliacion
[unnormal/infinito/cero](unnormal-special.md) con la interfaz fisica digital
completa del proyecto. No cambia ningun RTL: los80 archivos conservan los
bytes Git de la base. La nueva cobertura vive en un modo opcional del banco;
el recorrido anterior de74 comandos por anchura permanece por defecto.

## Estimulo y observaciones

Cada caso ejecuta cuatro instrucciones realmente observadas en la cola CPU:
FNINIT, FLD de temporal80, FLDCW y la ESC aritmetica de memoria. La CPU propia
publica los dos bytes de instruccion y la lectura inicial de operando. Se
conserva el grupo aritmetico y se usa ModRM sin desplazamiento; la direccion
fisica efectiva se obtiene del ciclo CPU, no de registros CPU simulados.

Tras esa captura se invierten en la memoria del banco los dos primeros bytes
de la fuente aritmetica. El resultado debe seguir usando la palabra capturada;
el resto llega mediante RQ/GT y ciclos del coprocesador. Se alternan base par
y baseFFFFF con wrap20 bits. FLDCW usa una base impar y sus dos bytes quedan
completamente cubiertos por la primera palabra observada de CPU.

Se comprueban resultado80 mediante el puerto de inspeccion real de RAM,
tag/TOP, flags, excepcion pendiente y punteros IP/DP/opcode. Antes de terminar
T4 del ultimo ciclo fisico no pueden publicarse respuesta, flags, tags/TOP ni
IRQ pendiente. La inspeccion interna del resultado esta separada de la
medicion temporal: el decodificador solo consume los pines publicos, relojes,
READY y etiquetas del estimulo. No usa estados del DUT para contar ciclos.

Se seleccionan960 entradas distintas del corpus propio de8640 con indice
`9*i+i%9`, i=0..959. PC0/2/3 aparecen320 veces cada uno; RC0/1/2/3 aparecen
240/239/241/240. Hay320 fuentes short real,320 long real,160 integer32 y160
integer16. Incluye respuestas correctas, excepciones sin mascara y fronteras
que el modelo sigue declarando no soportadas. Esa respuesta diagnostica de
no cobertura no se interpreta como una instruccion ni excepcion nativa8087.
No es una matriz cartesiana completa ni introduce respuestas de hardware.

## Configuraciones y controles

Ocho ejecuciones:8086/8088, fases de servicio3/5 o patron medio24/5 y READY
normal o variable. Son7680 casos y30720 instrucciones CPU. El reloj CPU corre
continuamente durante las esperas e inspecciones. Los modos con READY
cambian tambien su nivel entre la subida de muestreo y la bajada terminal.

Por configuracion se observan5680 ciclos fisicos en8086 o10560 en8088,
con1760 concesiones. Las transacciones, direcciones y bancos coinciden entre
perfiles de la misma anchura; cada devolucion ocurre un reloj despues de T4.
Las demoras READY no se convierten en cadencia sin esperas.

La unidad especial exacta de `4dfdac5551c5b7cc0aae95f51d2407a2211b4a2d`
debe fallar al recorrer el dominio nuevo. Dos defectos deliberados deben
fallar tambien: retirar la reutilizacion de la primera palabra CPU y perder
D al completar un resultado especial de memoria. Fallos de compilacion,
watchdog o timeout no cuentan como deteccion de un defecto funcional.

    python tools/check_pin_numeric_special.py --iverilog-bin PATH --output build/NEW

Los recibos `evidence/pin-numeric-special-*.json` ligan fuentes actuales y
congeladas, herramientas, fixtures, logs, ondas y JSON decodificados. Los VCD
se comprimen sin perdida despues de comprobar su reconstruccion; se conservan
hashes crudo/comprimido. Solo se retiran las imagenes reproducibles .vvp y
la copia cruda despues de esa comprobacion, conservando fuente y evidencias.
Se repite la regresion general de bus, incluidos40 defectos deliberados y
lint del perfil8088. La campana DOS895BAAE52AB240DF permanece intacta.

## Limites vigentes

No cambia el dominio aritmetico admitido, ni las exclusiones D/Z, pseudo-cero,
unnormal general o trascendentales. La referencia numerica es la propia
especificacion/modelo racional: esta campana demuestra su transporte y
publicacion, no la fidelidad original por contraste independiente.

Son pines digitales de modelos propios de CPU y memoria, sin CPU real ni8087
original.24/5 es una relacion de servicio, no una cualificacion48/10MHz.
Reloj nativo PCS86, flancos originales de control, calendario numerico,
electricidad, FPGA final y fit/STA siguen pendientes. No se declara candidata
fiel completa ni una nueva cifra de ocupacion.

## Seguimiento dirigido de la palabra CPU

El control inicial que deshabilita toda reutilizacion falla en la carga de
preparacion. El seguimiento adicional limita el defecto a las direcciones
aritmeticas40000/FFFFF: FLDtemp y FLDCW deben completar antes de admitir el
fallo. Dos defectos por8086/8088, cuatro rechazos, todos en una ESC aritmetica.

La relectura agrega ciclos y rompe la frontera de transferencia esperada en
el comando4. El texto de su asercion menciona T4 final, pero esta deteccion
no demuestra una publicacion anticipada respecto de los ciclos adicionales:
la topologia ya no coincide con el conteo previsto. El segundo defecto
conserva ciclos/cache hits y altera solo la palabra capturada: se detecta en
los flags del comando12. Asi la comprobacion numerica tambien distingue un
dato capturado incorrectamente sin depender de un cambio de conteo de bus.

Se reutilizan las ocho ejecuciones positivas exactas, comprobando sus fuentes,
bench, logs, fixtures y herramientas por hash. No se repiten ni se suman como
nuevas instrucciones. Solo se retira la linea de instrumentacion VCD del
bench negativo; las aserciones y estimulos funcionales coinciden byte a byte.
El recibo separado evidence/pin-word-controls-*.json conserva este seguimiento.

    python tools/check_pin_word_controls.py --baseline build/POSITIVE --iverilog-bin PATH --output build/NEW
