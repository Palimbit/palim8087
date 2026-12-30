# Campana unica de observacion del 8087

La entrega vigente **83F993351D6AF4A7** reúne 46.367 filas en 107 módulos. Incluye los límites de F2XM1, FPATAN, FBSTP y los dos logaritmos con multiplicador cero o normal. [Paquete, configuración y recibos](pcs86-transcendental-campaign.md).

[Suma/resta exacta con dominante unnormal](unnormal-dominant-exact.md)
ya integrada para PC24/53/64, registro y memoria; inexactos/tiny/empates
conservan sus limites. Campana acumulada actual:43743 filas,98 modulos.

Actualizacion2026-11-06: campana F5A10CC33C49FBD0,41823 filas/94 modulos.
RDN agrega3072 parejas desnormal/unnormal de FPREM con D/U y PC/RC variables;
FRSTOR94 y WAIT antes de FPREM, sin WAIT tras la operacion. Son observaciones,
no respuestas originales esperadas. Las38751 filas anteriores se conservan.

Esta campana agrupa las necesidades conocidas de desarrollo para recogerlas en
una sola sesion, sin preparar el PCS86 para cada instruccion. No presupone el
modelo, revision ni frecuencia del 8087 instalado. No hay datos fisicos todavia.

Version actual preparada: `3B663234FE6D85E5`, con2304 IFX adicionales,
37743 filas incluido BCD,86 modulos. Conserva las34367 observaciones generales
y1072 BCD anteriores de9FCE2966F3BB67E7. Ver `build/scale-infinity-suite-final-b/manifest.json`.
IFX observa infinito/NaN/cero y fronteras D/unnormal/pseudo de FSCALE.
Inputs FRSTOR conocidos; sin respuesta numerica, flags ni tiempos esperados.
IEM1, WAIT solo entre FRSTOR tranquilo y operacion; ningun WAIT posterior
en la ventana de excepcion. Recuperacion acotada,16MB para resultados.
Las recetas anteriores sin ese WAIT de montaje quedan supersedidas antes de
usarlas en hardware. IDs/inputs retenidos, codigo/CRC recompilados.
El parrafo siguiente describe la version historica F4767C112A222F24:
57 modulos,14525 observaciones. Incluye los24
casos F2XM1 de control PC/RC y resultado diminuto y dos sondas adicionales
del intervalo numerico experimental y ocho sondas de P sin mascara para F2XM1
(diminuto y cero negativo, cuatro redondeos, IEM1), mas20 sondas PC/RC
en el exponente -64 y la frontera de normalizacion, ademas de72 sondas
de preparacion/reconstruccion y vecinos de0,5, mas36 sondas de semilla
y alias del coeficiente cuadratico. Los modulos se agrupan hasta256 casos
(con contador de16 bits) para seguir cabiendo en720KB,
conservando todos los casos anteriores. Sigue cabiendo en un disquete de datos720KB.

## Uso cuando sea posible

1. Descomprimir `P87DOS.zip` y copiar la carpeta `P87DOS` completa a un disco
   escribible accesible desde DOS del PCS86. Reservar **16 MB libres** para cada
   recogida. El manifiesto comprueba tambien si la carpeta completa cabe en
   un disquete **de datos** de 720 KB, contando la ocupacion FAT12; los resultados
   completos necesitan un disco con mas espacio. No es un disquete de arranque.
2. Arrancar DOS sin aplicaciones ni gestores que utilicen la FPU. Entrar en
   esa carpeta y ejecutar **`P87ALL`**. No hace falta ejecutar nada ahora.
3. Conservar **entera** la carpeta `RUN0001` creada, o el siguiente `RUNxxxx`
   disponible. Incluye todos los TXT, `SUITE.ID`, `STATUS.CSV` y `DONE.TXT`.
   No editar los datos originales. Si se interrumpe, conservar tambien los
   archivos parciales. Una nueva ejecucion elige otra carpeta, hasta 32.

El avance indica modulo actual/total. No hay duracion medida en el PCS86.
`DONE.TXT` indica fin de la recogida; no significa aprobacion numerica del
core. No se necesita desmontar el equipo. Una nota posterior con fecha,
maquina y configuracion de velocidad seleccionada ayudara a interpretar datos.

## Cobertura preparada

| Bloque | Observaciones |
| --- | --- |
| CTL | CW, PC/RC, FENI/FDISI, FNCLEX/FNINIT, TOP, consultas CU durante operaciones y cancelacion |
| REG | Transferencias, alias originales, pila vacia/llena, ocho indices, signo, FTST y FXAM |
| FMT | Enteros de 16/32/64 bits, reales de 32/64/80 bits, BCD, ida y vuelta FBLD/FBSTP, signos, extremos, clases especiales, RC y accesos pares/impares |
| ARI | Suma, resta, producto, division, variantes y pop; PC/RC, excepciones, valores especiales, normal dominante con unnormal; los 144 pares de bytes de registro basicos con los ocho TOP |
| MEM | Los 768 pares de bytes de aritmetica/comparacion de memoria y sus modos de direccionamiento de 8086 |
| CMP | Comparacion, pop doble, infinitos proyectivos/afines, NaN, denormals y unnormals |
| SPC | Siete constantes; FSQRT, FRNDINT, FXTRACT, FSCALE, FPREM y casos focalizados F2XM1 de PC/RC y resultado subnormal |
| TRN | F2XM1, FPTAN, FPATAN, FYL2X y FYL2XP1; dominios originales, ceros/igualdad en conflicto y vecinos de las 16 decisiones atan de FPTAN; salida X/Y bruta y banderas |
| EXC | Seis clases enmascaradas/sin mascara, FBSTP fuera de rango/unnormal/infinito/vacio, pila e IR despues de cambiar mascaras |
| ENV | Entorno de 14 bytes, estado de 94 bytes, restauracion, TOP/tags y retencion de registros |
| TIM | 16 muestras por operacion definida, referencia NOP y lecturas brutas del contador 0 |
| P87BCD | Las 1.072 filas originales para FBSTP, semienteros, vecinos de 80 bits y FRNDINT previo |

El manifiesto generado enumera cada entrada exacta, secuencia, CW, bytes de
memoria, longitud y CRC del registro compilado. El conjunto es sistematico,
pero no agota las combinaciones de 80 bits ni garantiza que nunca aparezca
una nueva pregunta de silicio. Casos de BCD con digitos A..F, codificaciones
no canonicas y operaciones fuera de definicion conservan observaciones brutas;
no imponen resultados de conformidad a comportamientos indefinidos. No se
incluyen opcodes reservados arbitrarios ni transcendentes fuera de dominio.

Antes de cada caso se cargan ocho anclas normales y se vacian las etiquetas
mediante FNINIT. Asi tambien se conocen las entradas de los registros vacios
cuyo contenido puede conservarse. Se precarga la pila solicitada y se limpian
las excepciones de esa preparacion antes de la instruccion bajo observacion.
Se guarda el entorno previo a FNCLEX y, despues de limpiar y enmascarar,
el estado completo: sus CW/SW posteriores **no sustituyen** al entorno previo.
Las direcciones guardadas son relativas a la carga DOS; se registra CS.

## Recogida y limites de seguridad del protocolo

Codigo original NASM `CPU 8086`, con instrucciones del 8087 original y
FNSTSW a memoria, sin asumir FNSTSW AX ni funciones de coprocesadores nuevos.
Primero verifica el patron de FNINIT/FNSTCW sin WAIT. Los casos sin mascara
mantienen IEM=1 y deshabilitan temporalmente interrupciones en la CPU; no usan
WAIT entre la operacion y FNCLEX. Restauran las banderas de CPU antes de DOS.
No instalan IRQ/NMI ni presuponen IRQ13 en estas maquinas. No ensayan el
encaminamiento electrico de INT ni interrupciones externas reales.

Las consultas sin WAIT comprueban BUSY/IR; una espera acotada agotada se anota,
se intenta FNINIT y se continua solo si se confirma la recuperacion. Un fallo
de deteccion/recuperacion o escritura detiene el lote. El programa BCD previo
trabaja siempre con excepciones enmascaradas; una salida truncada se detecta
en el analizador. Los programas inicializan la FPU, por eso se ejecutan desde
DOS, fuera de aplicaciones que necesiten conservar su estado.

TIM solamente enclava/lee el contador 0 del PIT; no cambia modo ni divisor.
Las muestras incluyen CALL, WAIT y coste de lectura. Se guardan ambos valores,
sin suponer modo 2/3, sin convertirlos automaticamente a ciclos 8087 ni MHz.
Relacion CPU/FPU, revision del chip, reloj electrico y comportamiento del bus
siguen pendientes. Tampoco se califican con estos programas el adaptador FPGA,
el arbitraje ni las colas externas del futuro core.

## Reproducir y comprobar en el ordenador de desarrollo

```
python tools/build_8087_suite.py --output build/8087-suite --nasm-bin <nasm-bin>
python tools/check_8087_suite.py build/8087-suite --unicorn-path build/suite-test-deps
python tools/analyze_8087_suite.py <RUNxxxx> --manifest build/8087-suite/manifest.json --origin "PCS86 real, fecha ..." --output build/analisis.json
```

Usar un directorio nuevo en cada construccion. NASM ensambla dos veces cada
modulo y exige identidad binaria; se conservan fuentes, includes, listado,
desensamblado, hashes de herramientas y manifiesto. El ZIP tiene orden y fecha
deterministas. COM/ZIP quedan en `build/`, fuera de Git; se versionan fuentes
y evidencia resumida. El manifiesto completo debe conservarse junto al paquete.

La comprobacion dinamica utiliza **Unicorn 2.1.4**, instalado como herramienta
local (`pip install --no-deps --target build/suite-test-deps unicorn==2.1.4`).
Ejecuta la parte entera de los COM con DOS simulado. Intercepta todas las
instrucciones FPU y sustituye respuestas deliberadamente sinteticas; acelera
los bucles de espera enteros y suministra un PIT ficticio. No usa la FPU del
anfitrion como referencia ni compara resultados de Unicorn con el 8087.
Prueba rutas de excepcion pendiente, ausencia de FPU, agotamiento de espera,
error de escritura y rechazo de archivos alterados/incompletos. Un modelo
acotado del subconjunto de BAT comprueba avance, errores, ausencia de cada COM,
carpetas ya ocupadas y ausencia de sobrescrituras. Su ejecucion en COMMAND.COM
sigue pendiente.

`synthetic-*` contiene exclusivamente datos de prueba del recolector. **Nunca
copiar esos TXT como resultados del PCS86.** La evidencia marca expresamente
`original_hardware: false`, y el analizador no certifica origen fisico.
Comprueba identificacion de suite, CRC por caso, CW, anchos de todos los
campos, duplicados, cobertura, estados del lote y marcador de finalizacion.
Permite conservar una recogida parcial con `--allow-incomplete`; no la
presenta como completa ni como aprobacion numerica.

Fuentes: documentacion Intel ya inventariada en `sources.json`, incluido el
suplemento de 1981 para dominios, formatos, alias y control. Las preguntas de
atajos FSCALE tambien registran la consulta completa al articulo de Ken
Shirriff; no se importan microcodigo, ROM ni codigo de terceros. Unicorn es
solo una dependencia de validacion del recolector: el motor conserva su GPLv2
y sus bindings sus avisos propios; no se redistribuye dentro del paquete DOS.

La campana incluye 19 observaciones adicionales de excepcion pendiente:
doce FRSTOR/FNSAVE con las seis clases y entradas B/IR inactivas o canonicas,
seis FNSTENV con captura del entorno y SW/CW posterior, y FDIV sin mascara
seguido de FNSAVE. Se mantiene IEM=1 y no se ejecuta WAIT antes de la
recuperacion del recolector; las esperas intermedias son enteras y acotadas.
Estas observaciones resuelven preguntas pendientes; no llevan respuestas
numericas ni una interpretacion supuesta del IR original.

Se anaden 60 observaciones FPTAN para las fronteras de exponente -64/-63 y
-17/-16, extremos del significando a -64, PC/RC, P sin mascara, cero con
ambos signos y faltas de pila con IM/PM combinados. Se conserva IEM=1; las
pruebas sin mascara usan la recuperacion acotada del recolector. Se guardan
ambas coordenadas, tags y estado, sin una respuesta matematica supuesta.

La fase posterior de reconstruccion reciproca agrega las combinaciones PC/RC
que faltaban de sus 22 argumentos discrepantes. Se conservan todos los casos
anteriores, sin adoptar palabras software como respuestas del chip. Para
seguir en 720 KB se agrupan hasta 512 casos por modulo: el contador ya es de
16 bits y el constructor comprueba el limite COM de 65280 bytes. El arnes
sintetico completo debe verificar tambien los modulos de 512 filas.

La campana N/D posterior conserva la fase de transferencias y agrega todas
las 256 entradas nuevas del contraste cuadratico en PC3/RC0; dieciseis se
cruzan tambien con el resto de PC0/2/3 y RC0..3. Son 432 observaciones
adicionales sin resultado de chip supuesto. El recorte software floor32
fue rechazado por la captura independiente: estas sondas contrastan los
controles pendientes, no incorporan esa hipotesis como respuesta esperada.

La fase de celdas inversas agrega las combinaciones PC0/2/3 y RC0..3 que
faltaban para trece argumentos testigo de preparacion N/D. Cinco no estaban
en la campana en PC3/RC0. Las sondas guardan resultados crudos: las
exclusiones matematicas sobre referencias software no se convierten en
respuestas esperadas del chip. Se conservan todos los casos anteriores.

El contraste de producto corto agrega 512 entradas independientes PC3/RC0,
y dieciseis (cuatro por cohorte) cruzan ademas el resto de PC0/2/3 y RC0..3.
Incluye discriminadores, fronteras de recorte a34 bits, aleatorios altos y
rejilla de exponentes. Son688 sondas nuevas sin respuestas nativas esperadas.
La semilla software supera2048 capturas, pero el control fisico y la
reconstruccion general siguen pendientes. Se conserva toda la campana previa.

La fase posterior de transferencias de factores cruza los24 argumentos
testigo (21 discrepancias y nucleos de exclusion de factores aislados) con
PC0/2/3 y RC0..3, deduplicados. Las sondas solo recogen campos crudos: el
redondeo matematico y E8087 no se adoptan como respuestas nativas esperadas.
Todos los casos anteriores permanecen.

La fase GRS completa PC3/RC0 para los2322 argumentos distintos de los ocho
corpus software previos. Agrega1512 combinaciones ausentes:412 del tramo
con factores y1100 de semilla. Los24 testigos conservan sus doce CW.
No se incorpora un resultado de E8087 o matematico como esperado del chip.

La fase de residuos emparejados agrega los430 residuos distintos en PC0/2/3
y RC0..3, deduplicados, para contrastarlos con sus440 argumentos originales.
Un residuo externo diminuto puede seguir otro camino; no se supone identidad
de estado interno. La carpeta acumulativa se transporta en dos discos de datos
720KB y se reune en disco duro para una sola ejecucion de P87ALL.

La fase IEM/FNINIT agrega un grupo independiente de30 sondas al final,
conservando las21647 entradas genericas anteriores y sus IDs. Se guardan
SW/CW antes y despues de FNDISI, NOP, FNCLEX o FNINIT con excepcion pendiente
IEM1, o con excepciones enmascaradas IEM0/1; se agregan controles de FNENI
sin error y totalmente enmascarados. Cada cuerpo31 bytes tiene cuatro demoras
enteras acotadas, sin WAIT en esa ventana. Offsets de captura: SW/CW previo0/2,
SW/CW posterior4/6, centinela8. El total generico pasa a21677, mas1072 filas BCD.
No se habilita FNENI con excepciones pendientes sin mascara.

`tools/plan_control_observations.py` verifica los bytes compilados y emite la
matriz de captura. SW.B no demuestra el estado electrico de BUSY; los resultados
DOS tampoco localizan el aborto fisico de FNINIT. Los dos puntos conservan
veredicto nativo INCONCLUSIVE. Ver [fuentes y limites](iem-busy-source-followup.md).
El arnes sintetico comprueba los30 conjuntos de snapshots sin convertir sus
valores de stub en respuestas esperadas para el analizador de datos reales.

El grupo RMS agrega seis observaciones FLDENV con flag sin mascara e IEM1,
FLDCW mask-all y FNSAVE, con demoras enteras acotadas y sin WAIT. Captura la
imagen completa94 bytes y dos de centinela. No presupone IR/BUSY nativos.
Se conservan las21677 entradas genericas anteriores y sus IDs; el conjunto
actual tiene21683 mas1072 BCD,51 modulos/22755 filas. Ver
[guardado remascarado](remasked-pending-save.md). La recogida sigue siendo
acumulativa para una sola sesion cuando sea posible.

El grupo CWT agrega16 muestras de FLDENV/FRSTOR/FNSTENV/FNSAVE quietos,64 en
total. Usa mascaras completas, memoria propia y WAIT del recolector; conserva
los valores PIT brutos sin inferir ciclos, reloj ni flanco BUSY. Guarda16/96
bytes para los dos stores. Mantiene entradas e IDs anteriores:21747 genericas
mas1072 BCD,52 modulos/22819 filas. Ver [WAIT de contexto](context-wait-and-cancel.md).

El grupo UWT agrega16 muestras de FLDCW/FNSTCW/FNSTSW quietos,48 total. Usa
mascaras completas y WAIT del recolector; captura PIT bruto y palabra/centinela
en stores. FLDCW carga CW enmascarado de memoria propia y queda registrado en
el entorno posterior. No impone ciclos, frecuencia ni bits B/reservados nativos.
Conserva entradas e IDs anteriores:21795 genericas mas1072 BCD,53 modulos y
22867 filas. Ver [WAIT/BUSY CU](cu-word-wait.md).

EIR agrega18 observaciones de FNSTENV: seis flags aislados por dos estados
enmascarados IEM0/1 y pendiente IEM1. Guarda SW previo, entorno y SW/CW
posteriores con centinela,22 bytes. Tres demoras acotadas sin WAIT ni FNENI
dentro del cuerpo; FNCLEX precede el WAIT de limpieza del recolector. No fija
IR/B/BUSY originales ni convierte la demora en prueba de finalizacion.
Conserva21813 casos genericos mas1072 BCD,54 modulos/22885 filas.
Ver [FNSTENV y controles](fnstenv-controls.md).

RST agrega42 observaciones de FLDENV/FRSTOR: seis flags aislados y conjunto
mixto, enmascarados IEM0/1 y pendientes IEM1. Cuerpos19 bytes, SW/CW despues
de cargar y centinela,6 bytes. Dos demoras acotadas; sin WAIT/FNENI dentro de
la ventana pendiente. No se supone una respuesta nativa de IR/B ni de tiempos.
Conserva21855 genericas mas1072 BCD,55 modulos/22927 filas.
Ver [restauracion y controles](restore-controls.md).

UZR agrega384 observaciones de unnormal con cero verdadero a PC64: ceros
iniciales1/32/63, dos exponentes, signos, orden, FADD/FSUB y los cuatro RC.
Entradas/codigos propios, sin valores esperados del chip ni tiempos supuestos.
Conserva22239 genericas mas1072 BCD,56 modulos/23311 filas.
Ver [unnormal y cero](unnormal-zero.md).

UZS agrega1536 observaciones de unnormal no nulo con infinito/cero verdadero:
signos, orden, FADD/FSUB/FMUL/FDIV, IC y mascaras completas o I/Z sin mascara.
IEM1, captura/recuperacion acotada sin WAIT; no hay respuesta original fijada.
PC0/2/3 y RC distribuidos, sin afirmar una matriz cartesiana de todos los modos.
UZD agrega32 entradas de denormal de memoria / ST0 cero, signos y mascaras
D/Z variadas; no fija banderas de la combinacion aun sin cualificar.
Conserva23807 genericas mas1072 BCD,60 modulos/24879 filas.
Ver [unnormal y respuestas especiales](unnormal-special.md).

## Seguimiento PC24/PC53 exacto

UZP agrega1536 entradas de suma/resta unnormal/cero a PC24/53: prefijos de
ceros1/23/24/52/53/63, exponentes LZ+1 y16383, fraccion gruesa y vecino bajo,
signos/orden y cuatro RC. Todas las mascaras e IEM puestos; cuerpo ESC de
dos bytes, observacion cruda sin resultado original esperado. Los inexactos
incluidos siguen pendientes en RTL. El validador independiente comprueba el
inventario compilado y ocho corrupciones. Version15A0C08C60E4B8D5 conserva
25343 genericas mas1072 BCD,63 modulos/26415 filas y todos los casos previos.

FPREM parcial2026-11-06: RMP agrega1008 inputs de contexto conocido,576
secuencias acotadas de1..522 iteraciones y432 preguntas diminutas PC/RC.
MOV CX,N; WAIT; FPREM; LOOP ejecuta solo instrucciones8086. Todos los flags
enmascarados/IEM1; ningun esperado numerico se agrega. Son38751 filas/88
modulos acumulados, con una sola recogida P87ALL y los casos previos intactos.
El transporte observa9024 FPREM y detecta cinco corrupciones de los COM.
