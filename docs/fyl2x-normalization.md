# FYL2X con normalización del exponente

El perfil experimental `EXPERIMENTAL_LOG_FACTORS` amplía FYL2X a X
normal positivo en todo su intervalo de exponentes y a Y normal de
ambos signos con exponente sesgado de 1 a 32751. Las potencias de dos
usan su productor específico cuando está habilitado. La ampliación exige además
`EXPERIMENTAL_LOG_TINY_FULL` y la selección de la precisión correspondiente.
El perfil está desactivado por defecto.

Para un significando inferior a `B504F333F9DE6484h` se usa la mantisa
normal y su exponente entero. A partir de ese significando se divide la
mantisa por dos y se suma uno al exponente. Esta guarda incluye el
último representable por debajo de √2 en la rama que divide por dos.
El residuo se procesa con el mismo cociente y la misma reducción por
factores que usaban las ventanas anteriores.

Con exponente entero distinto de cero, su bit superior determina la
escala de alineamiento. Se desplaza la magnitud de la fracción hacia
la derecha. Si se descarta algún uno se fija a uno el bit inferior de
las 67 posiciones. La unidad suma o resta la fracción alineada según
su signo y conserva el acarreo para el multiplicador. El ajuste de la
escala tiene en cuenta que el coeficiente normalizado tiene su bit
superior en 66 y el multiplicador interpreta 65 posiciones fraccionarias.

## Validación numérica

Los productos adaptativos acotaron 55 coeficientes PC64 y 297 de las
tres precisiones en otro lote. Los 3.631 productos dejan intervalos
compatibles con la regla de alineamiento. El truncamiento sin bit
pegajoso solo satisface 29 de los primeros 55 intervalos y 244 de los
297 del segundo lote. Se observaron además las transferencias de los
registros temporales de E8087 en 50 ejecuciones y se conservaron sus
trazas de datos fuera del repositorio. La regla se verificó con
resultados externos de la instrucción y es una inferencia sobre E8087
1.3.

La regla reproduce los 432 productos del sondeo anterior. Los 1.248
casos dirigidos y 768 casos repartidos por la escala normal coinciden
con E8087 en palabra, etiqueta, estado y eventos. Truncar la fracción
sin retener el bit pegajoso cambia la comparación completa de 218
de los 1.248 casos. La mutación equivalente del RTL falla en el banco.

## Simulación

- Secuenciador con 1.248 vectores por opción C1, 768 vectores adicionales
  y regresión de 7.329 vectores de la fase anterior.
- 72 cancelaciones FNINIT en doce contextos, incluidas las tres fases
  de la suma del exponente. Se comprueba que la retirada, TOP y la
  interrupción esperan su fase.
- 524.400 comprobaciones de admisión con las configuraciones previas,
  74 perfiles de Verilator y simulación de pines 8086/8088 a 8/10 MHz
  externos y 48/50 MHz internos, con 1.552 escenarios
  y 107.864 ciclos de bus simulados. Las transferencias
  sin espera conservan cuatro relojes y RQ/GT vuelve en T4+1.
- Ajuste aislado a 48 MHz con 21.263 ALM, 10.523 registros y 2
  M10K. El margen slow de setup es +1,875 ns.
  [Ocupación y temporización](current-resources.md).

Quedan por integrar y contrastar las fronteras de desbordamiento de Y
por encima de la guarda. El sondeo de esa frontera reproduce 864 casos
en E8087, con 263 exponentes ajustados, 220 infinitos y 102 máximos
finitos. Otros 720 casos recorren los quince exponentes de Y que
quedan fuera de la guarda y alternan PM e IEM. Los 1.584 casos
coinciden también en estado, C1 y eventos del manejador. También queda medir
el chip original y ajustar
el PC1512 completo. El expediente conserva 220 casos para la futura
recogida en el PCS 86.

[Recibo técnico](../evidence/fyl2x-normalization-20261213.json) ·
[Plan de prueba física](../evidence/fyl2x-normalization-physical-plan-20261213.json).

La fase posterior integra el desbordamiento de FYL2X y elimina la cota
conservadora de Y normal. [Informe](fyl2x-overflow.md).
