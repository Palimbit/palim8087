# Registro de respuesta de FRNDINT en MiSTer

Fecha 2026-11-18. Base `01094ab63c9de8a762cce8aecac2b99b8cc6ca7e`. A 50 MHz internos, TimeQuest identificó una ruta de 15 niveles entre `tracker|command_opcode[3]` y el borrado del registro `round_integer_unit|response_data[11]`. La ruta pasaba por la cancelación y el arbitraje de la solicitud.

FRNDINT conserva los operandos capturados para la respuesta inmediata de cero, infinito o NaN y devuelve cero en los rechazos que lo requieren. El resultado calculado se registra con el estado local y `step_enable`. El secuenciador conserva la prioridad de INIT sobre el estado y la validez de la respuesta. El dato interno puede cambiar en un flanco de cancelación, cuando la respuesta es inválida. La operación siguiente actualiza el dato que necesita antes de hacerlo válido.

## Ajuste del coprocesador aislado

Quartus Prime Lite 21.1.0 Build 842. `palim8087_pin_slice` con puertos virtuales en el Cyclone V 5CSEBA6U23I7 de MiSTer/DE10-Nano. Se ajustó cada frecuencia por separado. Los modelos son Slow 1100 mV 100 °C y Fast 1100 mV −40 °C. El tamaño abarca el coprocesador implementado y su interfaz digital.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) | Cambio de slow setup (ns) |
| --- | ---: | ---: | ---: | --- | --- | ---: |
| 48 MHz | 9336 | 5442 | 2 | +2,324 / +0,246 | +12,432 / +0,117 | −0,453 |
| 50 MHz | 9345 | 5442 | 2 | +1,999 / +0,247 | +11,684 / +0,117 | +0,255 |

Se conserva el cambio por la mejora a 50 MHz y el margen positivo en los dos objetivos. Frente a la base, el coste es de 11 ALM a 48 MHz y 19 ALM a 50 MHz, más un registro en cada ajuste. FRNDINT sale de la lista de las cinco rutas más ajustadas a 50 MHz. Los nuevos extremos son `tracker|command_opcode[6] → numeric_slice|state.CONTEXT_WAIT` a 48 MHz y `bridge|host16.odd_segment → arithmetic|response_exceptions[4]` a 50 MHz.

## Regresiones

- 3.952 vectores en el kernel con el oráculo racional y 3.952 secuencias en el secuenciador numérico. Se comprueban resultados, etiquetas, excepciones, cancelación, pausas y retención por contrapresión. La comparación con el kernel anterior evalúa 69.125 flancos del reloj, incluidos 8.144 con respuesta válida. Los campos válidos, el contador, la admisión y el estado ocupado coinciden.
- 640 escenarios emparejados por pines. Se probaron 80 operandos y modos por configuración con FRSTOR, FRNDINT y lectura posterior de la pila. Se combinaron 8086 y 8088, READY variable y perfiles nominales de 8 y 10 MHz externos con cada frecuencia de servicio. Los perfiles fraccionarios comienzan en fase 0. Coinciden 2.708.414 instantes de las señales públicas y los 44.480 ciclos de transferencia observados. Las 640 cesiones terminan un reloj externo después del fin de T4. El banco conserva las comprobaciones de admisión de cabecera y de acuses. Incluye operandos con signo, fracciones, redondeos al empate, enteros grandes y D o P sin máscara.
- El banco extendido supera 2.585.892 comprobaciones, incluidas las de FRNDINT, FSQRT, FXTRACT y transferencias. Verilator supera 69 configuraciones.

Los perfiles de 8 y 10 MHz representan relaciones de flancos en simulación. Los tiempos originales por instrucción, el reloj real del PCS86, la integración del PC y la validación en placa quedan pendientes. Las cifras de área corresponden al RTL actual, con las trascendentales generales experimentales desactivadas.

Los recibos `evidence/frndint-response-*.json` fijan fuentes, herramientas, resultados y hashes. Las ondas comprimidas, la receta `compare_frndint-v3.py` y los informes de Quartus se conservan en `<builds>/palim8087-frndint-20261118/build`.
