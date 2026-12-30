# Primera rotación CORDIC de FPATAN PC64 — 2026-12-06

`EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION` (apagada por defecto)
incorpora normales positivos con diferencia bruta de exponentes d=15 y
B>=A. Es el primer giro por arco tangente de 2^-15. Se complementa
con el [productor común](fpatan-pc64-general-rtl.md), que ya cubre d15
B<A. No se admite todo el vectorizado ni PC24/53 por esta opción.

## Modelo de referencia y observaciones intermedias

Sean J=2^63 y A, B los significandos de entrada. El giro proporciona
X'=A+B/2^30 e Y'=B−A a escala de exponente bruto −15. X' se copia
al temporal de 64 bits con mitad hacia arriba, incluida la cuadrícula
doble si supera 2^64. El holdout dirigido distingue el modo frente al
nearest-even: 49 de los 49 empates que cambian el resultado apoyan
mitad hacia arriba. Y' se conserva exactamente.

Sea X el valor entero efectivo de ese temporal (significando duplicado
si se normalizó con acarreo). La división y los dos productos mantienen
la **escala bruta −15**, no el exponente del residuo normalizado:

1. Q=floor((B−A)*2^66/X), H=(Q>>3)&~(2^30−1).
2. n=floor(Q*H/2^94), D=12J+n.
3. t=Q&1. El segundo producto usa Q−t/3, mientras que el cuadrado
   utiliza Q completo. El residuo retenido en la escala −16 es
   R=2*(Q−ceil((3*n*Q+t*(D−n))/(3*D))).
4. Se suma R a C=(0xfffffffeaaaaaaad<<3)|7, la palabra de
   atan(2^-15) en escala −16 con cola GRS. La constante concuerda
   con los intervalos racionales independientes de atan. Se normaliza
   y se redondea mitad hacia arriba, incluida la promoción por redondeo.

El nuevo [instrumento de palabras](../tools/probe_fpatan_pc64_first_rotation_words.py)
observa exclusivamente tres números del scratch del software ya enlazado
E8087 1.3, sin exportar código ni volcar páginas de memoria; fija el
layout y el hash de la imagen. La constante, el residuo alineado y el
resultado final se reproducen en 889 observaciones de las 1.752 iniciales;
la fórmula sin el giro había fallado 83/89 casos de esta frontera. Se
confirma que el residuo se alinea a una escala común y que el último bit
no es una cifra de precisión flotante independiente.

La primera fórmula trataba ambos productos con Q literal; el resultado
pasó 1.841 observaciones iniciales y otras 2.884 independientes. Los cortes
dirigidos mostraron que esa concordancia no bastaba. En 96 testigos donde
el cuadrado con Q&~1 daba otra palabra, todos confirman Q. En otros 96
que distinguen Q y Q−1 para el segundo producto, 65 coinciden con Q y
31 con Q−1: el corte racional común Q−1/3 resuelve los 96. Se congela
una nueva semilla y se repite: 96/96 cuadrados y 96/96 productos de la
fórmula corregida; las alternativas del producto dan 59/96 y 37/96.
Los 384 registros dirigidos y los restantes se conservan como regresión.
También pasan 256 controles sembrados PM/IEM/C1, con P posterior y C1 bruto 0.

No se afirma que esto sea la lógica original del 8087 ni que los tiempos
del ejecutable E8087 sean ciclos del chip. El modelo y el driver de
observación son propios del proyecto, no una traducción del código Intel.

## Productor compartido y retirada

Se amplía `palim8087_fpatan_pc64_general` mediante ENABLE_ROTATION.
Dos flancos preparan X/Y, el divisor restaurador ya presente procesa
66 bits con la cola bruta y su multiplicador serial 67×35 calcula
el cuadrado y el producto. El ajuste de la fracción del producto no
requiere una nueva operación: con P=3*n*Q y resto r=P mod D,
ceil((P−n)/D) es floor(P/D)+(r>n). Se suma t antes de la división
serial por tres para obtener el techo exacto. Se registra la resta,
la suma de C y el redondeo por separado.

221 flancos de servicio habilitado tras aceptar A/B (2+66+151+2).
El camino sin giros conserva 151. El secuenciador despacha el cálculo
desde ARITH_START, sin lanzar una división redundante de los operandos
originales. ARITH_WAIT no retira nada hasta la respuesta del productor;
se recorren los cinco limbs y la publicación de TOP, tag, P/C1 mediante
los mismos estados existentes. FNINIT cancela en los 15 estados incluso
tras una pausa de cinco flancos. No se cambia el contrato RQ/GT ni la
validación de FRSTOR. El perfil experimental puede mantenerse apagado.

## Campaña física

P87ALL 7C727934DB7EA379 no contiene todavía recetas PC64 con d15 B>=A.
[Plan físico de 192 casos](../evidence/fpatan-first-rotation-physical-plan-20261206.json)
reserva las fronteras, empates, controles, cortes independientes y
resultados **del software**, no del chip. Debe incorporarse al siguiente
paquete acumulativo; no se exige repetir la preparación del PCS 86,
no se altera el ZIP actual ni se genera un nuevo RBF.

## Regresiones y fit aislado

- 5.365 registros de unidad, 1.372.050 comprobaciones, latencia fija de 221
  flancos habilitados y 15 cancelaciones. Los 18.350 registros del productor
  previo repiten sus 3.249.820 comprobaciones.
- 5.365 vectores del secuenciador con/sin C1, 3.601.197 comprobaciones en
  cada configuración; los 9.402 anteriores pasan 6.356.182 comprobaciones.
  Cuatro mutaciones (opción apagada, cuadrado con bit bajo limpio, producto
  literal y X nearest-even) fallan con sus testigos respectivos.
- FNINIT integrado en 15 estados, cinco flancos de pausa por estado,
  17.121 comprobaciones; no hay escritura, metadatos ni acuse anticipados.
- 38.510 históricos FPATAN y 1.774.355 comprobaciones (sin d15 nuevos en
  ese corpus), 21.285 ordinarios y 3.471.099 comprobaciones; 72 lint y lint
  estricto del perfil activo pasan.
- 1.072 escenarios de pines, 74.504 ciclos y todos los 1.072 retornos RQ/GT
  T4+1, cadencia de cuatro relojes sin espera; 8086/8088 externos 8/10 MHz,
  servicio 48/50.

| Cyclone V 5CSEBA6U23I7, servicio 48 MHz | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sin tablas d31/d32, primera rotación | 19.110 | 10.502 | 2 | +1,685 / +0,254 | +12,013 / +0,118 |

Añade 722 ALM y 231 registros al perfil anterior, con los mismos M10K.
Los 19.110 ALM son **solo el 8087 aislado**, 46% de los 41.910 ALM del
FPGA; no garantizan que el core completo quepa. No es un refit de PC1512 ni
una prueba en placa. [Recibo](../evidence/fpatan-first-rotation-20261206.json).

## Próximo dominio: diferencia bruta 14

Ya se ha congelado un modelo exploratorio para d14, **sin habilitarlo
el RTL**. Si B<A se toma i=15, X'=A+B/2^29 e Y'=2B−A en la
escala −15. Si B>=A, se toma i=14, X'=A+B/2^28, Y'=B−A en
escala −14; se toma también i=15 si 2Y'>=X'. Las coordenadas conservan
los operandos previos y redondean X a 64 bits. Para i=14 se ha calculado
la constante de atan(2^-14) por intervalos, sin copiar palabras de ROM.

Los 168 registros archivados y 1.527 nuevos coinciden exactamente:
819 de i=14, 484 de i=15 y 392 de i=14,15. El plan nuevo incluye las
vecindades de selección de ambos giros. Es una inferencia software; falta
la evaluación dirigida de los controles y el enlace del controlador de
giros con el datapath serial. Los resultados no se suman a los casos RTL
de d15.

[Modelo d14](../verification/fpatan_pc64_d14_vectoring_reference.py) ·
[Instrumento de scouting](../tools/probe_fpatan_pc64_d14_vectoring.py).

**Continuación 2026-12-07:** [d14 y primera normalización de X](fpatan-pc64-d14.md) incorpora uno/dos giros y distingue la secuencia de redondeo anterior al acarreo. El RTL d15 se corrige también; los resultados archivados de d15 se conservan.
