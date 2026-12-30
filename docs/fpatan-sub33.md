# FPATAN por debajo de la diferencia 33 — 2026-12-04

La opción `EXPERIMENTAL_FPATAN_SUB33`, desactivada por defecto y dependiente
del perfil FPATAN tiny, amplía dos dominios de operandos normales positivos
(X en ST(0), Y en ST(1)). Las otras opciones y sus guardas permanecen
intactas. No es una afirmación de validación física del coprocesador.

## PC24: diferencia bruta 24–32

Sean A y B los significandos enteros de 64 bits y d la diferencia
de exponentes sesgados. La división existente entrega el cociente
normalizado PC64 truncado, del que se obtiene Q=floor(B*2^26/A).
Observaciones de E8087 1.3:

- Para d=32, se resta una celda si Q>0x2d413cc. Para d=24..31 se resta
  siempre una celda. El corte de d=32 toma el cociente truncado de 27
  bits, y no el prefijo de 32 bits ni el cuadrado racional exacto.
- Si el Q **original** supera 0x5555555, se borra el bit impar de la
  celda resultante. Esto incluye Q=0x5555556: se sustraen dos unidades.
- Se vuelve a normalizar después de la resta. Si la celda queda por
  debajo de 2^26 o 2^25, el exponente disminuye una o dos posiciones,
  respectivamente, y se recoloca el significando. Esto explica los
  testigos con A=B y con B/A apenas mayor que 1/2, que la hipótesis
  de préstamo sin nueva normalización no reproducía.

El resultado es normal y VALID, P se publica con el pop, C1 raw=0
y RC no cambia la palabra. El secuenciador utiliza el divisor ya
presente, registra la corrección antes de escribir ST(1) y conserva
la retirada de las cinco palabras, TOP, las etiquetas y P.
No se introduce ninguna transacción de memoria por FPATAN.

## PC64: diferencia bruta 32 y B<A

La normalización del cociente lleva el exponente a −33. Se reutiliza
exactamente el circuito GRS de [la frontera anterior](fpatan-pc64-gap33.md):
con Q=floor(B*2^64/A) y residuo T, si floor(B*2^32/A)>=0xb504f334
el incremento exige 4*T>=3*A; por debajo, nearest-even.
B≥A a d=32 queda fuera de esta revisión, salvo el caso diádico
previamente verificado. El control de excepciones y C1 no cambia.

## Investigación y contraste

El barrido inicial contiene 7.135 observaciones nuevas, más los casos
archivados de las escalas seleccionadas. En los dos dominios admitidos,
el modelo final reproduce 3.938 observaciones del barrido y archivo
(2.725 PC24 y 1.213 PC64), 3.412 observaciones independientes
(1.917 PC24 y 1.495 PC64), y 960 semillas PM/IEM/C1 (448+512).
El primer modelo fallaba por no renormalizar y por no distinguir
el corte de la celda PC24. No se ajusta la predicción a salidas RTL.

El [oráculo](../verification/fpatan_sub33_reference.py) se usa para
construir los vectores independientes. El paquete P87ALL existente
(7C727934DB7EA379) ya contiene 100 recetas de estos dominios,
96 APC00 y 4 TRN00, con 52 casos P enmascarada y 48 desenmascarada.
Concuerdan con E8087, no se genera otro medio DOS.

## Investigación PC64 adicional (solo software)

A partir de cada octante del cociente truncado Q67 antes del sticky,
el barrido permite observar exactamente un cambio de resultado en
cada una de las ocho colas de d=32 con B≥A, y seis de las ocho
colas de d=31 con B<A. Se han buscado los cortes en la palabra
entera Q64, no solo en un prefijo.

Doce transiciones quedaron resueltas directamente; otras dos
dejaron un hueco en el muestreo en torno a Q64=0xc000000000000000.
En d=32 cola 0, A=2^63 y B=3*2^62+1 resuelven el hueco
y confirman el primer Q64=0xc000000000000001 con decremento.
En d=31, B<A, cola 1, la celda Q64=0xc000000000000000
no puede obtenerse: exigiría 1 <= (B-3*A/4)*2^67/A < 2, o
0 < 4*B-3*A < 8*A/2^67 < 1, contradicción con su integralidad.
El corte equivalente de la cola 0 vale por tanto para ambos.

La [tabla candidata](../verification/fpatan_pc64_sub33_threshold_reference.py)
reproduce 2.465 observaciones seleccionadas del barrido, 899 de los
cortes y 1.025 de una muestra independiente; los 4.389 registros
coinciden con palabra, tag, TOP, P y C1 observado.
No se activa esta tabla en RTL: utiliza los tres bits crudos de
Q67, mientras la salida GRS existente combina el bit inferior
con el residuo sticky. Integrar esa distinción, probar PM/IEM/C1
y simular/ajustar el nuevo dominio son el siguiente paso.
Los casos PC64 d=31 B≥A y menores, PC24 d<24, las rotaciones
generales y U PC24/53 siguen fuera de esta ampliación.


## Regresiones y ajuste

- 8.312 vectores del secuenciador por variante de C1, 2.502.528
  comprobaciones en cada una. Los dos testigos negativos fallan al
  deshabilitar sub33.
- Se repiten los 3.743+3.724+8.869+16.181 vectores de las cuatro
  ampliaciones anteriores; 38.510 vectores FPATAN históricos (1.774.355
  comprobaciones) y 21.285 de aritmética ordinaria (3.471.099) pasan.
- 3.664 escenarios PC24 y 4.096 PC64 a través de los pines 8086/8088,
  539.320 ciclos. Todos los 7.760 retornos RQ/GT ocurren a T4+1,
  con cadencia sin espera de cuatro relojes. Objetivos 8/10 MHz
  externos, servicio 48/50. No se anticipan acuses.
- 71 lint y perfil activo. Fit aislado Cyclone V 5CSEBA6U23I7 a
  48 MHz internos: 17.528 ALM, 9.658 registros y 2 M10K;
  slow +1,864/+0,254 ns, fast +12,396/+0,120 ns.
  Se añaden 23 ALM; no incluye CPU ni core de placa.
- R3 permanece intacto, sin RBF nuevo ni prueba física adicional.

[Recibo de validación](../evidence/fpatan-sub33-20261204.json).

**Continuación (2026-12-06):** las dos regiones PC64 investigadas
ya están enlazadas en el [perfil de tabla](fpatan-pc64-table.md),
que conserva la cola cruda de la división.
