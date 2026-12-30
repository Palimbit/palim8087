# FPATAN PC64: corrección de la frontera 33 — 2026-12-04

La corrección PC24 de [d=33](fpatan-pc24-gap33.md) dejó una segunda
frontera: operandos normales positivos, exponente bruto de X menos el
de Y igual a 33 y significando B de Y mayor o igual que A de X.
En PC64, los dos testigos no diádicos de esta frontera no redondeaban
como una división nearest convencional.

## Perfil observado y RTL

Sean A y B los significandos enteros de 64 bits, y
Q,T=divmod(B*2^63,A). Se obtiene un cociente normal de exponente −33.
El corte observable está en floor(B*2^31/A) >= 0xb504f334:

- Por debajo del corte: Q se incrementa si 2*T>A, o si hay empate
  exacto y Q es impar (nearest-even).
- En el corte o por encima: solo se incrementa si 4*T>=3*A.
  Los dos bits superiores de GRS son entonces ambos uno; el sticky
  no interviene en esta selección.
- En los cuatro RC, el resultado y C1 raw=0 coinciden con la referencia.
  P se publica con el pop, incluso si no está enmascarada.

El cociente truncado, no el redondeado, selecciona el corte. Los bits
GRS ya existen en el registro de magnitud del divisor, se mantienen
hasta su respuesta válida y se exponen sin nuevo registro ni dividir
de nuevo. La corrección se registra en el secuenciador antes de
escribir ST(1). No cambia la admisión de memoria, el pop ni el acuse;
no se genera ciclo de bus adicional. La opción
`EXPERIMENTAL_FPATAN_PC64_GAP33` depende del perfil tiny; se propaga
a los cuatro niveles de integración y queda apagada por defecto.
La antigua rama de B<A a d=33 conserva su propio redondeo.
Los exponentes menores que 33 y las rotaciones generales no se
admiten por esta regla; las admisiones experimentales ya validadas
de d=26–32 diádicos se mantienen.

El corte es una inferencia observable contra E8087 1.3, no una
afirmación sobre el microcódigo, la revisión o las señales eléctricas
del coprocesador Intel original.

## Contraste software

Se conserva el primer estudio de 1.562 casos, la segunda muestra
independiente de 1.612 casos (colas del cociente en ocho octantes,
múltiples significandos y vecinos directos del corte), 512 variaciones
sembradas de PM/IEM/C1, los ocho registros de los dos testigos
históricos y 48 registros de vectoring archivados. Todos coinciden.
La prueba del secuenciador utiliza estos 3.742 registros más un testigo
inicial deliberadamente repetido, 3.743 en total.

Dieciséis recetas de este dominio ya existen en P87ALL,
ocho en TBI00 y ocho en ATU00, y coinciden con E8087; no es
necesario generar nuevos medios DOS. Falta ejecutar la campaña física.


## Regresiones y ajuste aislado

- Secuenciador: 3.743 vectores con C1 y otros 3.743 sin la opción
  C1 (1.127.259 comprobaciones por variante). Los 3.724 PC24 d=33,
  8.869 PC24 medio y 16.181 de división corta pasan con las tres rutas
  habilitadas. El testigo negativo falla al deshabilitar la nueva opción.
- Corpus histórico: 38.510 vectores, 1.774.355 comprobaciones; 64
  admisiones adicionales de PC64, 956 admisiones entre los tres perfiles
  y 37.554 expectativas originales conservadas.
- Aritmética ordinaria: 21.285 vectores y 3.471.099 comprobaciones;
  139 recetas C1 previamente obtenidas de P87NEXT se repiten
  sin discrepancias. 71 lint y lint estricto del perfil activo.
- Pines: 4.096 escenarios (512 en cada uno de los ocho perfiles
  8086/8088, 8/10 MHz externos y 48/50 MHz de servicio), 284.672 ciclos,
  4.096 devoluciones RQ/GT a T4+1, cadencia propia sin espera de cuatro
  relojes. No se adelantan los acuses ni se cambia la validación del
  contexto. Las combinaciones del octante GRS, corte, RC, C1 y PM
  están representadas en direcciones pares e impares.
- Ajuste aislado Cyclone V 5CSEBA6U23I7 a 48 MHz internos: 17.505 ALM,
  9.658 registros y 2 M10K. Slow setup/hold +2,130/+0,252 ns,
  fast setup/hold +12,284/+0,119 ns. Son 45 ALM adicionales
  respecto al ajuste inmediatamente anterior. No incluye CPU.
- No se cambia el RBF R3, no hay una nueva captura física ni final
  refit. El PCS 86 original continúa pendiente.

[Recibo de validación](../evidence/fpatan-pc64-gap33-20261204.json).

**Continuación:** el caso d=32 con B<A se normaliza también a −33
y ya queda integrado mediante la [opción adicional sub33](fpatan-sub33.md).
