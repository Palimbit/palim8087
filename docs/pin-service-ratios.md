# Reloj continuo, fases y preparacion de FRSTOR

Base `c018cb09c4c35a1f56dfd178989e51ea13fbafae`. Se caracteriza el perfil
digital de pines del coprocesador con reloj CPU continuo y relaciones de
servicio variables. No se modifica una CPU, un core de PC o un generador de
reloj de placa. Los MHz originales del 8087 instalado en el PCS86 siguen
desconocidos; esta prueba no decide si comparte reloj con la CPU.

## Cambio de preparacion

La primera palabra de payload de FRSTOR ya puede prepararse con el resultado
combinacional de la comprobacion completa de la cabecera fisicamente
capturada. Usa el prefijo de12 bytes realmente acusados mas la ultima palabra
registrada en T4; nunca pines AD vivos ni una cabecera parcial. Esperar ademas
al registro de veredicto de rechazo hacia perder el anuncio en la subida de
T4 si solo habia un paso de servicio desde la bajada anterior.

Solo cambia `memory_header_validated` en `palim8087_numeric_memory_slice.sv`:
se conserva `header_candidate && preview_supported` y se retira la espera de
`header_checked` de esta autorizacion positiva de preparacion. La salida de
rechazo sigue exigiendo su veredicto registrado y se conserva durante pausas.
No cambian estados, RAM, acuses, errores, admision logica HEADER ni publicacion
de tags/CW/SW/punteros. No se lee payload sin validar la cabecera completa.

Los dos limites afectados del banco son el FRSTOR normal y el de cabecera
pendiente capturada; ambos en la frontera direccion base+12 -> base+14.
La base conserva valores correctos pero incurre en6 o7 relojes en esos dos
intervalos cuando la fase baja tiene un solo paso. Ahora ambos quedan a4.
El resto de transacciones y la devolucion RQ/GT conservan su orden y cadencia.

## Reloj del banco y correccion de su observador

`pin_slice_tb` conserva el modo anterior por defecto: tareas que producen
subidas/bajadas con3/5 pasos. Las tareas auxiliares pueden insertar pasos
administrativos fuera de una fase; ese modo no prueba por si solo un reloj
CPU libre de estiramientos. El nuevo modo opcional `FREE_RUNNING_CLOCK=1`
genera los enables continuamente desde el flanco opuesto del reloj de servicio,
incluso durante esperas/inspecciones del banco. El estimulo espera sus fases.
Se capturan los mismos datos y permanecen los74 comandos funcionales.

PHASE_COUNT, START_PHASE y dos patrones de8 bytes permiten repetir hasta
ocho pares alto/bajo positivos. El perfil24/5 usa pares (2,3),(1,4),(2,3),(1,4),
(2,2), con todas sus cinco fases iniciales. El decodificador de ondas exige
las distancias exactas en cada flanco, no solo el promedio.

Se corrige tambien una carrera del banco al pausar el primer rechazo. La
observacion se fija en `tick`, justo despues de ver el veredicto, antes de
que la tarea que lo contiene complete otras fases. Se exige que la cabecera
ya haya terminado fisicamente, que no se anuncie valida y que la CPU aun no
haya recibido la devolucion. El monitor original sigue comprobando el
veredicto registrado, cabecera completa,12 bytes acusados durante pausa,
metadata intacta y devolucion un reloj despues de T4.

Cuatro parejas con reloj por tareas reproducen el fallo de la asercion antigua
en el banco exacto de la base y pasan en el actual. Todos los pines/controles
publicos coinciden estrictamente antes del instante del fallo y las salidas
del DUT coinciden en ese instante. El test corregido continua entonces y puede
iniciar la siguiente fase en ese mismo timestamp. No es un defecto RTL de datos
ni se oculta cambiando el esperado de la cabecera.

## Matriz y resultados

Pasos de servicio alto/bajo por periodo CPU, para8086 y8088:

| Perfil continuo | Fases iniciales | Cadencia sin esperas actual | Frontera FRSTOR de la base |
| --- | ---: | --- | --- |
| 3/5,4/8,2/4,2/3,1/3,2/2,1/2 | 1 cada uno | 4 relojes | 4 relojes |
| 3/1 | 1 | 4 relojes | Dos intervalos de6 |
| 1/1 | 1 | 4 relojes | Dos intervalos de7 |
| Patron medio24/5 | Las5 | 4 relojes | No se extrapola de las fases de la base no repetidas |

Son28 configuraciones continuas completas:74 comandos cada una,413 ciclos
fisicos/52 concesiones en8086 y772/52 en8088, identico orden de direcciones,
direccion de transferencia y BHE. Se conserva devolucion un reloj tras T4 en
las52 concesiones, incluidas17 cabeceras rechazadas por anchura. Los intervalos
con READY o servicio detenido se separan de la cadencia sin esperas.

Se agregan56 configuraciones con READY variable sobre la misma matriz y128
configuraciones de64 patrones originales de1..8 pares alto/bajo, por ambas
anchuras. Semilla de patrones `8087C10C`, pasos1..4 y fase inicial registrada.
READY usa una secuencia LFSR propia, con una subida CPU forzada lista cada
siete relojes para acotar las esperas. La semilla cero ejercita ese limite;
Las paradas READY explicitas del banco tienen prioridad sobre esa generacion.
la otra semilla y las de los patrones varian READY tambien entre la subida
de muestreo y la bajada terminal. Solo se aplican esperas a los ciclos del
coprocesador: los dummy reads del modelo CPU conservan su contrato original.

Las212 configuraciones actuales completan15688 comandos con el mismo orden
fisico. La cadencia4 se cualifica en las28 configuraciones sin esperas. En
las de READY, solo se evalua donde hay intervalos realmente sin espera; si no
hay ninguno el campo queda null, sin contarlo como una medicion aprobada.
Se exige observar muestras READY bajas y terminaciones donde READY ya bajo
despues de una muestra valida. Un defecto que usa READY vivo en vez de la
muestra de subida debe ser rechazado por el observador de ondas.

La comparacion RTL exacta de la base se repite en seis configuraciones:3/5,
3/1 y1/1 por dos anchuras. En3/5 todas las ondas publicas son identicas a las
actuales. En3/1 y1/1 se conservan datos, orden, ciclos y concesiones, mientras
las dos fronteras pasan de6/7 a4. Dos mutaciones de preparacion/RAM conservan
el banco funcional pero producen intervalos5/6; la medicion publica las rechaza.
Seis corrupciones sinteticas ejercitan el observador: anuncio, T4, READY,
devolucion anticipada, fases solapadas y espaciado incorrecto.

La referencia consume solo reloj/enables, READY, pines de direccion/control,
RQ/GT y etiquetas del estimulo. No usa estados del DUT para calcular los
intervalos. Los checks funcionales de la cabecera y los acuses siguen en el
banco, separados de esa medicion. Fuentes/bench derivado, herramientas,
fixtures, logs, VCD y JSON decodificados quedan congelados y ligados por hash.
Los VCD nuevos se conservan en gzip sin perdida, con SHA del contenido crudo
y del archivo comprimido y comprobacion de descompresion. Las imagenes .vvp
reproducibles se retiran tras cada caso confirmado; fuentes y logs permanecen.

    python tools/check_pin_ratios.py --iverilog-bin PATH --output build/NEW

Los recibos `evidence/pin-ratios-*.json` conservan tambien las regresiones de
bus, restauracion, colisiones y lint. Ninguna regla matematica o peculiaridad
de la FPU cambia; la campana DOS895BAAE52AB240DF permanece intacta.

## Limites de velocidad y fidelidad

El promedio24/5 corresponde matematicamente a48/10. Si una futura integracion
usa48MHz de servicio y10MHz de reloj de bus, esa es la relacion simulada; no
se han ajustado esos MHz en una FPGA. La escala temporal del simulador no es
una medida de frecuencia ni de margen de setup/hold. El reloj del coprocesador
original, los calendarios numericos, CDC, pads, reset y presupuestos de placa
siguen pendientes. Los enables de entrada se suponen estables al muestrear.

No se declara una razon minima universal, ni que cualquier fase arbitraria
funcione, ni una candidata completa. Se verifican exactamente los patrones,
fases, datos y pausas retenidos, con un perfil CPU/memoria propio; faltan
ondas independientes de CPU/chip y una FPGA final identificada para fit/STA.
