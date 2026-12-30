# Habilitación local de la aritmética en MiSTer

Fecha 2026-11-18. Base `ada7d8b80c96c0ff4be6fa1caab8b6fade840e4b`. La medida de referencia identificó una ruta de 15 niveles lógicos desde `command_modrm` hasta la habilitación de escritura del significando a 50 MHz internos. La decodificación, el arbitraje de respuesta y la cancelación alcanzaban señales de escritura de registros de una operación ya aceptada.

La máquina de estados de `palim8087_arithmetic` usa el estado local y `step_enable` para avanzar el cálculo en curso. El reconocimiento de una solicitud solo ocurre en IDLE. INIT conserva prioridad sobre el estado, la validez y el contador. En el flanco de cancelación pueden cambiar temporales y campos de respuesta inválidos. La respuesta queda invalidada en ese flanco y la siguiente operación vuelve a preparar sus datos antes de usarlos. La latencia por pasos de servicio y los flancos de respuesta válida se conservan. El sequenciador principal y la interfaz del bus conservan sus fuentes.

El primer ensayo aisló los registros de preparación. Desplazó la ruta peor a la habilitación de `magnitude` y redujo la holgura a ambas frecuencias. En el segundo ensayo faltaba el incremento de `elapsed`. El primer vector denso lo detectó y se restituyó el incremento antes de repetir el ajuste y las pruebas. Los informes de esos ensayos se conservan en sus respectivas carpetas. La entrega se mide con el RTL corregido.

| Servicio interno | Setup de la base (ns) | Primer ensayo (ns) | Versión final (ns) | Diferencia frente a la base (ns) |
| --- | ---: | ---: | ---: | ---: |
| 48 MHz | +2,014 | +1,605 | +2,777 | +0,763 |
| 50 MHz | +1,173 | +0,803 | +1,744 | +0,571 |

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | --- | --- |
| 48 MHz | 9325 | 5441 | 2 | +2,777 / +0,258 | +12,522 / +0,120 |
| 50 MHz | 9326 | 5441 | 2 | +1,744 / +0,259 | +11,633 / +0,120 |

Se usó Quartus Prime Lite 21.1.0 Build 842, Cyclone V 5CSEBA6U23I7 de MiSTer, con `palim8087_pin_slice` y puertos virtuales. La medida abarca el coprocesador implementado y su interfaz digital. La CPU anfitriona, la integración de cada PC y las trascendentales pendientes quedan fuera de estas cifras. Se utilizaron los modelos Slow 1100 mV 100 °C y Fast 1100 mV −40 °C del banco existente y el mismo criterio de setup/hold que en la base. Las dos frecuencias se ajustaron por separado. Las rutas de setup más ajustadas son las siguientes.

- A 48 MHz, `palim8087_cpu_bus_capture:capture|faulted → palim8087_numeric_slice:core|operand_b[23]`.
- A 50 MHz, `palim8087_cpu_tracker:tracker|command_opcode[3] → palim8087_round_integer:round_integer_unit|response_data[11]`.

Se compararon 49.152 solicitudes con el kernel congelado de la base. Coincidieron la aceptación, `working`, la validez y todos los campos válidos, incluido el contador, durante 1.967.515 flancos de servicio. El banco verifica cuatro pausas de preparación, diez puntos de cancelación, resultados retenidos, recuperación y aceptación simultánea con consumo de respuesta. Los seis fallos deliberados del banco denso siguen siendo detectables. El banco completo incluye 21.285 vectores aritméticos, 12.480 secuencias de memoria, 160 casos de colisión WAIT/FNINIT/RQ/GT y 69 configuraciones de lint.

Los bancos integrados compararon 13.969.214 instantes de ondas públicas en 32 configuraciones, con 3.072 casos y 9.216 comandos. Se incluyen 8086 y 8088 con READY libre y variable. Los perfiles nominales de 8 y 10 MHz se ensayaron a 48 MHz de servicio con las relaciones 6 y 24/5 y a 50 MHz con las relaciones 25/4 y 5. Se comprobaron las cuatro fases de inicio de 25/4. Coincidieron los pines observados, BUSY, INT, respuestas, estado y punteros. En estos recorridos se conservan la admisión completa de la cabecera y las devoluciones un reloj después de T4. Los casos y resultados numéricos provienen de los bancos del proyecto.

Quedan pendientes los calendarios originales de instrucción, la frecuencia y el comportamiento del chip del PCS86, las instrucciones fuera de cobertura y la validación en placa y de cada PC consumidor. La campaña DOS acumulada 30FB409E9289F8D1 se mantiene disponible para el contraste físico.

Los informes, ondas y recetas quedan en `<builds>/palim8087-decoder-control-20261118/build`. Los recibos de Git comienzan por `evidence/decoder-control-`. Se registra cada fuente medida y la revisión de referencia de las comparaciones.
