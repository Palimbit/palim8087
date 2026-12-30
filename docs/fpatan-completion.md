# FPATAN: cierre del dominio original y extensiones observadas — 2026-12-09

## Alcance histórico

El *8086 Family User's Manual, Numerics Supplement* (Intel, julio de
1980, S-37 y S-53) documenta X=ST(0), Y=ST(1), `0<Y<X<∞` y
operandos normalizados, resultado en ST(1) seguido de pop, excepciones
U/P y 250–800 relojes de instrucción. Para las entradas inválidas o
fuera de rango Intel no define la palabra entregada ni prescribe una
excepción de operando. [Manual original](https://www.pcjs.org/documents/manuals/intel/8087/).
Se separa por tanto el cierre del dominio especificado de las
peculiaridades empíricas de E8087; no se pretende reproducir el atan2
ni la política NaN de un 80387 moderno.

Con los perfiles acumulados activos, el dominio especificado queda
cubierto para PC24/53/64, los cuatro RC, todos los exponentes y
significandos normalizados ordenados. PC=01 permanece reservado.
Partición de las rutas: rotaciones d0–15 (incluido d15 B>=A),
residuo sin giro d15 B<A y d16–32 por precisión, PC24 medio d33–63,
PC53 sin giro hasta 63, PC64 cociente desde el límite normalizado 34,
short quotient desde d64 y U enmascarada/sin máscara hasta d32765.
La igualdad y los ceros son extensiones reproducidas adicionalmente.
La cobertura es de las guardas y de los bancos contrastados, no una
enumeración exhaustiva de las palabras de 80 bits ni una prueba física.

Perfil combinado: `EXPERIMENTAL_FPATAN_` con `TINY`, `REDUCED_SHORT`,
`PC24_MIDDLE`, `PC64_GAP33`, `SUB33`, `PC64_GENERAL`,
`PC64_VECTORING`, `REDUCED_VECTORING`, `NO_ROTATION`,
`REDUCED_UNDERFLOW`, `ZERO_Y`, `SIGNED` y `RAW_SPECIAL` a uno;
`PC53_FIXED`, `PC64_TABLE`, `PC64_GAP31`, `PC64_FIRST_ROTATION`
y `PC64_D14` a cero. `EXPERIMENTAL_ROUND_C1=1` publica el C1
observado; se verifica además la configuración C1 desactivada. El
perfil ordinario continúa sin estas opciones hasta la integración final.

## Signo y C1

`EXPERIMENTAL_FPATAN_SIGNED` aplica el modelo observado en 2.928
capturas de orden de magnitud 0<|Y|≤|X|: se limpian ambos signos al
entrar al productor; en d<64 la palabra queda positiva, en d>=64
se usa XOR y se intercambian RC1/RC2 si la salida es negativa. El
signo se restituye sólo al dato de destino. No se alteran los otros
opcodes ni los acuses. X negativo con Y=±0 utiliza el mismo XOR desde
el extremo de exponente sesgado 64, y se fuerza signo positivo antes.
432 observaciones nuevas con PM/IEM confirman esta regla del cero.

El primer RTL alcanzó todos los datos originales al deshabilitar C1,
pero falló un C1 de U en PC64 (d16383, RC dirigida). El incremento
visible no es necesariamente el de la última palabra: si el redondeo
del cociente normalizado anterior ya acarrea por todos los bits que
se pierden al denormalizar, C1=0 en la retirada. Se mantiene un solo bit
`u_precarry` durante el mismo desplazamiento serial del divisor, sin
cambiar el dato de aritmética ordinaria. El modelo calcula primero el
cociente PC64 redondeado, lo desplaza y compara con el dato final; las
928 observaciones independientes concordaron, incluidas 46 que
distinguen el acarreo anterior del incremento matemático directo.
El perfil C1 conserva los bits de definición históricos. 3.856 casos
de signo y U/C1 se verifican tanto con C1 activa como sin ella.

## Formatos especiales: extensión empírica acotada

El sondeo congelado de 384 entradas muestra que E8087 1.3 calcula
sobre palabras crudas incluso cuando los exponentes son 0 o 7FFF;
no se propagan NaN al modo de la aritmética moderna. `FPATAN_RAW_SPECIAL`
requiere `FPATAN_SIGNED` y `FPATAN_TINY`, J explícito en ambos
significandos, magnitudes ordenadas y etiquetas coherentes con los
exponentes reservados. Se reutiliza toda la partición del productor
común, incluidas U de d32766/32767. El divisor aritmético sólo recibe
la admisión cruda en esta operación explícita. Para igualdad de
fracciones crudas no nulas sin J, se admite π/4 con las etiquetas
originales contrastadas. Las otras instrucciones conservan su política
especial previa. Todas estas opciones se mantienen apagadas por defecto.

La equivalencia por diferencia bruta de exponentes se contrastó con
1.824 pares; las únicas 12 discrepancias del primer oráculo eran una
conversión de resto entero a incremento no booleana para PC64 RC2
extremo, no del coprocesador. Se conserva el primer resultado, se
revisa la fórmula y se repiten los 1.824 casos más 288 nuevos; 2.112/2.112.
Los extremos de igualdad cruda suman 960 coincidencias de software,
y Y cero con X negativo 432. Se trasladan 3.504 especialidades a RTL
en cada configuración C1, incluyendo máscaras y ambos signos.

Se conservan los 192 casos invertidos de la fase anterior y los 384
especiales exploratorios; no se extrapola la regla a Y>X, X=0,
operandos vacíos o parejas no iguales sin J. El rechazo diagnóstico
actual conserva datos, tags, TOP y flags; **no** se atribuye al 8087
físico ni se considera una excepción Intel. Estos casos quedan como
observaciones a contrastar una vez disponible el chip. Así queda
cerrado el alcance funcional documentado, sin prometer resultados
indefinidos ni confundir software con la validación nativa.

## Regresiones del componente

- 3.856 casos de signo y C1, 1.471.392 comprobaciones por configuración;
  3.504 de formatos especiales, 1.038.098 por configuración. Se repiten
  3.024 ceros, 13.808 U reducidas y 1.024+1.024 mezclas. Se verifica la
  coexistencia de rutas y cancelación habitual después de dos palabras.
- Seis controles negativos de signo/C1 (incluidos acarreo, troca RC,
  corte d64 y perfil desactivado); cuatro negativos especiales (opción,
  bypass, igualdad y signo cero). El primer testigo de bypass escogía
  un pseudo-desnormal con manejador aritmético no activo; se conserva
  esa prueba no discriminante y se reemplaza por un exponente 7FFF.
- Once guardas de etiquetas/formatos y orden, sin ninguna escritura;
  374 comprobaciones. FNINIT tras ARITH_START, ARITH_WAIT, dos palabras
  y METADATA: 28 fases, ocho contextos PM/UM, 11.378 comprobaciones;
  en pausa no cambia C1, no hay compromiso ni interrupción tardía.

## Campaña única física

El [plan específico](../evidence/fpatan-completion-physical-plan-20261209.json)
reserva 606 recetas más (64 sólo diagnóstico de dominios indefinidos),
incluidas 46 de C1 precarry y las fronteras de signos, máscaras,
exponentes reservados, igualdad y cero. Los casos crudos necesitan
FRSTOR para preservar tags/payload; no se sustituyen por FLD. Son 2.662
recetas adicionales acumuladas; sigue pendiente su consolidación en
P87ALL, la captura nativa, identificación de frecuencia/revisión y
calendario original. R3 y el paquete ya entregado permanecen intactos.

## Comprobación de cobertura y ajuste final

Se recorren las 294.894 categorías de diferencia bruta d0..32765,
orden B<A, B=A, B>A y PC24/53/64 en la condición real de admisión RTL;
se suman 504 categorías de signos en 14 fronteras. Todas las entradas
normalizadas y ordenadas previstas son admitidas, y B>A en d0 queda
fuera. La mutación que deshabilita vectoring PC64 falla. No es una
enumeración numérica exhaustiva. Se repiten 38.510 históricos con
1.116 nuevas admisiones respecto de la captura antigua (16 nuevas
por los signos exactos), 21.285 ordinarios, 72 lint y lint activo.

8.288 escenarios de pines y 576.016 ciclos de bus,
36.913.282 comprobaciones, 24 perfiles. Dos perfiles PC24 agotaron
180 s de simulador; se redecodificaron las seis ondas completadas,
y se ejecutaron sólo los dos faltantes con 600 s y dos trabajos de
paralelismo. Todos RQ/GT T4+1; cuatro relojes externos sin READY
retenido. Se conserva el perfil anterior físicamente probado.

Cyclone V 5CSEBA6U23I7, Quartus 21.1, servicio interno 48 MHz:

| Servicio | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.783 | 10.366 | 2 | +0,954 / +0,255 | +11,654 / +0,118 |

-25 ALM, +2 registros respecto al último ajuste. No se
incluye CPU ni placa; no se afirma calendario del 8087 original.

[Recibo](../evidence/fpatan-completion-20261209.json).
