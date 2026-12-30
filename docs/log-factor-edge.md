# FYL2X y FYL2XP1 en el exponente −2

La opción experimental `EXPERIMENTAL_LOG_FACTORS`, desactivada por
defecto, amplía el desplazamiento de FYL2X (X−1) y FYL2XP1 (X) con Y
normal. Se probó junto a `EXPERIMENTAL_LOG_TINY_FULL` y la selección
`EXPERIMENTAL_LOG_PRECISIONS=4'b1101`. El valor absoluto del argumento
plegado queda por debajo de un tercio, por lo que la reducción comienza
en el factor 2. El redondeo del producto y la retirada del resultado
usan el secuenciador anterior.

| Instrucción | Frontera aplicada al valor de 80 bits |
| --- | --- |
| FYL2XP1 | X normal de ambos signos con magnitud inferior a 1−√2/2. Último significando en exponente −2: `95F619980C4336F7`. |
| FYL2X con X < 1 | Desde `3FFEB504F333F9DE6485`, el primer valor mayor que √2/2. |
| FYL2X con X > 1 | Hasta `3FFFB504F333F9DE6483`. El valor siguiente todavía está por debajo de √2 y usa otra reducción en E8087 1.3. |

La admisión de FYL2XP1 cubre el intervalo de X normal documentado con
Y normal. Las fronteras se deducen sobre los significandos enteros y se
ensayaron sus vecinos representables. [Base documental](transcendental-basis.md).

## Resultados

- 1.056 observaciones nuevas, 528 por instrucción, coinciden con E8087 1.3
  en resultado, etiqueta, C1, estado y eventos. Incluyen tres precisiones,
  cuatro redondeos y subdesbordamiento con y sin máscara.
- El secuenciador pasa 7.329 vectores tanto con publicación de C1 como
  sin ella y seis controles negativos con la reducción deshabilitada.
  Pasan 96 cancelaciones FNINIT, 524.376 comprobaciones de admisión,
  las regresiones de desplazamientos menores y 74 perfiles de Verilator.
- Los 16 perfiles de pines cubren 2.992 escenarios y 207.944 ciclos de bus
  simulados en 8086/8088 a 8 y 10 MHz externos, con servicio a 48 y 50 MHz.
  Las transferencias sin espera mantienen cuatro relojes y RQ/GT vuelve
  en T4+1 en cada escenario.
- El 8087 aislado en el Cyclone V de MiSTer ocupa 20.508 ALM, 10.469
  registros y dos M10K. El setup slow deja +0,430 ns a 48 MHz internos.
  [Ocupación y temporización](current-resources.md).

## Reducción general de FYL2X

En el primer barrido se intentó admitir también el último valor inferior
a √2, `3FFFB504F333F9DE6484`. Las siete diferencias se concentraron en ese
argumento. Un sondeo de 312 observaciones examinó 13 valores alrededor
de la frontera. En el valor de transición, `1 − |log₂(X/2)|` coincide
en 24 de 24 casos, frente a 15 de 24 con la reducción directa. Para los
valores superiores la misma regla conserva diferencias. Otra prueba con
432 productos de FYL2X general compara siete políticas de redondeo del
exponente y la fracción. La mejor reproduce 274 resultados. Los dos
sondeos se guardan como evidencia para el siguiente tramo.

La fase posterior incorpora la reconstrucción general de FYL2X hasta
una cota de Y que evita el desbordamiento. Quedan esa frontera, la
comparación con el chip original y el ajuste completo del PC1512.
[Normalización general](fyl2x-normalization.md).
[Recibo técnico](../evidence/log-edge-20261213.json) ·
[Pruebas físicas reservadas](../evidence/log-edge-physical-plan-20261212.json).
