# F2XM1 general con precisión reducida

El perfil PC24 se puede habilitar en el coprocesador con
`EXPERIMENTAL_F2XM1_GENERAL=1` y `EXPERIMENTAL_F2XM1_GENERAL_PC0=1`.
Mantiene la ventana ordinaria de exponentes −63 a −1 y el extremo 0,5.
Los argumentos diminutos conservan su perfil separado. La configuración
ordinaria mantiene estas opciones con valor cero mientras falta
contrastar el chip. [Perfil de precisión completa](f2xm1-general-pc3.md).

El [exponente mínimo de entrada](f2xm1-minimum-exponent.md) se trata
en el productor diminuto. Ese perfil también contrasta PC53 con U
sin máscara y con U enmascarada en los cuatro modos bajo guardas.
PC53 general reproduce las capturas de E8087 con
`EXPERIMENTAL_F2XM1_GENERAL=1` y `EXPERIMENTAL_F2XM1_GENERAL_PC53=1`.
Esta segunda opción viene desactivada.

## Inferencia contrastada con E8087

La captura inicial observó 187 argumentos en los tres controles de
precisión. PC24 y PC53 coinciden en 374 respuestas con una semilla
truncada en escala fija, anclada al exponente original antes del tramo
de reducción o a −15 si se toma algún factor. Si `q` es el cociente del
residuo por el denominador anterior, el perfil PC24 conserva múltiplos de
`2^(ancla−26)` de q y aplica la misma reconstrucción de 66 bits.

La segunda prueba congeló 2.794 combinaciones de entrada y control. Quedó
una discrepancia en cada precisión reducida, en el mismo argumento. Para
`3FF7B84E236BD563BA57`, la entrada coincide exactamente con la palabra de
trabajo del factor 8. E8087 devuelve `3FF78000000000000000` en las doce
combinaciones PC/RC y sus marcadores de ejecución distinguen la igualdad
de ambos vecinos. El reductor experimental ahora toma el factor también
en igualdad. La comparación estricta de su perfil matemático sigue el
contrato histórico. [Recibo de la campaña repetida](../evidence/f2xm1-reduced-software-summary.json).

Con la igualdad incluida, una nueva captura congelada coincide en 1.442
respuestas de PC24, 1.442 de PC53 y 72 de PC64. Cubre los cuatro RC,
todos los exponentes de la ventana y vecinos de umbrales simples y dobles.
Se comprobaron resultado, TOP, tags y P en la referencia de software.

## Perfil PC53 contrastado con E8087

La hipótesis PC53 reproduce el recorte a `2^(ancla−55)` seguido de
una división por ocho de la semilla. En los 639 casos sin factores se
observa una codificación unnormal con tag de registro válido. En los
803 casos con factores el resultado vuelve a ser normal, tras reconstruir
desde la semilla reducida. Los datos reproducen una peculiaridad de E8087
y la comprobación con el 8087 físico sigue pendiente. El perfil experimental conserva la codificación y el tag observados en la salida. Queda por cualificar el uso posterior de esa representación en el chip.

El contraste de contexto ejecutó por separado el guardado de registro
extendido y FNSAVE en 336 pares. La palabra coincide en cada par.
La codificación unnormal de PC53 sin factores ya aparece en el
contexto guardado por E8087. El cociente entre su resultado y el
valor matemático certificado se aproxima a 1/8 en los 639 casos
sin factores. En los 803 con factores, hay palabras de apariencia
normal cuyo valor baja hasta aproximadamente el 56,25 % del
matemático. La captura física F2C/F2U deberá determinar si el chip reproduce estos resultados.
En la batería preparada, las 100 recetas PC53 generales vuelven a
coincidir con E8087. De ellas, 30 coinciden con el resultado matemático
redondeado a 53 bits. El analizador del PCS 86 conserva ambas
comparaciones para cada palabra, junto con su codificación y etiqueta.
[Contraste de contexto e intervalos](../evidence/f2xm1-pc53-context-summary.json) ·
[Análisis del PCS 86](numeric-campaign-analysis.md).

El contraste por revisiones repite la anomalía en E8087 1.1 usando
la interfaz 1.3 validada con controles de división. En 624
combinaciones se obtuvieron las mismas palabras, estados y
etiquetas para las dos revisiones. Las 96 entradas PC53 sin
factores conservan el formato unnormal en ambos runtimes. La
explicación de la escala en el chip sigue abierta.
[Recibo de las dos revisiones](../evidence/e8087-f2xm1-revision-controls-20261118.json).

Un barrido de los catorce umbrales de factor, su palabra anterior y su
vecina posterior verificó 504 respuestas de E8087. PC53 coincidió con el
redondeo matemático en 66 de las 168 entradas con modo de redondeo fijado.
La palabra fue común a las tres precisiones y correcta en PC53 en 39
combinaciones, las de RC0, RC1 y RC3 de trece umbrales. En el umbral del
factor 3, el modelo de trabajo toma varios factores hasta cruzar su
constante por una unidad. El acuerdo de algunos umbrales deja abierta
la regla general del chip. [Recibo](../evidence/f2xm1-pc53-factor-triplets-20261118.json).

## Simulación RTL

La opción general PC53 pasó 7.560 vectores de unidad, 22.864 del
secuenciador y 6.592 escenarios de pines. El secuenciador incluye 1.536
vectores PC53 general, verifica que P se publique tras las escrituras y
detecta 31 alteraciones deliberadas. El banco de pines cubre 8086/8088,
8 y 10 MHz externos nominales y ambos relojes internos de MiSTer.
[Recibo y resultados reproducibles](../evidence/f2xm1-general-pc53-rtl-20261118.json).

### Regresiones anteriores de PC24 y PC64

- Productor PC24/PC64, 6.580 vectores y 1.222.096 comprobaciones. Incluye
  977 argumentos PC24 distintos y 12 puntos de cancelación.
  [Recibo de unidad](../evidence/f2xm1-general-pc24-producer.json).
- Adaptador digital, 1.088 escenarios en ocho perfiles, 192 de PC24 y
  896 de PC64, con READY variable. Se observan 75.616 ciclos de transferencia.
  Las 1.088 concesiones se devuelven un reloj externo después de T4. No se
  inicia el payload de FRSTOR antes de validar la cabecera.
  [Recibo de pines](../evidence/f2xm1-general-pc24-pins.json).
- Secuenciador con 11.920 vectores, 800 nuevos para PC24, 2.729.144
  comprobaciones y ocho fallos deliberados detectados. Se verifican palabra,
  TOP, tags, punteros, P tras las escrituras y cancelación.
  [Recibo de secuenciador](../evidence/f2xm1-general-pc24-sequencer.json).
- PC64 con la opción PC24 desactivada, 5.600 vectores. El reductor
  matemático previo conserva sus 2.816 vectores y detecta siete fallos
  deliberados. Las opciones generales conservan P posterior a las
  escrituras y la respuesta de precisión enmascarada o pendiente.

En MiSTer, la configuración conjunta de opciones experimentales con PC24 pasa setup y hold internos a 48 y 50 MHz. Los ajustes usan puertos virtuales. [Ocupación del 8087 aislado](current-resources.md).

El escalado, las decisiones y los resultados descritos son observaciones
software. Quedan PC53 nativo, las excepciones fuera de dominio, la
cualificación de la placa y el calendario de ejecución del 8087 físico.
