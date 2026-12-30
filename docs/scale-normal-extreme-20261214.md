# FSCALE con palabra extrema y operandos normales

Fecha 2026-12-14. ST(0) y ST(1) son normales finitos con etiqueta válida.
Sea e el exponente sesgado de ST(0), n el factor truncado hacia cero y
s = e + n. Con subdesbordamiento U sin máscara, se suma 24.576 a s. Con
desbordamiento O sin máscara, se resta. Se guarda la palabra ajustada de
16 bits y se aplica OR con el bit de signo original. Los 64 bits del
significando quedan íntegros, con etiqueta válida.

| s | Excepción | ST(0) positivo, palabra alta | ST(0) negativo, palabra alta |
| --- | --- | --- | --- |
| −32.767 | U | E001h | E001h |
| −24.577 | U | FFFFh | FFFFh |
| −24.576 | U | 0000h | 8000h |
| −24.575 | U | 0001h | 8001h |
| 57.342 | O | 7FFEh | FFFEh |
| 57.343 | O | 7FFFh | FFFFh |
| 65.533 | O | 9FFDh | 9FFDh |

El exponente de todos unos se guarda con etiqueta válida. El secuenciador
publica ST(0), la etiqueta y la excepción U u O tras los cinco acuses de
RAM. Conserva TOP, ST(1) y los otros seis registros. La simulación comprueba
el caso pendiente con IEM abierto y cerrado, la cancelación mediante INIT
y la cadencia del bus de FRSTOR.

El suplemento de Intel, S-19/S-20, documenta ajustar el exponente,
guardar el resultado y solicitar interrupción para un destino de registro.
El análisis del 8087 muestra la suma o resta de 6000h seguida del
almacenamiento. La formación de la palabra extrema se contrasta con
capturas de software. [Suplemento numérico de Intel, índice del archivo](https://mark-ogden.uk/files/intel/publications/) ·
[Análisis del ajuste FSCALE](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html).

## Evidencia de software

E8087 1.3 coincide en 2.224 contextos normales, incluidos al menos 512
casos de cada salida extrema, 960 de frontera y 240 con factor fraccionario.
El runtime 1.1 con la interfaz 1.3 repite 357 contextos con C1/C2 de entrada
a cero en ambas versiones. Coinciden todas las palabras y etiquetas.
Difieren 297 estados de excepción. En los 240 factores fraccionarios de
esa comparación, 1.1 añade P. En los modos dirigidos omite U u O, tanto en
parte de los casos fraccionarios como en 57 enteros. El modelo integra los
flags de 1.3 para esta salida. El contraste con el 8087 físico está pendiente.

## Sondeo de salida enmascarada

Se sondearon 192 controles vecinos en E8087 1.3. Coinciden los 96 de O
enmascarada. En U enmascarada hay 66 diferencias entre 96 casos. Incluyen
el recorte a la precisión seleccionada, la omisión de U en los modos
dirigidos y la etiqueta especial cuando el redondeo alcanza J=1 con
exponente cero. Por ejemplo, con CW 08FFh, ST(0) = 00018000000000000001h
y un factor de −1, E8087 devuelve 00004000010000000000h y P. La revisión de
esta fase devolvía 00004000000000000001h y U/P. La [revisión posterior](scale-masked-normal-20261214.md)
cierra las 66 diferencias frente a E8087 1.3.

## Regresiones RTL y pines

- 41.856 contextos de secuenciador y
  9.250.297 comprobaciones. Se detectan
  16 variantes con errores, incluidos la
  retirada prematura y el rechazo de la palabra extrema con entrada
  normal. Pasan 94.239 casos primitivos,
  12.320 secuencias históricas y
  74 perfiles de lint.
- 2.800 escenarios de pines en ocho perfiles
  8086/8088, a 8/10 MHz externos y 48/50 MHz internos. Los
  194.600 ciclos mantienen la cadencia
  elegible de cuatro relojes y RQ/GT un reloj después de T4.
  [Ocupación aislada en MiSTer](current-resources.md).

## Reproducción

1. Ejecutar `tools/probe_scale_normal_extreme.py --output <directorio>`.
2. Ejecutar `tools/check_scale.py`. Se añaden 16.383 casos primitivos,
   uno por exponente ajustado extremo. El signo se alterna en el recorrido
   y se cubren ambos signos en las fronteras.
3. Ejecutar `tools/check_scale_denormal_finite.py` con las opciones
   `--capture`, `--range-capture` y `--word-capture` de las fases previas.
   Añadir `--normal-capture` de esta fase.
4. Ejecutar `tools/check_lint.py` y reservar las recetas con
   `tools/plan_scale_normal_extreme_physical.py`.
   [Plan DOS](../evidence/fscale-normal-extreme-physical-plan-20261214.json).

[Recibo con hashes y configuración](../evidence/fscale-normal-extreme-20261214.json).
