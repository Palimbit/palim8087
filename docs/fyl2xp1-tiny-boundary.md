# FYL2XP1 en el límite de subdesbordamiento

Con `EXPERIMENTAL_LOG_TINY_FULL=1` y la precisión correspondiente
habilitada en el productor de logaritmos, FYL2XP1 acepta X normal
con exponente de −16382 a −79 e Y normal en toda su escala, de ambos
signos. El perfil admite PC24, PC53 y PC64 y los cuatro modos de redondeo.
El dominio anterior de producto normal y la formación del coeficiente
se describen en [FYL2XP1 diminuto](fyl2xp1-tiny-normal.md).

## Resultado y excepciones observados en E8087 1.3

El productor conserva el exponente con signo. Primero redondea el
producto normalizado en la precisión elegida. Un acarreo puede convertir
el producto en el menor normal y evitar U. Si tras ese redondeo el
exponente sesgado sigue siendo cero o negativo, la salida depende de UM.

| Control | Palabra y etiqueta | Excepciones |
| --- | --- | --- |
| UM=0 | Exponente ajustado en +6000h, significando normal redondeado y etiqueta válida | U y P |
| UM=1, RC=0 o RC=3 | Exponente cero y segundo redondeo, etiqueta especial o cero | U y P |
| UM=1, RC=1 o RC=2 | Exponente cero y segundo redondeo, etiqueta especial o cero | P |

La segunda operación desplaza el producto original, conserva el bit
pegajoso y reutiliza el redondeador. Se limita el desplazamiento a
65 pasos, suficientes para descartar incluso la guarda de PC64.
Hay 52 observaciones nuevas con exponente cero y J=1 tras el segundo
redondeo, con etiqueta especial. El perfil C1 registra el incremento
que queda por hacer después de tener en cuenta el acarreo del primer
redondeo sobre los bits que se pierden. La máscara de bits definidos
conserva C1 como observación empírica.

## Pruebas

- Se congelaron 6.240 predicciones antes de consultar la imagen enlazada
  de E8087 1.3. Coinciden la palabra de 80 bits, etiqueta, TOP, U/P,
  C1, control guardado y eventos del manejador. Se observaron 1.914
  retornos del manejador. Los cruces incluyen UM, PM e IEM.
- Con 1.920 observaciones anteriores, se reproducen 8.160 vectores
  (7.968 combinaciones X/Y/CW distintas) tanto con C1 activo como
  desactivado. Pasan 5.092.856 comprobaciones por configuración.
  Cuatro mutaciones detectan el rechazo anterior, U en redondeos
  dirigidos, un exponente ajustado incorrecto y la pérdida del acarreo.
- Otros 396 casos recorren las distancias 1 a 66 en PC24/53/64 y
  ambos signos de X. El último paso comprueba la saturación del contador.
  El banco reproduce los resultados de E8087 en 271.104 comprobaciones.
- 54 cancelaciones FNINIT en 12 contextos verifican pausas antes de
  la retirada, inicio y fin del desplazamiento, segundo redondeo,
  escritura parcial y metadatos. Se comprueba que no se adelantan
  el acuse, el cambio de TOP ni la interrupción.
- Se repiten los 2.592 casos de producto normal por perfil C1,
  960 referencias por estado de la opción, los 29.346 casos históricos
  y 64 controles con el productor deshabilitado. Pasan 73 perfiles
  de Verilator.
- 342 escenarios por perfil de pines dan 2.736 ejecuciones y 190.152
  ciclos de bus con 8086/8088 a 8/10 MHz externos y 48/50 MHz de servicio.
  Las transferencias sin espera mantienen cuatro relojes y las 2.736
  devoluciones de RQ/GT se producen en T4+1.

[Recibo y huellas](../evidence/log-tiny-boundary-20261212.json) ·
[Plan de 254 casos físicos](../evidence/log-tiny-boundary-physical-plan-20261212.json).

## Ajuste aislado

A 48 MHz de servicio y con puertos virtuales, el 8087 y su interfaz
digital ocupan 19.900 ALM, 10.374 registros y dos M10K en la FPGA de
MiSTer. Pasan las cuatro comprobaciones de temporización interna.
El margen slow de setup es +1,922 ns. [Medidas](current-resources.md).

## Límites

El perfil está apagado por defecto. El 8087 original del PCS 86 sigue
pendiente para contrastar estas excepciones, C1 y los tiempos.
La simulación del bus mide el protocolo digital del proyecto.

En una copia aislada de simulación se probó la misma política para los
desplazamientos de −78 a −16. Se habilitó el producto por debajo de
la guarda 2 para ambas operaciones. Pasaron 1.152 casos FYL2XP1 y 786
FYL2X contra E8087 1.3 en el secuenciador. El [siguiente ajuste](log-offset-boundary.md)
integra ese tramo con las guardas históricas revisadas y las pruebas de pines.
La reducción general por factores para desplazamientos mayores continúa
pendiente.
