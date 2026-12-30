# FPATAN PC64: hipótesis de residuo común — 2026-12-06

**Investigación software; todavía no seleccionada en RTL.** El
[perfil d31](fpatan-pc64-gap31.md) es la implementación validada.
La comparación de sus 36 cortes con los 14 de la frontera previa
revela el siguiente contrato, medido en E8087 1.3.

## Modelo racional

Para operandos normales positivos y diferencia bruta d de 16 a
32 con exponente normalizado e=d+s<=32, s=(B<A) y J=2^63:

1. Q67=floor(B*2^(66+s)/A), Q64=Q67>>3, t=Q67&7.
2. H=Q64 con los 30+s bits inferiores borrados.
3. n=floor(Q67*H*2^(65−2e)/(8*J^2)).
   El cuadrado **mixto**, no el cuadrado exacto ni el de dos prefijos,
   reproduce los umbrales observados.
4. D=12*J+n. La corrección en octavos es n*Q67/D.
   El pequeño n del denominador explica varias diferencias de
   una a tres celdas Q64 frente a restar solo el término cúbico.
5. t'=t, b=t&1 si s=0; t'=t&~1, b=2*((t>>1)&1) si s=1.
   Se forma el valor en octavos
   V=(8*Q64+t') − b/3 − n*Q67/D.
   Se redondea a la unidad con empates hacia arriba; si V<8*J,
   primero se dobla y se decrementa el exponente. En la ruta
   ya normalizada de s=1 se limita el incremento a Q64.
   Si el doble redondea a 2*J se vuelve al exponente original.

La [referencia racional](../verification/fpatan_pc64_general_residue_reference.py)
usa solo enteros exactos. Reproduce los 50 cortes medidos
a precisión de una celda, 8.949 observaciones anteriores de d31/d32
y 3.096 observaciones nuevas de d30,29,28,27,26,24,20,17,16,
sin discrepancias. Los nuevos datos incluyen ambos órdenes de
significando y vecinos de la renormalización.

## Reducción para implementación serial

La [referencia de entero acotado](../verification/fpatan_pc64_general_integer_reference.py)
evita dividir todo el valor racional:

- Hhi=Q64>>(30+s). Se usa el mismo multiplicador de 67 por
  35 bits para Q67*Hhi y Q67*n.
- n=(Q67*Hhi)>>(34−s+2e), n<2^35 para e>=16.
- D<2^67. Se divide 3*n*Q67 (<2^104) por D, con 38 pasos
  del cociente tras cargar los 66 bits superiores en el resto.
  Se conservan cociente k y resto r.
- K1=k+(r!=0), K2=2*k+ceil(2*r/D).
- La resta en el exponente normal es
  ceil((K1+b−3*t'−12)/24). Si K1+b−3*t'>24*(Q64−J),
  se aplica el ajuste en la rejilla inferior de medio ULP:
  2*Q64 − ceil((K2+2*b−6*t'−12)/24).
- El ajuste final solo exige una división por constante 24,
  y la normalización anterior. Los dos productos pueden
  reutilizar un acumulador serial; no se deduce una ocupación
  de FPGA hasta compilar el productor real.

La simulación Python bit a bit de las dos multiplicaciones
y los 38 pasos de división coincide con las 12.045 observaciones.
Esta formulación permite diseñar un único productor para las
escalas menores en lugar de las tablas por exponente.
La política del cuadrado, el denominador y los bits de cola son
una inferencia de E8087, no una identificación demostrada de
la lógica o de los tiempos del 8087 físico.


## Holdout independiente y frontera de la rotación

La segunda muestra contiene 208 entradas por cada d=16..30
(3.120 total), con ocho intervalos de cociente, las ocho colas
crudas de cada orden de significando, cortes del cuadrado y
normalización. Las 3.120 palabras coinciden. Además pasan 960
pruebas PM/IEM/C1 (cada d, orden y RC). El productor serial
de enteros reproduce los 16.125 registros acumulados.
No se ha integrado ningún RTL de este productor general.

La sonda separada de la frontera d=14/15/16 confirma 82/82
en d=15 B<A y 168/168 en d=16, pero solo 6/89 en d=15 B>=A
y 3/168 en d=14. Por tanto el límite exploratorio de esta
fórmula sin rotaciones se sitúa en e=16. El caso d=15 B<A
requiere todavía una muestra de calificación; para ángulos
mayores no se extrapola esta fórmula. Es el siguiente punto
para enlazar el productor con el vectorizado.

Los archivos de observación y las huellas se incluyen en
el [recibo d31](../evidence/fpatan-pc64-gap31-20261206.json).

**Continuación:** [el productor RTL común](fpatan-pc64-general-rtl.md)
incorpora la corrección de los dos productos para B<A descubierta
en la frontera d15 y confirmada por 587 testigos discriminantes.
Esta evolución no modifica los recibos de la hipótesis anterior.
