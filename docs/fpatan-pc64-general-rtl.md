# FPATAN PC64: productor común de residuo — 2026-12-06

La opción `EXPERIMENTAL_FPATAN_PC64_GENERAL` (por defecto apagada)
admite operandos normales positivos PC64 con exponente del cociente
normalizado −16 a −32. Por diferencia bruta, cubre d=16..31,
d=15 con B<A y d=32 con B>=A. La región normalizada −33
conserva el perfil anterior; no se amplía d=15 B>=A ni se
afirma que el modelo cubra rotaciones.

## Dos productos y el bit anterior a la normalización

Se parte de [la fórmula racional previa](fpatan-pc64-general-residue.md).
La primera prueba en d=15 B<A reproduce 711/712 registros; el
testigo A=0xffffffffffffffff, B=0xffffffffbfffffff difiere una ULP.
El cociente normalizado Q67 tiene una cola impar, pero el cuadrado
y el producto de residuo trabajan con el cociente anterior a
la normalización. Por tanto, para B<A ambos utilizan M=Q67&~1;
para B>=A utilizan M=Q67. La cola original sigue disponible
para t' y b del empaquetado.

El experimento distingue las dos interpretaciones **antes**
de habilitar el RTL corregido:

- 324 observaciones dirigidas de d=15..30 donde cambia n:
  las 324 coinciden con M y ninguna con Q67 completo.
- 263 observaciones dirigidas de d=15..29 donde, fijado el
  cuadrado, cambia el producto de residuo: las 263 coinciden
  con M y ninguna con Q67 completo.
- La calificación independiente d15 B<A recupera los 755
  registros anteriores (incluido el contraejemplo), añade
  627 observaciones y 256 semillas PM/IEM/C1; todas pasan.

Las referencias [racional corregida](../verification/fpatan_pc64_general_qualified_reference.py)
y [entera acotada](../verification/fpatan_pc64_general_qualified_integer.py)
conservan los 16.125 registros previos y los nuevos. El corpus
del productor aislado contiene 18.350 registros (incluye testigos
repetidos), todos concordantes. Es una inferencia de E8087 1.3,
no una reivindicación de identidad con el microcódigo del Intel 8087.

## Implementación y retiro

El productor `palim8087_fpatan_pc64_general` contiene un
multiplicador serial 67x35, compartido entre los dos productos.
Un acumulador de 102 bits realiza una suma de 68 bits y un
desplazamiento por ciclo. Calcula n con el prefijo Q64 sin
necesidad de un cuadrado ancho en paralelo. El triple producto
se arma en dos flancos (38 bits bajos y 66 altos). El resto
de 67 bits y el cociente de 38 bits ejecutan la división de
Padé; de cociente y resto se extraen K1 y K2 exactos.
La división final por 24 usa un desplazamiento de tres
posiciones y una división serial por tres, con signo del ajuste.
Se elige rejilla normal o doble antes del último resultado.

151 flancos de servicio habilitado después de aceptar Q67:
35+1+35 de multiplicadores y extracción, 2 de preparación,
38 de división, 2 para techos y selección de rejilla,
37 de división por constante y 1 de empaquetado. Esto es
latencia de servicio **no** un tiempo documentado del 8087 original.

La unidad tiene su propio ready/valid. El secuenciador mantiene
la división pendiente y espera su respuesta antes de capturar
ST(1), escribir los cinco limbs y publicar tag/TOP/P/C1. No
se concede un acuse anticipado. La inicialización del productor cancela incluso con servicio pausado;
FNINIT se prueba tras la pausa en cada estado antes de escribir,
y el resultado no se publica en una operación posterior. C1 raw=0, incluidos los
extremos diádicos previamente implementados, cuando la
opción de publicación C1 está activa.

Se conservan dos configuraciones:
- Combinada: las opciones de tabla PC64 y barrido d31 activas
  conservan su ruta más corta; el productor general cubre los
  nuevos dominios.
- Sin tablas d31/d32: el productor común cubre también los
  dominios de las dos tablas si estas opciones están apagadas.
  Las rutas de exponente −33, reducido PC24/PC53 y FPTAN
  no cambian. El extremo diádico conserva su ruta original.

La prueba del productor aislado ejerce las diez etapas con
pausa y cancelación; no presupone arbitraje ni temporización
de pines. Esos ensayos se mantienen aparte.

## Campaña PCS86

Las 56 recetas pertinentes ya están en P87ALL 7C727934DB7EA379
(24 TBI00 y 32 APC00, 40 P enmascarada y 16 desenmascarada).
No se altera el medio de diagnóstico ni se despliega nuevo RBF.
Los 587 testigos de distinción y la frontera d15 se conservan
en evidencia para consolidarlos en la batería física final.


## Regresiones y ajuste

- 18.350 registros aislados, 3.249.820 comprobaciones, latencia fija
  de 151 flancos habilitados y cancelación en diez estados.
- 9.402 vectores integrados en cada una de tres configuraciones
  (combinada con/sin C1 y sin tablas con C1), 6.356.182
  comprobaciones en cada una. Los tres controles negativos
  fallan; omitir n en el denominador y usar Q67 completo
  en los productos fallan por palabra de destino.
- Se repiten las siete ampliaciones anteriores. Los 6.003
  y 5.351 vectores de las dos tablas pasan también sin ellas.
  El corpus FPATAN de 38.510 vectores pasa en ambas
  configuraciones (1.774.355 comprobaciones por variante).
  21.285 casos aritméticos, 139 C1 de P87NEXT y 72 lint pasan.
- FNINIT integrado en diez estados, cinco flancos pausados
  por estado y 18.376 comprobaciones, sin retirada espuria.
- 4.928 escenarios de pines (3.328 nuevos combinados, 1.600
  de sustitución de tablas), 342.496 ciclos y todos los
  4.928 retornos RQ/GT a T4+1. Cadencia de cuatro relojes
  sin espera; 8086/8088 externos 8/10 MHz, servicio 48/50.

| Perfil aislado 5CSEBA6U23I7, 48 MHz | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| Combinado | 18.642 | 10.277 | 4 | +1,328 / +0,253 | +11,939 / +0,120 |
| Sin tablas | 18.388 | 10.271 | 2 | +1,402 / +0,246 | +12,028 / +0,116 |

La variante sin tablas ahorra 254 ALM y dos M10K frente a
la combinada; añade 579 ALM respecto a la revisión d31
sin productor general. Es la opción de menor ocupación
medida, no una selección basada en tiempos originales:
las rutas rápidas siguen disponibles hasta contrastar el
calendario del chip. CPU y core de placa no incluidos;
no se hace refit final ni se modifica R3.

[Recibo de validación](../evidence/fpatan-pc64-general-20261206.json).

**Continuación:** [primera rotación CORDIC PC64](fpatan-pc64-first-rotation.md) cubre d15 B>=A bajo otra opción y reutiliza el productor; el alcance anterior de esta página no se extrapola.
