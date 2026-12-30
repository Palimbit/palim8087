# Copias exactas unnormal/cero a PC24 y PC53

Base `b09802dc55104167f78a4028d643493f2a26a825`. Se amplian FADD/FSUB,
orden inverso, destinos indexados y variantes con pop: unnormal finito no
nulo mas/menos cero verdadero puede conservar su codificacion original a
PC0 o PC2 si ya pertenece a la rejilla de precision elegida y su valor
matematico esta dentro del rango normal temporal. PC64 conserva su dominio.

## Regla y limite

El [manual Intel iAPX86/88 de agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/)
se coteja visualmente en S-17/S-18 (PDF700/701) y S-70/S-71 (PDF753/754).
La regla documentada combina entrega exacta cuando el destino representa el
resultado, anulacion de la fraccion derecha al reducir precision y
normalizacion de suma/resta determinada por el operando dominante. La
aplicacion al subconjunto exacto es una deduccion de implementacion,
no una observacion de chip ni una regla nueva de redondeo inexacto.

PC24 exige los40 bits bajos del significando ya nulos; PC53 exige los11
bajos nulos. Se conservan exponente crudo, significando, signo y etiqueta
valid, sin inventar I/D/O/U/P ni aumento de magnitud. El exponente
normalizado de trabajo debe ser al menos1. RC no modifica una copia exacta.
PC reservado, colas no nulas, diminutos, pseudo-ceros y los restantes dominios
unnormal conservan la respuesta interna de fuera de cobertura.

Solo cambia palim8087_arithmetic.sv. El selector nuevo observa40 bits,
sin alterar estados, calendarios de calculo, RAM, publicacion serial,
metadatos, acuses, bus o FNINIT. El banco de bytes agrega un parametro opcional
que selecciona cuatro casos admitidos del corpus nuevo para errores/cancel;
su perfil especial anterior y sus indices se mantienen por defecto.

## Referencia y verificacion

La referencia independiente reconstruye el valor racional y lo divide por
la unidad de la rejilla PC en el exponente crudo; requiere cociente entero.
No calcula un resultado desde la salida RTL ni usa una FPU anfitriona.
El contraste con la base exige que cada diferencia pase de fuera de
cobertura a este dominio exacto:18944 entradas primitivas y2400 de memoria.
Las17580 entradas ordinarias y el inventario previo de12480 de memoria
conservan todos sus resultados. Cargas, comparacion, especiales y modelos
anteriores de inputs permanecen identicos a la base.

La campana dedicada comprende85824 entradas primitivas,13824 secuencias de
registros y9408 secuencias de bytes. Incluye todos los ceros iniciales1..63,
colas exactas y vecinas, frontera normal/diminuto, PC/RC, ambos signos y
ordenes, variantes de destino/pop, TOP circular, controles capturados,
respuesta retenida y cancelacion durante lectura/escritura de registros.
En bytes se detiene el ultimo byte, se pausa su retirada y se comprueban
payload/tag/TOP/flags,18 fallos y22 cancelaciones por todas las fronteras de
los cuatro formatos. Denormales short/long convertidos de memoria ejercitan
las rejillas PC24/53: D sin mascara sigue siendo previa; D enmascarada se
conserva al completar la copia, sin normalizarla ni senalar P.

La unidad exacta de la base debe fallar. Once defectos deliberados deben
fallar por asercion: bits medios de ambas precisiones, omitir exactitud PC53,
admitir diminutos, normalizar la copia, perder signo de resta, inventar P,
perder D, base viva, error ignorado y cancelacion perdida. Timeouts y fallos
de compilacion no cuentan como deteccion. Los recibos separan la nueva
campana y las regresiones ordinarias, PC64, dominante-normal, bytes y bus.

Los auditores historicos se aislan: la delta PC64 usa su aritmetica posterior
exacta congelada y la delta especial usa la misma aritmetica finita congelada
a ambos lados. Asi conservan126 y172 diferencias historicas, mientras el
nuevo auditor mide solo esta ampliacion. Los recibos anteriores no se editan.

    python tools/check_unnormal_exact_pc.py --iverilog-bin PATH --output build/NEW
    python tools/audit_unnormal_exact_pc_delta.py --output build/NEW.json

## Recorrido de pines

El modo opcional --exact-zero-pc del runner de pines usa960 indices
estratificados i*9408//960 del mismo corpus de memoria, por8086/8088,
reloj continuo3/5 o24/5 y READY normal/variable. Se conservan la primera
palabra CPU posteriormente alterada en backing memory, resultado80,
flags, tag/TOP, punteros y barrera de publicacion tras T4. La politica
aritmetica exacta anterior y los defectos de primera palabra/D deben fallar.
El modo especial anterior sigue disponible y se repite como regresion;
las medidas publicas separan modelos propios de tiempos originales.

## Observacion original preparada

UZP agrega1536 entradas a la misma campaÃ±a DOS: PC24/53, seis prefijos de
ceros iniciales, dos exponentes, fraccion gruesa y vecino con un bit bajo,
signos, orden, FADD/FSUB y cuatro RC. El signo cero se distribuye con RC;
no se presenta como matriz cartesiana completa. Incluye entradas inexactas
que siguen sin implementarse para recoger sus respuestas futuras, sin
incrustar resultados ni banderas esperadas del chip.

Version15A0C08C60E4B8D5:25343 genericas mas1072 BCD,63 modulos/26415 filas.
Se conservan los24879 casos anteriores, sus IDs, codigo, CRC y datos, con el
mismo recolector ensamblador. Los transportes son de datos para reunirlos en
una unica carpeta DOS antes de P87ALL; no son discos de arranque.

Sin chip original o FPGA final identificada no se cualifican tiempos nativos,
fit/STA, area ni MHz. Esto cierra un subconjunto numerico concreto, no el
8087 completo. Restan copias inexactas PC24/53, unnormal dominante general,
empates, multiplicacion/division finita, trascendentes y los otros pendientes
del estado global.
