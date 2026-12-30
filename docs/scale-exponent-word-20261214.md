# FSCALE con desnormal y palabra extrema de exponente

Fecha 2026-12-14. Este caso requiere un desnormal canónico no nulo en ST(0)
con etiqueta especial, D enmascarada, U sin máscara y un factor normal con
etiqueta válida en ST(1). Sea n el factor truncado hacia cero. La ruta
extrema cubre −32.768 ≤ n ≤ −24.577.

La palabra de 16 bits que contiene signo y exponente es
`((n + 24577) mod 65536) OR (signo original << 15)`. Los 64 bits del
significando se conservan. La etiqueta de ST(0) pasa a válida, también
cuando el exponente del resultado es cero o 7FFFh.

| Factor truncado | Entrada positiva | Entrada negativa |
| --- | --- | --- |
| −24.576, control adyacente | 0001h | 8001h |
| −24.577 | 0000h | 8000h |
| −24.578 | FFFFh | FFFFh |
| −32.768 | E001h | E001h |

El suplemento de Intel describe el ajuste de U sin máscara como una
suma de 24.576 en un destino de registro. El análisis del chip muestra
esa suma en el camino de excepción y documenta el bus de 16 bits que
transporta conjuntamente signo y exponente. La operación OR concreta
y la etiqueta en la frontera se infieren de la coincidencia de las
capturas de software. [Suplemento numérico de Intel, índice del archivo](https://mark-ogden.uk/files/intel/publications/) ·
[Análisis del ajuste FSCALE](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html) ·
[Bus de signo y exponente en los registros](https://www.righto.com/2026/05/microcode-inside-intel-8087-floating.html).

El secuenciador señala D y U a la retirada, tras los cinco acuses de
escritura de ST(0). D sin máscara sigue teniendo precedencia y conserva
el contexto. ST(1), los demás registros, TOP y la cadencia del bus se
comprueban junto al resultado. La [revisión posterior con entrada normal](scale-normal-extreme-20261214.md)
cubre también U y O sin máscara. Quedan D enmascarada en ST(1), los tiempos
nativos y el contraste en el PCS 86.

En la revisión 1.1 se observaron dos diferencias de excepción. En 708
casos dirigidos solo queda D. En los 120 factores fraccionarios repetidos
con D enmascarada se añade P. De ellos, 60 dirigidos tampoco guardan U.
Las dos revisiones coinciden en la palabra y la etiqueta en las 1.657
repeticiones. El contraste físico pendiente debe leer los flags brutos y
la palabra, con los cuatro modos de redondeo.

## Evidencia

- 9.584 coincidencias con E8087 1.3 de
  palabra, etiqueta y excepciones. El recorrido incluye los 8.192 factores
  enteros del extremo. Otras 7.744 observaciones
  repiten la fase de rango con la regla ampliada.
- La revisión 1.1 repite 1.657
  casos. Difiere en 828
  estados de excepción, 0
  palabras y 0 etiquetas.
  El modelo conserva las excepciones de 1.3 y la regla documentada de U
  sin máscara. C1 y C2 de entrada se dejan a cero en estas repeticiones.
- 37.408 contextos de secuenciador y
  8.253.844 comprobaciones. Se detectan
  12 variantes con errores, incluidos el
  borrado de un bit de signo y la reclasificación de la etiqueta.
  Pasan 12.320 secuencias históricas y
  74 perfiles de lint.
- 1.728 escenarios de pines en ocho perfiles
  8086/8088, a 8/10 MHz externos y 48/50 MHz internos. Los
  120.096 ciclos mantienen la cadencia
  elegible de cuatro relojes y RQ/GT un reloj después de T4.
  [Ocupación aislada en MiSTer](current-resources.md).

## Reproducción

1. Ejecutar `tools/probe_scale_exponent_word.py --output <directorio>`.
   El plan cubre todos los factores enteros del extremo, cruces con ambos
   signos en los bordes, fracciones y D sin máscara. El contraste anterior
   usa el runtime E8087 1.1 con la interfaz 1.3 y C1/C2 iniciales a cero
   para ambas versiones en las repeticiones.
2. Repetir `tools/probe_scale_denormal_range.py` para la matriz de rango.
3. Ejecutar `tools/check_scale_denormal_finite.py` con `--capture` de la
   fase finita, `--range-capture` de la matriz de rango, `--word-capture`
   de esta fase y `--iverilog-bin`. El fixture lleva la etiqueta esperada
   junto con la palabra cruda. La comprobación de etiqueta usa ese campo.
4. Ejecutar `tools/check_scale.py`, `tools/check_lint.py` y reservar los
   casos del PCS 86 con `tools/plan_scale_exponent_word_physical.py`.
   [Plan DOS](../evidence/fscale-exponent-word-physical-plan-20261214.json).

[Recibo con hashes y configuración](../evidence/fscale-exponent-word-20261214.json).
