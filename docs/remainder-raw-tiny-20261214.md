# FPREM con pseudoceros y divisor infinito

Fecha 2026-12-14. Se cubren dos retornos de FPREM con las etiquetas
coherentes de un 8087. Un pseudocero tiene significando cero, exponente
sesgado entre 1 y 32766 y etiqueta válida.

| Dividendo ST(0) | Divisor ST(1) | Resultado | C2 |
| --- | --- | --- | --- |
| Pseudocero o no normalizado con J=0 | Infinito canónico de cualquier signo | Palabra completa de ST(0), con etiqueta válida | 0 |
| Pseudocero | Normal con exponente mayor que el del dividendo | Palabra completa de ST(0), con etiqueta válida | 0 |
| Pseudocero | Normal con diferencia de exponente de 0 a 63 | Cero verdadero, con el signo de ST(0) | 0 |
| Pseudocero | Normal con diferencia de exponente de 64 o más | Cero verdadero, con el signo de ST(0) | 1 |

La resta para decidir C2 usa los exponentes codificados. Los retornos no
señalan excepciones nuevas. El RTL escribe C0/C1/C3 brutos a cero y
cualifica C2. Con divisor infinito se cubren tanto no normalizados
diminutos como los que podrían normalizarse dentro de rango. Las parejas
de entrada cero verdadero o normal con divisor infinito conservan su
política de códigos de condición previa.

La publicación de ST(0), etiqueta y códigos de condición espera los cinco
acuses de escritura. Se conservan ST(1), los demás registros y TOP. El
banco comprueba cancelación durante lectura, espera de FPREM y escritura
parcial. Repetir el FPREM del último renglón con el mismo divisor completa
el cero en la siguiente instrucción con C2 a cero.

Intel S-70 describe los pseudoceros e Intel S-73 da el dividendo como
resultado con divisor infinito. S-34 establece C2 como indicador de
reducción parcial. La frontera del pseudocero con divisor normal y los
bits brutos de estas rutas se contrastaron con el software Intel E8087
1.3 y su runtime 1.1 con la interfaz 1.3. [Suplemento numérico de Intel, índice del archivo](https://mark-ogden.uk/files/intel/publications/).

## Evidencia y límite pendiente

Coinciden 2.456 contextos E8087 1.3 en palabra, etiqueta, excepciones y
códigos de condición brutos. Coinciden los 145 contextos repetidos en
1.1. El contraste dirigido adicional del pseudocero finito cubre 384
contextos en cada runtime, con diferencias de exponente alrededor de
−1, 0, 63 y 64.

Los 72 controles de software incluyen no normalizados no nulos con
divisor finito y D con divisor infinito. El sondeo amplio detectó que
algunos dividendos diminutos con divisor finito se devuelven crudos y
otros cambian de formato o señalan U. Esa política requiere una matriz
propia antes de sustituir la normalización seleccionada en el RTL. La [fase siguiente](remainder-finite-tiny-20261214.md) incorpora esa matriz
y los desnormales con divisor infinito. El contraste en el PCS 86 y el
calendario original siguen pendientes.

## Regresiones RTL y pines

- 4.932 contextos del secuenciador y
  1.114.127 comprobaciones. Se detectan
  9 variantes con errores, incluidos la
  retirada anticipada, el borrado de C2 parcial y la normalización
  de la palabra que se debía conservar.
- Pasan 35.112 casos de unidad, 11.477
  secuencias históricas, la [regresión de reducción parcial](remainder-partial.md)
  y 74 perfiles de lint.
- 1.504 escenarios de pines en ocho perfiles 8086/8088
  a 8/10 MHz externos y 48/50 MHz internos. Los 104.528
  ciclos preservan cuatro relojes de cadencia elegible y RQ/GT un reloj
  después de T4. [Ocupación aislada en MiSTer](current-resources.md).

## Reproducción

El recibo histórico corresponde a los generadores de la revisión `16a634a`.

1. Ejecutar `tools/probe_fprem_raw_tiny.py --output <directorio>`.
2. Ejecutar `tools/check_fprem_raw_tiny.py` con `--capture` y `--iverilog-bin`.
3. Ejecutar `tools/check_remainder.py`, `tools/check_remainder_partial.py` y
   `tools/check_lint.py`.
4. Reservar las recetas con `tools/plan_fprem_raw_tiny_physical.py`.
   [Plan DOS](../evidence/fprem-raw-tiny-physical-plan-20261214.json).

[Recibo con hashes y configuración](../evidence/fprem-raw-tiny-20261214.json).
