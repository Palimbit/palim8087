# FPATAN sin giros e igualdad — 2026-12-08

Se incorpora `EXPERIMENTAL_FPATAN_NO_ROTATION`, deshabilitada por
defecto y subordinada a `EXPERIMENTAL_FPATAN_TINY`. Admite normales
positivos: PC24 raw d15 B<A y d16–23; PC53 raw d15 B<A y d16–63;
X=Y en PC24, PC53 y PC64. Las demás rutas de FPATAN conservan sus
guardas y una configuración ordinaria sigue sin activar estas
ampliaciones. No se habilitan todavía formatos especiales ni U
PC24/53. La opción nueva tiene prioridad sobre la antigua
`EXPERIMENTAL_FPATAN_PC53_FIXED` cuando coinciden.

## Reutilización del productor

El comparador restaurador obtiene primero el bit entero de B/A.
El mismo divisor emite otros 66 bits sin sticky, de modo que
Q=floor(B*2^66/A) conserva la escala bruta aunque B<A.

- PC24: C=Q>>40. Se resta una celda; si C>0x5555555 se limpia el bit
  impar de la palabra; se normaliza en su rejilla final, incluyendo
  los dos préstamos que cruzan los límites de significando.
- PC53: se conserva Q55=Q>>11. El mismo producto serial calcula
  N=floor(Q55*(Q>>36)/2^(56+2*(d−15))). La corrección es
  K=ceil(N*Q55/(12*2^63+N)). Se produce exponente 16381−d y
  significando ((Q55−K)>>3)<<7. No se normaliza esta palabra ni se
  cambia su etiqueta VALID respecto de E8087. El multiplexor del
  cuadrado comparte el desplazador con el productor PC64.
- En d≥31, N es cero por cota: Q<2^67 y los dos factores tienen
  menos de 56 y 31 bits, producto <2^87; el desplazamiento ya es
  al menos 88. Se omiten ambos productos y la división correctora.
- Para X=Y se usa la palabra extendida observada
  3FFE:C90FDAA22168C235 (π/4), P y C1 raw=0. No depende de RC
  ni precisión. Los operandos deben seguir siendo normales positivos.

Los estados REDUCED_INTEGER y REDUCED_PACK reutilizan el divisor
y el dato de respuesta. EQUAL_PACK entrega la constante por el
mismo productor. El secuenciador no inicia el divisor aritmético
redundante; las cinco escrituras y el compromiso final de etiqueta,
TOP, P/C1 e interrupción se conservan. La ruta más corta no se
presenta como temporización original: sólo se miden flancos de
servicio, aún pendientes de calibrar con el chip.

## Regresiones

18.711 registros de unidad (3.429.155 comprobaciones), incluyendo
las observaciones E8087 1.3 del [modelo sin giros](fpatan-reduced-vectoring.md)
y el extremo X=Y. Se verifica el instante de respuesta, su retención
y la cancelación, con 68 flancos habilitados (PC24/PC53 d≥31),
180 (PC53 d15..30) y uno (constante X=Y). Las latencias son del
productor, no de la instrucción completa ni del 8087 original.

4.726 registros de secuenciador con y sin C1 (1.868.336
comprobaciones cada uno). 13.985 registros PC53 de las antiguas
bandas y regiones hasta 63 también pasan en dos configuraciones:
tablas previas deshabilitadas y coexistencia (7.661.763
comprobaciones cada una). Se mantienen los resultados de destino,
etiqueta y estado. El primer intento de banco unitario falló
durante la elaboración por un orden de declaración de una señal;
se corrigió sólo el banco y se repitió el conjunto.

Se detectan siete mutaciones del cálculo/temporización: bit entero,
préstamo, bit impar, normalización PC24, escala del cuadrado,
omisión prematura de la corrección y una unidad de π/4; y tres
controles con opción deshabilitada. También se adaptan y comprueban
cuatro mutaciones anteriores de PC64/PC53 frente al nuevo
multiplexor del cuadrado. Se conservan las capturas fallidas y
los testigos independientes de E8087.

FNINIT: 17 cancelaciones (3 PC24, 10 PC53 con corrección, 3 PC53
sin corrección y 1 igualdad) en unidad y secuenciador. Las dos
cancelaciones PC53 de frontera activan además la opción antigua,
y comprueban que no se ejecuta un divisor redundante.

Se repiten 30.107 casos de unidad de rotaciones y 18.350
del productor PC64 anterior, 6.800 secuencias reducidas, 9.074
PC64, 9.402 anteriores y 2.048 mezclando los cuatro caminos.
38.510 históricos (964 admisiones más que la captura histórica;
ocho nuevas respecto del perfil anterior), 21.285 aritméticos,
72 lint estrictos y lint de integración pasan. El perfil
histórico se comprueba con las tablas PC53 apagadas.

**4.208 escenarios de pines**: 158 PC24, 336 PC53 y 32 PC64
por cada combinación de 8086/8088, 8/10 MHz externos, 48/50 MHz
internos. 292.456 ciclos de bus, todos los retornos RQ/GT en T4+1,
cuatro relojes externos en las ráfagas sin espera. No se adelantan
los acuses ni se lee una cabecera de restauración sin validarla.
La comparación de pines no es una captura del 8087 original.

## Siguiente fase: subdesbordamiento reducido (solo software)

Un primer barrido de 6.624 observaciones (448 normales y 6.176
diminutas) revela que U enmascarada no usa la rejilla completa de
64 bits ni el cociente corto truncado. Para p=24 o 53, d la diferencia
bruta de exponentes y s=B/A, la celda es s*2^(p+16381−d).
Se redondea a entero: RC0 con empate hacia arriba, RC2 al superior
si hay residuo, RC1/RC3 al inferior. Se desplaza la celda redondeada
64−p bits hacia la izquierda y se conserva exponente cero, incluso
en la promoción a significando 2^63. Resultado cero: tag ZERO y
sólo P. No cero: tag SPECIAL y U/P. C1 es el incremento de celda.
U sin máscara conserva el productor de cociente corto con exponente
ajustado +24576, U/P y el incremento de un bit del temporal en RC2.

La [referencia de U](../verification/fpatan_reduced_underflow_reference.py)
reproduce los 6.176 diminutos archivados y **7.424 casos nuevos**,
incluidos 125 empates que distinguen half-up de even (125/125 frente
a 0/125), y 208 semillas UM/PM/IEM/C1 con eventos y etiquetas. No
se generaliza esto a otras operaciones ni se atribuye a silicio
original. Queda trasladarlo al divisor y retirar el resultado con
la misma atomicidad; esta fase no admite U PC24/53 todavía.

## Ajuste aislado MiSTer

| Cyclone V 5CSEBA6U23I7, servicio 48 MHz | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nuevas bandas y X=Y; tablas PC53 apagadas | 19.431 | 10.348 | 2 | +1,473 / +0,245 | +12,007 / +0,118 |

−154 ALM y dos registros más frente al perfil anterior de 19.585
ALM. Se añaden rutas y a la vez se elimina la necesidad de las
tablas antiguas en esta configuración. El coprocesador se ajusta
aislado, no incluye 8086 ni el core completo. La frecuencia
externa objetivo sigue siendo 8/10 MHz.

## Campaña original

El [plan físico](../evidence/fpatan-no-rotation-physical-plan-20261208.json)
añade 296 recetas a las anteriores; 1.464 pendientes de consolidar
en P87ALL. Se identifican 232 ya preparadas del dominio. No se envía
otro RBF ni se modifica la versión R3 del core de PC1512.

[Recibo](../evidence/fpatan-no-rotation-20261208.json).

La integración posterior del modelo de U PC24/53 queda documentada en
[subdesbordamiento reducido](fpatan-reduced-underflow.md).
