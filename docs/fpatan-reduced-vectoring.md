# FPATAN PC24 y PC53: rotaciones comunes — 2026-12-08

Se añade `EXPERIMENTAL_FPATAN_REDUCED_VECTORING` (deshabilitada por
defecto), con `EXPERIMENTAL_FPATAN_TINY`. La guarda es la misma que
en el [controlador PC64](fpatan-pc64-vectoring.md): X,Y normales
positivos, 0<Y<X, d0..15, B<A en d0 y B>=A en d15. La variante
reducida es independiente de la opción PC64, aunque se verifican
juntas en las regresiones y el fit. No se modifican las rutas rápidas
d14/d15 ni las bandas previas.

## Productor compartido

Tras las mismas coordenadas y 66 pasos de división restauradora:

- PC24 toma C=Q>>40 y resta una celda si C>=363. El resultado
  se alinea en el acumulador común. No necesita cuadrado ni división
  de corrección, por lo que se omiten esas etapas.
- PC53 toma Q55=Q>>11 y N=floor(Q55*(Q>>36)/2^56). Usa el mismo
  multiplicador 67x35 serial, con el primer multiplicando truncado y
  el factor alto de 30 bits. El cuadrado ocupa la parte seleccionada
  del producto; se reutilizan el registro de divisor y ese
  multiplicador para N*Q55. K=ceil(N*Q55/(12*2^63+N)) se obtiene en
  el divisor restaurador con una sola división: se omite el triplicado
  y la posterior división por 3 de PC64. R=((Q55−K)>>3)<<9.
- La reconstrucción de ambos usa las constantes de giro, su
  acumulación de 82 bits, la normalización y el redondeo half-up PC64.
  No se fuerza el resultado final sobre la rejilla PC24/53: es la
  reconstrucción observada del residuo reducido.

El nuevo estado REDUCED_PACK sólo calcula la celda antes de acumular.
La respuesta del productor se mantiene hasta su aceptación. El
secuenciador no inicia el divisor aritmético redundante. Las cinco
escrituras, las etiquetas, TOP, P y C1 sólo se retiran con el mecanismo
existente. El significado temporal de los flancos de servicio no
equivale a los relojes nativos del 8087.

## Pruebas de componente

- 6.544 registros empíricos de E8087 1.3 más 256 semillas PM/IEM/C1
  pasan tanto en unidad como en secuenciador. 3.445 PC24, 3.355 PC53,
  1.086 máscaras de giro. Latencia interna observada PC24 102–233
  flancos habilitados; PC53 214–336. Se comprueba el número de flancos
  por ruta y la respuesta retenida con servicio deshabilitado.
- 30.107 pruebas de unidad (8.815.028 comprobaciones), incluyendo
  los 23.307 registros PC64 anteriores en el mismo
  productor habilitado. 18.350 adicionales de la antigua unidad
  sin rotaciones y 9.402 secuencias previas pasan.
- 6.800 vectores de secuenciador por opción C1 (4.009.536
  comprobaciones) y 9.074 PC64 previos con la nueva opción activa.
  Dos controles de opción apagada y cinco mutaciones de cálculo
  fallan como se espera: corte 363, ambos anchos de cuadrado,
  denominador y división redondeada hacia abajo. Las cinco
  mutaciones se detectan por comparación del resultado numérico.
- Otra regresión alterna los tres PC en orden aleatorio: 1.538
  casos de unidad y 1.536 de secuenciador. Además 1.024 casos
  PC24/53 pasan con el vectoring PC64 apagado.
- 25 cancelaciones FNINIT en la unidad, 9 estados PC24 y 16 PC53,
  repetidas en el secuenciador completo, durante pausas de servicio.
  No se publica una respuesta parcial ni se pierde la orden siguiente.
- 38.510 casos FPATAN históricos, 21.285 ordinarios y 72 lint
  pasan; el lint del perfil activo también pasa. El primer lint
  detectó los tres bits bajos deliberadamente descartados; se
  explicitó el desplazamiento y se repitieron las pruebas.

Pines: 230 casos PC24 y 224 PC53 en cada uno de ocho perfiles
8086/8088, 8/10 MHz externos y 48/50 MHz internos. **3.632
escenarios**, 252.424 ciclos, todas las devoluciones RQ/GT en T4+1,
sin adelantar cabeceras o acuses. Las ráfagas sin espera conservan
los cuatro relojes externos. No se exige al coprocesador una
frecuencia externa de 48 MHz.

## Siguiente tramo: sin rotaciones (solo software)

Para d15(B<A)..24, la hipótesis de PC24 sin rotar es:
Q=floor(B*2^66/A), C=Q>>40, W=C−1; limpiar el bit impar de W si
C>0x5555555. Normalizar W en la rejilla final ya usada para d24–32.
Para PC53 d15(B<A)..63, la fórmula común del residuo es:

```
Q = floor(B * 2^66 / A)
Q55 = Q >> 11
N = floor(Q55 * (Q >> 36) / 2^(56 + 2*(d-15)))
K = ceil(N * Q55 / (12*2^63 + N))
exp = 16381 - d
significand = ((Q55-K) >> 3) << 7
```

Se conserva la palabra de escala fija con bit entero cero y etiqueta
VALID observada en E8087. No normalizar este resultado por analogía
con PC64. La fórmula generaliza las tablas de los umbrales 24/25 y
29/30, y los tramos con préstamo único o inactivo. Es una inferencia
numérica contrastada, aún no está implementada en RTL para este
tramo; no demuestra la lógica original.

El primer banco reproduce 800 observaciones archivadas y las 3.136
nuevas (1.349 cortes PC24, 827 PC53 y 960 aleatorias). El segundo
banco repite 15.997 registros de los bancos históricos y el primer
estudio, además de 1.228 entradas nuevas y 192 semillas PM/IEM/C1.
No hay discrepancias en el modelo. Algunos bancos previos pueden
contener recetas repetidas; no se presentan como entradas únicas.
Se discriminan ambos anchos del producto y el denominador, y se
reproducen asimismo las antiguas transiciones observadas entre
24 y 31. La [referencia extendida](../verification/fpatan_reduced_no_rotation_extended_reference.py)
queda preparada para enlazarla con el productor serial. La ruta sin
giros puede usar el comparador restaurador existente para la parte
entera (B>=A) y los 66 bits fraccionales, y seleccionar el exponente
del cuadrado mediante 2(d−15). PC24 puede retirarse antes del
cuadrado; PC53 conserva la escala fija sin acumular ángulos.
La admisión, el tag de destino y la latencia deben probarse de
nuevo; no se atribuye aún ningún ahorro de recursos a esta idea.

## Extremo X=Y (solo software)

El barrido adicional de 24 significandos/escalas, las tres PC y los
cuatro RC tiene 288 observaciones. Todas producen
`3FFE:C90FDAA22168C235`, estado 3820h y tag 3FFFh. Las 96 semillas
PM/IEM/C1 también coinciden. Es π/4 en la palabra extendida observada;
no depende del PC ni RC. Queda pendiente admitir esta igualdad en
el secuenciador junto con el tramo sin rotaciones. No se ha alterado
la guarda estricta 0<Y<X.

## Ajuste aislado MiSTer

| Cyclone V 5CSEBA6U23I7, servicio 48 MHz | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| PC24/53 + PC64 vectoring común | 19.585 | 10.346 | 2 | +1,568 / +0,252 | +12,260 / +0,119 |

Frente a 19.370 ALM y 10.343 registros de la fase PC64, se añaden
215 ALM y tres registros; ninguna M10K adicional. Ambos ajustes
antes y después de explicitar el descarte de bits tienen idénticas
métricas y márgenes. Se excluye CPU, placa y refit completo.

R3 permanece intacto. No se programa un RBF nuevo y no se prueba aún
un 8087 original. En la campaña se reservan 384 nuevas recetas
PC24/53, 1.168 acumuladas, sin cambiar P87ALL. [Plan físico](../evidence/fpatan-reduced-vectoring-physical-plan-20261208.json).

[Recibo](../evidence/fpatan-reduced-vectoring-20261208.json).

**Continuación:** el [productor sin giros e igualdad](fpatan-no-rotation.md) lleva a RTL ambos modelos que en esta fase eran exclusivamente software.
