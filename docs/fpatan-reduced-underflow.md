# FPATAN: subdesbordamiento PC24/53 — 2026-12-08

Se integra `EXPERIMENTAL_FPATAN_REDUCED_UNDERFLOW`, opción desactivada
por defecto y subordinada a `EXPERIMENTAL_FPATAN_TINY`. Admite dos
operandos normales positivos, 0<Y<X, PC24 o PC53, con diferencia bruta
`d>16382` o `d=16382` y B<A (A y B son los significandos de X e Y).
No es una extensión de ISA: es una opción de desarrollo de FPATAN
original. El resto de formatos queda fuera de esta nueva guarda.

## Productor común y retirada

El comparador y divisor restaurador generan Q=floor(B*2^66/A),
con el residuo exacto. No se instancia otro divisor. Con U enmascarada
se desplaza Q a la derecha de forma serial `s=min(68,d−(p+16315))`,
reteniendo guard y sticky (incluido el residuo del divisor). La celda
resultante se incrementa para RC0 si guard=1 (empates hacia arriba),
para RC2 si hay cola; RC1 y RC3 truncan. Se coloca en la rejilla
absoluta de p bits del significando; el exponente es cero incluso
cuando el resultado alcanza el bit entero. Cero tiene P y tag ZERO;
no cero U/P y tag SPECIAL, también en el pseudodesnormal.

Sin máscara U se conserva el prefijo crudo p+2 del cociente y se
ajusta el exponente a `40959−d−(B<A)`; RC2 incrementa el bit inferior
del temporal si queda cola. Se conserva U/P. C1 refleja el incremento
observado cuando está habilitado el perfil de retirada C1. La unidad
retiene palabra e incremento hasta aceptación. Las cinco escrituras,
el compromiso de TOP/etiqueta/excepciones y la señalización de error
siguen la retirada existente, sin adelantar acuses. FNINIT cancela el
productor sin compromiso parcial.

Se corrige también el control que seleccionaba una iteración extra de
división de la vía rápida d14 si el estado de la rotación anterior
persistía al iniciar un camino directo. El nuevo control exige una
rotación activa; se verifica con una mezcla que alterna ambas rutas.

## Regresiones reproducibles

- 6.176 casos diminutos de observación inicial y 7.424 de contraste
  E8087 1.3 independiente, más 208 semillas UM/PM/IEM/C1: 13.808
  entradas en unidad (1.588.957 comprobaciones) y en secuenciador
  con/sin C1 (4.911.178 comprobaciones por configuración). Incluyen
  125 empates que distinguen half-up de even. 448 casos normales de
  frontera comprueban que la guarda no los captura.
- Latencia del productor: 68 flancos habilitados sin máscara;
  68+s con máscara (PC24 111–136, PC53 82–136). No se confunde con
  latencia de instrucción ni con relojes del 8087 físico.
- 18.711 casos de unidad directa y 30.107 de rotación anteriores;
  4.726/13.985/6.800/9.074/9.402 secuencias anteriores; 2.048 de mezcla
  y 256 alternando vía rápida d14 y el productor directo.
- Once mutaciones detectadas: rejilla, saturación, sticky, empate,
  exponente y cola envueltos, C1, flags de cero, tag pseudodesnormal
  y guardas PC24/PC53 deshabilitadas. Un control negativo adicional
  reproduce el fallo de selección d14 persistente.
- Siete cancelaciones de unidad y cuatro/tres fases de FNINIT en
  secuenciador UM=1/0 (3.023 y 1.811 comprobaciones).
- 38.510 históricos (1.100 admisiones más que la captura antigua;
  136 más respecto de la fase anterior), 21.285 ordinarios,
  72 lint estrictos y lint del perfil integrado pasan.
- 2.656 escenarios de pines, 166 por cada PC24/53 y perfil de
  8086/8088 a 8/10 MHz externos, 48/50 MHz internos. 184.592 ciclos de
  bus, 11.929.821 comprobaciones; RQ/GT siempre T4+1, ráfagas sin
  esperas a cuatro relojes externos. No es una captura del chip original.

## Campaña física

El [plan U reducido](../evidence/fpatan-reduced-underflow-physical-plan-20261208.json)
identifica 168 recetas ya presentes y reserva 256 adicionales; son 1.720 pendientes de
consolidar en el único P87ALL. No hay prueba física nueva ni ajuste completo del core.

## Siguiente extremo: Y=±0 (solo software)

El primer sondeo de 384 observaciones llevó a una hipótesis rechazada
en 432 de las 1.824 observaciones nuevas. Para X normal positivo y Y
exactamente cero de cualquier signo, el modelo revisado devuelve una
palabra de fracción cero: exponente `16381−max(15,eX)` y signo positivo
si el exponente sesgado eX<64, y `max(0,16382−eX)` con el signo de Y
en otro caso; P, C1=0 y tag VALID o ZERO según el exponente. El
[modelo revisado](../verification/fpatan_zero_v2_reference.py) reproduce
las 2.208 observaciones previas y las 432 de un segundo contraste con
significandos nuevos, en las tres PC y cuatro RC, con máscaras puestas.
Son 2.640 coincidencias E8087; aún faltan RTL, controles de máscaras y
chip original. La hipótesis fallida y sus capturas se conservan.

## Ajuste aislado MiSTer

Cyclone V 5CSEBA6U23I7, Quartus 21.1, servicio interno 48 MHz.

| Servicio | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.847 | 10.364 | 2 | +1,740 / +0,254 | +12,159 / +0,119 |

+416 ALM, +16 registros respecto a la fase anterior. No incluye CPU
ni placa, ni certifica relojes originales externos (8/10 MHz).
Tablas antiguas PC53 y vías rápidas d14/d15 deshabilitadas.

[Recibo](../evidence/fpatan-reduced-underflow-20261208.json).

El posterior traslado del extremo Y=±0 a RTL está en [FPATAN con Y=±0](fpatan-zero-y.md).
