# Transferencias de magnitud con cola GRS

`palim8087_grs_shift` conserva una magnitud de 68 bits cuyo bit cero es una
cola OR. Es un bloque reutilizable, independiente del secuenciador y de los
controles originales de cada instruccion. No selecciona los redondeos de FPTAN,
no calcula su pareja final y no atribuye flags arquitectonicos a una transferencia.

Contexto documental: Intel Numerics Supplement 1980 S-17, ya consultado, y
[analisis de FPTAN de Shirriff](https://www.righto.com/2026/09/8087-tangent-cordic.html),
reconsultado el 30 de octubre de 2026. La distincion entre temporales de 64 bits
y la ruta GRS no resuelve todos los controles internos. Se conserva la exposicion
previa al listado comentado; no se afirma un proceso sin exposicion. El RTL y
las pruebas son nuevos, originales GPL-3.0-or-later, derivados de aritmetica de intervalos,
sin importar codigo, palabras ROM, microprogramas o vectores de otro proyecto.

## Contrato numerico

Si S=0, word es un entero exacto en la unidad que decida el llamador. Si S=1,
el valor pertenece al intervalo abierto (word&~1, (word&~1)+2). La unidad y el
exponente no estan en este bloque. Bit 67 es una cifra de magnitud/overflow,
no un signo; los signos del numero real se conservan fuera del desplazador.

A derecha se aplica por flanco:

    next = {0, word[67:2], word[1] OR word[0]}

Cada resultado conserva exactamente la clase GRS de todos los valores del
intervalo inicial escalados. Para distancias de 67 o mas, cualquier entrada
no nula queda en 1: solo se conserva que hay una cola positiva. La distancia
de solicitud es de ocho bits; 128 y 255 no se truncan ni envuelven a cero.

A izquierda, con S=0, los bits son literales y se puede desplazar mientras
no se pierda bit 67. Perderlo rechaza la transferencia con unsupported y word=0.
Con S=1 y distancia positiva se rechaza al capturar: al duplicar el intervalo,
una unica palabra GRS no puede representar exactamente todos sus nuevos bits.
No se elige arbitrariamente el punto medio ni se promociona sticky a R/G.
La copia de distancia cero conserva incluso S=1; cero tambien se copia.

Este rechazo es deliberadamente estricto para una interfaz que debe devolver
una **palabra GRS exacta**. El empaquetador puede, en cambio, resolver algunos
redondeos finales tras normalizar una cola incierta cuando esa incertidumbre
queda por debajo de los bits decisivos. No es una contradiccion: entregar una
palabra intermedia exacta exige mas informacion que decidir una salida final
de menor precision. No se amplian sus limites en esta fase.

## Servicio y composicion comprobada

Se captura solo cuando request_ready y request_valid coinciden. Una respuesta
retenida bloquea nuevas capturas salvo que se drene en ese mismo flanco. La
captura y el avance requieren step_enable; el drenaje puede ocurrir pausado.
INIT tiene prioridad y cancela la operacion o respuesta retenida.

El contador excluye la captura. Copia, cero o izquierda ambigua responden con
cero flancos. Derecha no trivial usa min(distancia,67). Izquierda exacta usa la
distancia pedida o termina en el primer bit perdido. Estas cifras describen
el servicio serial elegido; **no son ciclos del chip ni medidas de frecuencia**.

La regresion usa fracciones con colas positiva remota, 1/2, 1, 3/2 y remota
del extremo superior. Incluye todos los desplazamientos 0..255 sobre patrones
con cada bit, complementos, extremos y aleatorios reproducibles. Verifica
tambien protocolos, cambios de las entradas en vuelo e INIT en cada etapa.

Un segundo banco conecta la salida con el empaquetador existente. Al mover
la palabra n posiciones a derecha suma n al ancla, y al moverla a izquierda
resta n: el numero real se conserva. La referencia cuantiza directamente el
valor de entrada de cada testigo, sin volver a simular el desplazamiento ni
normalizacion del RTL. Contrasta datos, tags y las indicaciones numericas
inexact/magnitude_increased en PC 24/53/64, cuatro RC y ambos signos; PC reservado
y transferencias ambiguas permanecen unsupported. Esas indicaciones no son
por si solas los flags que debe publicar una instruccion original.

Resultado local: 75776 vectores del desplazador y 102080 de composicion;
9390152 comprobaciones RTL en total y once mutaciones detectadas. Los certificados
racionales cubren 153880 testigos del desplazador y 52876 cuantizaciones directas.
Se aceptan 22044 transferencias finales del segundo banco. Son simulaciones
y calculos propios, no capturas del 8087. No hay sintesis ni nueva ocupacion.

Ejecutar con una carpeta build nueva:

    python tools/check_grs_shift.py --iverilog-bin <bin> --output build/<nombre>

Los logs retienen los avisos conocidos de Icarus sobre sensibilidad ampliada
de always_comb del redondeador compartido; compilacion y simulacion terminan
correctamente. Verilator estricto comprueba el nuevo bloque y todos los casos
existentes. Las pruebas antiguas de ISA se reutilizan, no se repiten ni suman.

Siguiente: seleccionar y cualificar las transferencias, escalas, sumas y
restas de la reconstruccion original. El instrumento de intervalos sigue
mostrando 934 parejas ambiguas en su conjunto anterior; esta fase no cambia
ese numero ni lo convierte en una salida fisica. FPTAN numerico sigue pendiente.
La campana P87ALL ya preparada no se modifica ni requiere otra preparacion.

Continuacion: [suma/resta y reconstruccion conservadora](grs-reconstruction.md).
El controlador de rotaciones ya existe; no se han cualificado con ello los
controles originales ni sus transferencias a los registros temporales de 64 bits.
