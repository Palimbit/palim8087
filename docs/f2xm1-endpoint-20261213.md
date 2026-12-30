# F2XM1 en el límite del redondeo subnormal

El productor experimental admite más operandos de exponente sesgado 1
con U enmascarada. Se estrecha el extremo superior de la cota del
producto desde `B17217F7D1CF79AC82` hasta `B17217F7D1CF79AC81` a
escala Q72. La cota inferior sigue siendo `B17217F7D1CF79AB8A`.
El extremo nuevo es el menor entero que alcanza el recíproco del
menor de los dos divisores candidatos en esa escala. Se conserva
el rango de ambos candidatos y el umbral entre normal y subnormal.

Cada palabra nueva debe coincidir para ambos divisores con redondeo
directo y con redondeo previo en las rejillas binarias ensayadas.
Se publica C1 únicamente cuando también coincide el incremento del
último redondeo. La decisión se publica tras las cinco escrituras de
ST(0), junto al estado. Los cuatro significandos con posibles cocientes
exactos siguen sujetos a diagnóstico. La opción general sigue
desactivada por defecto.

En el silicio, el análisis de FSCALE identifica el desplazamiento
para generar el desnormal, seguido del ajuste a la precisión
seleccionada. La conexión con la división corta de F2XM1 y las
incertidumbres sobre divisor y GRS están registradas en el
[informe del mínimo normal](f2xm1-minimum-exponent.md).
[Análisis del ajuste original de FSCALE](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html).

## Resultados

| Precisión | Palabras antes excluidas | C1 ahora determinado en palabras ya admitidas |
| --- | ---: | ---: |
| 24 bits | 52 | 23 |
| 53 bits | 56 | 17 |
| 64 bits | 62 | 1 |

La captura nueva de E8087 1.3 cruza 307 entradas con ambos valores
iniciales de C1. Incluye 48 controles que siguen en diagnóstico y 48
controles ya cubiertos. Coinciden todas las palabras aceptadas, etiquetas
y banderas, con 10.274 comprobaciones mediante aritmética racional.
En 5.500 observaciones archivadas pasan 3.967 admitidas por la cota
actual. Entre ellas hay tres palabras antes excluidas y 28 C1 nuevos.

El secuenciador pasa 2.456 vectores con los ocho valores de TOP, ambos
estados de PM e IEM y 784.888 comprobaciones. Se detectan las dos
diferencias esperadas al volver a la cota anterior, una de admisión y
otra de C1. Pasan 74 perfiles de Verilator.

La simulación de pines pasa 2.456 escenarios y 170.688 ciclos en
ocho perfiles de 8086/8088 a 8/10 MHz externos y 48/50 MHz internos.
Los cambios de estado siguen a la escritura del resultado. RQ/GT
regresa en T4+1 y la cadencia sin espera se mantiene en cuatro relojes.

El ajuste aislado de MiSTer a 48 MHz internos da 21.121 ALM, 10.527 registros, dos M10K y +1,579 ns de setup slow. La regresión histórica pasa 14.264 vectores, incluidos el resultado normal y U sin máscara. El ajuste completo sigue pendiente.

Se reservan 120 comparaciones para el PCS 86 con C1 de entrada 0 y 1.
Hay 72 de palabras nuevas, 24 de C1 y 24 controles diagnósticos.
Quedan 4.977 recetas pendientes de consolidar en la campaña DOS.
La elección del divisor y del redondeo interno del chip original
sigue pendiente para los casos que aún difieren entre hipótesis.

## Reproducción

Ejecutar `tools/probe_f2xm1_endpoint.py --output <captura>` en el
laboratorio de E8087 1.3. Usar su `result.json` como `--capture` de
`tools/check_f2xm1_endpoint.py` para repetir el secuenciador, los pines
y los dos controles con el extremo anterior. Los recibos enlazan
las fuentes, el plan, los resultados y las ondas archivadas.

[Recibo técnico](../evidence/f2xm1-endpoint-20261213.json) ·
[Plan físico](../evidence/f2xm1-endpoint-physical-plan-20261213.json).
