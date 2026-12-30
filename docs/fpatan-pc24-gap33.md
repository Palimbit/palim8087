# FPATAN PC24: cierre de la frontera 33 — 2026-12-04

La [ventana PC24 previa](fpatan-pc24-middle.md) excluía d=33 por 12
contradicciones archivadas. Ahora la misma opción experimental
`EXPERIMENTAL_FPATAN_PC24_MIDDLE` (por defecto apagada) admite d=33..63
para X e Y normales positivos. Se conserva el divisor PC64 truncado.

Sean Q=floor(B*2^26/A) y el corte anterior 0x5555555. El cuadrado
introduce una unidad de préstamo en d=33 cuando Q>0x5a82799, antes de
aplicar la pérdida del bit impar por encima del corte anterior. El
umbral `floor(sqrt(2)*2^26)` cae en una celda impar: restar uno antes
o después del umbral dentro de esa celda produce la misma palabra
par. Por eso solo se resta uno de los 26 bits altos si Q es par y
supera 0x5a82799. La comparación racional del cuadrado, el corte de
32 bits observado y la comparación de la celda son indistinguibles
por el resultado PC24 en esta guarda, no se afirma haber identificado
la red eléctrica original. Los cuatro RC dan la misma palabra y C1=0;
P se publica con el pop. `EXPERIMENTAL_ROUND_C1` preserva la publicación
raw al final, sin inventar una máscara de CC definidos.

Los 160 casos archivados coinciden (antes 148), incluidos **12/12
contraejemplos**. Coinciden 3.307 entradas nuevas y 256 semillas PM/IEM/C1.
La fórmula sin préstamo coincide solo en 2.942 casos de la muestra nueva;
los modelos de residuo de 1/8 o préstamo siempre par tampoco pasan.

- 3.724 secuencias con/sin C1, 1.121.540 comprobaciones por perfil.
- 8.869 casos PC24 y 16.181 de división corta anteriores repetidos;
  el testigo de la nueva frontera falla con la opción apagada.
- Los 38.510 casos históricos FPATAN pasan (1.773.907 comprobaciones).
- 1.024 escenarios en los ocho perfiles de pines a 8/10 MHz, 71.168
  ciclos, 1.024 devoluciones RQ/GT en T4+1. No se adelantan acuses ni
  se adquiere el bus para FPATAN; solo las restauraciones de contexto.
- 71 lint y perfil activo, fit aislado 48 MHz: 17.460 ALM, 9.658 registros,
  dos M10K, slow setup +1,613 y hold +0,252 ns.

El P87ALL ya preparado incluye 24 recetas adicionales d=33 (96 PC24
medio, 264 con la división corta). No se toca el ZIP ni el RBF R3.
[Recibo](../evidence/fpatan-pc24-gap33-20261204.json).

## PC64: investigación separada

Para PC64 d=33 y B>=A, los dos testigos históricos distintos de RNE
coinciden con una regla de redondeo condicionada por el prefijo
0xb504f334 del cociente truncado: bajo el corte RNE; por encima,
solo incrementar cuando el residuo incluye los dos bits superiores
(>=3/4 de ULP). C1 raw observado cero. 1.562 observaciones de estudio,
1.612 casos independientes y 512 semillas PM/IEM/C1 coinciden con
este contrato, además de los 8 registros de los contraejemplos y 48
archivados de vectoring. No se modifica PC64 en esta revisión;
se conserva la hipótesis para enlazar los bits GRS y verificar el RTL.

**Continuación:** la rama PC64 queda integrada y contrastada en la
[revisión siguiente](fpatan-pc64-gap33.md), sin modificar esta evidencia.

**Continuación PC24:** [d=24–32](fpatan-sub33.md) se admite bajo otra
opción experimental, con préstamo de celda y renormalización.
