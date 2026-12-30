# Reducción por factores de FYL2X y FYL2XP1

El perfil opcional amplía el [tramo pequeño](log-offset-boundary.md)
a desplazamientos de magnitud desde 2⁻¹⁵ hasta 1/4, excluido 1/4.
Para FYL2X se mide X−1 y para FYL2XP1 se mide X. Se admiten operandos
normales con Y de cualquier signo y exponente normal. Se ensayaron
PC24, PC53, PC64 y los cuatro RC. La precisión reservada sigue excluida.

Se activa con `EXPERIMENTAL_LOG_FACTORS=1`,
`EXPERIMENTAL_LOG_TINY_FULL=1` y la selección de precisiones
`EXPERIMENTAL_LOG_PRECISIONS=4'b1101`. Por defecto permanece apagado.

## Regla inferida del software

La estructura de reducción y reconstrucción procede de las [referencias de Nave y Kahan y los
primeros ensayos](log-pseudodivision.md). Las escalas y el manejo de los bits bajos son hipótesis
propias contrastadas con E8087 1.3. La [referencia entera](../verification/log_factor_fixed.py)
genera las constantes a partir de la tabla racional de F2XM1 y las correcciones empíricas
documentadas en esa referencia. Durante esta validación se comprobaron las catorce palabras frente
al RTL. La ROM física del 8087 sigue sin confirmar.

1. Si el desplazamiento d es negativo se parte de −d. Para d positivo
   se reutiliza el cociente d/(1+d) del productor anterior.
2. Para k de 2 a 15 se acepta la transformación r + r·2⁻ᵏ − 2⁻ᵏ
   cuando el resultado es no negativo. El RTL omite los términos
   iniciales imposibles. Cada aceptación trunca a una unidad 2⁻⁽⁶⁶⁺ᵏ⁾.
   Si el primer factor admitido tiene r menor que 2⁻ᵏ se conserva una
   posición más, con un máximo de 81 posiciones fraccionarias.
3. El divisor y la corrección cuadrática operan con exponente fijo −16.
   Normalizar antes de dividir pierde la escala observada junto a las
   cancelaciones. El producto de la semilla se trunca a 81 posiciones fraccionarias.
4. Se suman en orden inverso los logaritmos de los factores retenidos.
   Se desplaza una posición por etapa. Se conservan las 68 posiciones
   de la última suma, incluido el posible acarreo, hasta multiplicar por Y.
   El redondeador y la retirada del resultado se reutilizan sin cambiar
   los acuses.

## Validación reproducible

- Los cuatro bancos de diciembre aportan 2.184, 864, 936 y 312 casos.
  Se recuperan los dos testigos PC64 originales y los seis intervalos
  de las tres precisiones. Los 240 productos de esos intervalos se
  repiten en el secuenciador.
- Se reconstruyeron 176 intervalos con 1.699 productos y otros 284
  con 2.149 productos dirigidos al acarreo. Dos de los últimos
  excluyen todos los puntos normalizados a 67 bits. El modelo satisface
  los 460 intervalos. La repetición del primer banco conserva los
  resultados. El secuenciador reproduce los 4.088 productos adaptativos.
- El lote independiente congeló las predicciones antes de llamar a
  E8087. Coinciden 417 FYL2X y 1.560 FYL2XP1 en resultado, etiqueta,
  control guardado, estado con máscara 3A3Fh y eventos. Incluye 505
  entradas al manejador. Descartar el bit inferior ante acarreo altera
  211 palabras. Suprimir el bit extra inicial altera 14. Las dos
  mutaciones del RTL fallan en el destino previsto.
- Pasan los 6.273 vectores históricos y nuevos con y sin publicación de
  C1, con 4.005.099 comprobaciones por perfil. Los cuatro controles
  negativos detectan el rechazo con factores apagados. Se repiten los
  4.618 casos de la fase anterior con la opción activa. Con factores
  apagados pasan los 29.346 históricos, 64 controles y los 8.160 casos
  de U por opción C1. Pasan 74 perfiles de Verilator.
- El banco de admisión ejecuta 524.340 comprobaciones combinacionales
  sobre tres perfiles. Incluye los extremos 3/4 y 5/4 de FYL2X y todos
  los campos de exponente de X e Y. Es una prueba de admisión, con
  muestreo de los significandos.
- Las 96 cancelaciones FNINIT en doce contextos cubren inicio, reducción,
  reconstrucción, redondeo, escritura parcial y metadatos. Se comprueba
  la ausencia de acuse, cambio de TOP e interrupción prematuros.
- En 8086/8088, 8/10 MHz externos y 48/50 MHz internos se ejecutaron
  166 escenarios FYL2X y 290 FYL2XP1 por combinación. Son 3.648
  escenarios y 253.536 ciclos de bus simulados. Las ráfagas sin espera
  mantienen cuatro relojes y las devoluciones RQ/GT respetan T4+1.
- [Ajuste aislado](current-resources.md) a 48 MHz de servicio con
  puertos virtuales en 5CSEBA6U23I7. Se miden 20.412 ALM, 10.469
  registros y 2 M10K. El margen slow de setup es +0,523 ns.

## Límites

El sondeo separado de exponente −2 sobre una copia del modelo
coincidió en 384 observaciones FYL2XP1 y 324 FYL2X dentro del límite
de [FYL2XP1 documentado](transcendental-basis.md). La fase posterior
integra ese exponente con guardas de significando. Quedan la normalización
de FYL2X lejos de uno, otros formatos y excepciones, el calendario
nativo, la comparación con el 8087 físico y el ajuste completo del PC1512.
[Validación de los límites](log-factor-edge.md).

[Recibo y huellas](../evidence/log-factor-20261212.json) · [Prueba física
pendiente](../evidence/log-factor-physical-plan-20261212.json) ·
[Procedimiento](log-factor-reproduction.md).
