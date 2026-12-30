# Fronteras de FPATAN y FYL2X

La configuración experimental de FPATAN PC64 admite el cociente diminuto
con subdesbordamiento enmascarado. Si redondea a cero, conserva P y la
etiqueta ZERO. En el empate al más cercano elige el vecino superior.
Cuando el significando redondeado alcanza el límite normal, guarda el
exponente cero y el bit entero activo con etiqueta SPECIAL, tal como
se observa en E8087. Se conservan U/P para el resultado no nulo y se
publican tras escribir ST(1) y retirar ST(0).

La captura alrededor de empates y cambios de exponente confirma 6.492
palabras con su etiqueta, TOP y excepciones, incluidas seis promociones
con exponente cero. La prueba separada de cero añade 2.135 ceros y 14
empates exactos alrededor de medio desnormal mínimo. El banco de
secuenciador compara también la división PC24/53 admitida anteriormente.

FYL2X amplía su opción `EXPERIMENTAL_FYL2X_POWER_TWO` con un caso de
desbordamiento enmascarado para X normal, positiva y con significando
distinto de uno. Si e es el exponente no sesgado de X, la magnitud de
log₂(X) es mayor que e cuando e es positivo y mayor que −e−1 cuando e
es negativo. Si esa cota multiplicada por la potencia de dos inferior
de |Y| alcanza 2^16384, la palabra resultante se determina por signo,
RC y máscara. El producto de prueba puede usar el exponente de X
porque su parte baja queda descartada al saturar. Pasan 1.872 casos de
E8087 para los trece límites de exponente de Y, ambos signos del
resultado y PC24/53/64. Queda pendiente FYL2X con X general y O sin
máscara, que necesita la palabra de precisión y el exponente ajustado.

Los tres testigos de empate desde cero, promoción al mínimo normal
y desbordamiento con X general fallan con la revisión anterior. El
secuenciador pasa 24.155 vectores de FPATAN y 7.160 de FYL2X. En pines
se comprueban ambos anchos de bus, las frecuencias nominales externas
de 8 y 10 MHz, READY y la devolución tras T4. Pasan 4.496 escenarios y 312.472 ciclos de transferencia.
[Recibo de las pruebas](../evidence/transcendental-boundaries-20261119.json).

## Rutas generales aún en estudio

El modelo de rotaciones positivas de FPATAN y la fracción racional
del residuo se comparan con 4.284 observaciones de E8087. El modelo
racional con redondeo interno al más cercano en precisión completa
coincide en 1.324 palabras. En los modos reducidos y diferencias de
exponentes de 15 a 34 se observan formatos fuera de la rejilla de PC24
y PC53. La diferencia entre una rotación y una división aislada depende
también de ambos significandos. Falta determinar las transferencias
de precisión que generan esas palabras. La estructura de reducción,
corrección y reconstrucción se contrasta con la descripción de Nave.
[Artículo original de Rafi Nave](https://www.sciencedirect.com/science/article/abs/pii/0165607483901515).

En los logaritmos, el modelo reduce el argumento alrededor de uno
con factores `1+2^-i`, aplica una aproximación racional [2,2] al
residuo y recompone con constantes calculadas por intervalos. Comparte
la misma reducción para FYL2X y FYL2XP1. Coincide en 1.995 de 2.116
palabras de E8087, frente a las 1.996 del redondeo matemático
certificado. Las dos comparaciones incluyen vecinos de √2, factores
de reducción y potencias de dos. En una prueba de cinco multiplicadores
y cuatro RC, las celdas de salida de cada PC admiten un valor intermedio
común para cada argumento ensayado. En 20 de 62 argumentos el mismo
valor queda descartado al cruzar los tres PC bajo la hipótesis de
producto exacto y una sola ronda final. La distinción sirve para
investigar el redondeo antes de multiplicar. El modelo general
permanece fuera del secuenciador.
[Constantes identificadas por análisis del chip](https://www.righto.com/2020/05/extracting-rom-constants-from-8087-math.html).

## Fronteras de rotación y transferencias de precisión

Se ensayaron 72 variantes de rotación de FPATAN con anclaje común o
independiente de X e Y, 64/67/70 bits, descarte, retención de sticky
como bit impar o redondeo al más cercano, y reconstrucción en orden
inverso. El mejor ajuste sigue en 1.324 de 4.284 observaciones. En
864 casos nuevos, con un ángulo construido por una a cuatro
rotaciones y dos escalas comunes, los 432 pares escalaron igual.
Con residuo matemático cero, los 20 ángulos de dos a cuatro factores
coincidieron con el resultado completo en PC24/53/64. Los vecinos
cambiaron el comportamiento en PC24/53. En las rotaciones aisladas
de índices 1 y 5 se observó una unidad de significando por encima
del redondeo matemático de 64 bits.

Otra prueba de 1.416 casos fuerza valores a ambos lados de una
frontera del cociente y del arco. Con diferencia de exponentes de
27 a 29, el término cúbico reproduce 328 de 424 palabras PC53.
El cociente truncado se queda en 200 de 424 y todos sus errores
son una unidad de la escala fija. En diferencia 30 el cociente
acierta los 136 casos nuevos, aunque el corpus anterior conserva
cuatro discrepancias. En aquella revisión se admitían sólo las diferencias
de 31 a 63.

Para FYL2X y FYL2XP1 se ensayaron 3.696 productos PC53, con Y
a ambos lados de puntos medios y cortes. Hay 342 diferencias con
el redondeo matemático, todas de valor con P, TOP y etiqueta
correctos. La guarda relativa de `2^-58` dejó pasar dos casos
discrepantes de FYL2XP1 con el mismo X. La guarda de `2^-57`
acierta los 1.802 que admite de esa muestra. Esta observación no
acota la diferencia con el chip en todo el dominio.

El barrido adaptativo añadió 220 observaciones en 11 argumentos.
Cada conjunto de multiplicadores es compatible con un coeficiente
común por argumento en PC53 bajo la hipótesis de producto exacto
seguido de redondeo. Los once descartan el coeficiente matemático.
Dos intervalos contienen un valor de 64 bits, diez contienen un
valor de 67 y los once contienen uno de 68. La hipótesis de una
única transferencia exacta de 67 bits seguida de multiplicación
exacta no explica el conjunto. La revisión del listado del chip
confirma bucles de suma y desplazamiento y rutinas de normalización
compartidas. El orden de los controles de precisión y el uso de la
cola del producto siguen abiertos. Estos modelos se mantienen en
verificación.
[Análisis del silicio y constantes](https://www.righto.com/2020/05/extracting-rom-constants-from-8087-math.html) ·
[Resultados reproducibles](../evidence/fyl2x-ties-and-general-probes-20261119.json).

La captura de FNSTENV en E8087 cubre 48 estados. Los 24 con IR/B
activos conservan ambos bits en el estado software tras enmascarar
las excepciones. El área de entorno conserva la palabra de control
anterior. El comportamiento de WAIT, BUSY e INT en silicio queda
pendiente y se conserva la guarda de contexto del proyecto.
[Estado de FNSTENV](fnstenv-controls.md).

## Corrección de FPATAN y redondeo común de los logaritmos

Un barrido de 1.269 casos con cociente entero fijo localiza la
corrección por octavos. Un segundo barrido fija uno de esos octavos
y cambia el cociente hasta cruzar el umbral. En las diferencias 29
y 30, los intervalos medidos rodean la misma frontera de 32 bits
tras normalizar. La raíz matemática queda fuera de esos intervalos.
En 24 y 25, el modelo de cinco escalones cúbicos falla cerca de
algunas fronteras o deja sin explicar el octavo intermedio. El
[perfil corregido](fpatan-pc53-fixed.md) se limita a 26–30 para el residuo.

Para los logaritmos se construyeron 960 pares con `X = 1+δ` exacto
en formato temporal. FYL2X con X y FYL2XP1 con δ obtuvieron las mismas
palabras y estados en todos los pares, 720 con E8087 1.3 y 240 con
el ejecutor híbrido 1.1. El resultado muestra una ruta común
observable en esos argumentos.

Al invertir las celdas de redondeo con extremos abiertos o cerrados,
se probaron variantes de 64 a 68 bits entre el producto exacto y el
redondeo final. Ninguna permite explicar todos los grupos con un
coeficiente previo en una sola rejilla de 67 bits. Un redondeo
intermedio a impar con suficientes bits puede preservar todos
los resultados de PC53, por lo que una coincidencia de salida no
identifica esa transferencia por sí sola.

En la parte diminuta de FYL2XP1, 846 observaciones adaptativas en
47 argumentos aíslan un valor normalizado común en los cuatro grupos
de exponente hasta −66 con signo y fracción baja 0 o 1. Al probarlo
con Y nuevo, reproduce los 792 casos de fracción 0, 1 o 2 entre
−16382 y −64 en E8087 1.3. La fracción máxima queda fuera de ese
modelo. La revisión híbrida 1.1 discrepa, por lo que este coeficiente
continúa como referencia de diagnóstico, a la espera de contraste
físico. Un barrido independiente de 900 ejecuciones comprueba que el
mismo coeficiente sirve para ambos logaritmos con δ igual a una
potencia de dos entre los exponentes −64 y −59 siempre que
1+δ sea representable para FYL2X. Coinciden los 276 casos de ese
intervalo. En −58 aparecen las primeras diferencias con el modelo
lineal, mientras ambas instrucciones conservan la misma salida
para entradas equivalentes. El productor general sigue en estudio.
[Resultados, fuentes y límites](../evidence/fpatan-residual-log-rounding-20261119.json).

## Escalas 24 y 25 de FPATAN y logaritmos desde −58

La corrección de FPATAN en ambas escalas se midió manteniendo fijo
el cociente entero y variando los bits siguientes. En el barrido
se distinguen los seis escalones de un octavo. El RTL admite
24 y 25 cuando el cociente queda fuera de las bandas de transición
de la corrección cúbica. Las 760 entradas de banda se prueban como
rechazos y preservan la pila. Las 1.220 admitidas coinciden con
E8087 1.3. La escritura de ST(1), la retirada y P conservan su orden.

En los logaritmos, 800 observaciones adaptativas de FYL2XP1 y 160
comparaciones con FYL2X aíslan celdas compatibles con coeficientes
de 67 bits en los 40 argumentos ensayados. Cada uno de los 160
pares exactamente equivalentes conserva la misma palabra y estado.
En −58 la corrección es distinta para cada signo y para los
significandos 1 y 3/2. Sustituir el término medido por el Taylor
cuadrático simple deja discrepancias.

Para un incremento positivo `δ = 2^e`, el primer modelo toma el
coeficiente lineal medido, resta un término proporcional a
`floor(2^(e+59) / 3) × 3 × 2^-60` y redondea a 67 bits.
En 1.152 observaciones de E8087 1.3, con ambas instrucciones y
Y nuevos, reproduce 1.134 palabras. El coeficiente lineal reproduce
352. En −50 y −47, el coeficiente medido queda una unidad de 67 bits
por encima del modelo y explica las 18 discrepancias de palabra.
El ejecutor híbrido 1.1 también discrepa. Esta ruta se mantiene en
verificación. Un ajuste de 3/8 antes de truncar el término de
corrección reproduce 1.392 de 1.392
palabras en un banco independiente de incrementos positivos diádicos
de −60 a −32, frente a 1.378 al redondear ese término
al más cercano. El ajuste observado delimita la región positiva de
E8087 1.3. Siguen abiertos su origen en los controles internos,
la extensión a signos y significandos generales y la fidelidad en
silicio.
[Datos y controles de esta fase](../evidence/fpatan-24-25-log58-20261119.json).

## Cierre de las bandas de FPATAN y producto logarítmico con ambos signos

La extensión de FPATAN toma los seis umbrales del cociente de
53 bits medidos al variar la fracción dentro de cada octavo
afectado. Los umbrales quedan dentro de las bandas históricas.
En los dos cocientes contiguos a cada transición se verifican
fronteras exactas, vecinos y el interior del octavo. Los resultados
permiten retirar la guarda de 24/25 en el perfil de E8087 1.3.
La rama 1.1 sigue produciendo palabras distintas en la transición.
[FPATAN de escala fija](fpatan-pc53-fixed.md).

En los logaritmos se probaron signos de argumento y multiplicador,
significandos de 64 bits, vecinos de 3/2 y exponentes entre −70
y −32. Las 2.860 ejecuciones del primer banco determinan un
coeficiente común de 67 bits para cada uno de los 156 argumentos.
Los 208 pares exactamente equivalentes mantienen palabra y
estado. Aun eligiendo para cada argumento el número de pasos
discretos más próximo a la observación, 54 quedan fuera de un
margen de una unidad de significando de 64 bits. El coeficiente
general depende también de la parte
lineal que llega al producto y de la escala.

El último paso compatible con todas las muestras de ese banco
multiplica un temporal de hasta 67 bits por la constante
matemática `3 log₂(e)` redondeada a 64 bits y trunca a 67.
La hipótesis con temporal de 60 bits deja diez incompatibilidades.
La prueba independiente extrae un coeficiente para cada uno
de otros 54 argumentos y acierta las 1.120 ejecuciones con
multiplicadores nuevos, incluidos 256 pares equivalentes.
En dos de esos argumentos el producto truncado de un temporal
de 67 bits por la constante de 64 bits no puede generar el
coeficiente observado. Se confirman sus 32 resultados con
FNSAVE y FSTP. Entre las 84 variantes de escala y redondeo
probadas, la mejor encaja en 208 de los 210 argumentos.
Falta determinar cómo se genera y redondea ese temporal.
Los perfiles de ambos logaritmos conservan el alcance RTL previo.
[Datos y fuentes](../evidence/fpatan-bands-log-sign-20261119.json).

## Generación del coeficiente PC53 y truncado antes de normalizar

El banco de vecinos vuelve a medir los dos argumentos
`3FC4949E35A12AB81EE3` y `BFD28D88756578C7AB5C`.
Recupera un coeficiente para cada uno de los 76 argumentos y verifica
1.344 productos nuevos, incluidos 128 pares con `FYL2X(1+δ)` y
`FYL2XP1(δ)` exactamente equivalentes. Mantiene la palabra,
el estado y la etiqueta dentro de cada par. Las dos palabras
originales son argumentos de FYL2XP1. Tres de los ocho pares
vecinos equivalentes también distinguen el truncado fijo del truncado
después de normalizar.

Con el temporal grueso medido, truncar el producto de escala a
65 bits fraccionarios reproduce 204 de los 210 coeficientes
archivados y los 76 vecinos. Las seis excepciones archivadas y
otras 14 del banco enfocado ocurren cerca del significando
positivo 1. El paso de reducción baja un exponente allí.
Truncar a 65 posiciones en el exponente reducido permite que al
reconvertir a la escala inicial aparezcan 66 posiciones.

La regla que predice el coeficiente desde la palabra de entrada
usa `e = floor(log₂(|δ|))` y las siguientes transferencias.
Aquí `Q_b` conserva `b` bits fraccionarios por truncado y todas
las magnitudes son positivas.

1. Con `δ < 0`, conservar `r = |δ| / 2ᵉ`. Con `δ > 0`,
   formar `D = 1+δ` en Q66, forzando a uno su bit bajo si se
   perdió algún bit. Entonces `r = Q₅₈((δ / 2ᵉ) / D)`.
2. Normalizar `r = m · 2ˢ` y tomar `a = m · 2^(e+s)`.
   El productor acota `-m·ln(1-a)/(3a)` y verifica que ambos
   extremos dan el mismo temporal `P` en Q59.
3. Calcular `Q₆₅(P · R) · 2ˢ`, con `R = RNE₆₄(3/ln(2))`
   generado desde cotas de ln(2). Multiplicar después por Y y
   aplicar el modo de redondeo de PC53.

| Argumento de FYL2XP1 | Entero de P en Q59 | Significando normalizado del coeficiente de 67 bits |
| --- | --- | --- |
| `3FC4949E35A12AB81EE3` | `318A11E06392B4E` | `6B3489F3ECE4312DC` |
| `BFD28D88756578C7AB5C` | `2F2D7C7728435F1` | `661831B43506F1D3A` |

El truncado directo a 67 bits normalizados añade una unidad
al significando en los dos casos. El banco dirigido del
denominador contiene argumentos elegidos al resolver
analíticamente el límite de un cociente Q58. Distingue el
sticky de un incremento incondicional y de conservar el
denominador exacto. La existencia de la constante de escala
de 64 bits está documentada por la inspección de la ROM.
Su función aquí y el orden de las transferencias proceden de
los experimentos con E8087 1.3.
[Constantes del 8087 en el silicio](https://www.righto.com/2020/05/extracting-rom-constants-from-8087-math.html).

La validación con el sticky de Q66 predice desde X e Y los 328
coeficientes recuperados y las 992 ejecuciones de la rama
negativa. Sobre los bancos positivos acierta los 496 y 392
casos elegidos para distinguir el denominador de otras anchuras o
del incremento incondicional. En 64 reejecuciones dirigidas,
incluidos los dos contraejemplos, el ejecutor híbrido E8087
1.1 devuelve 64 palabras diferentes de las de E8087 1.3.

El segundo banco positivo introduce el caso
`3FC6EF78944C40325AD5`. Cuatro productos detectan un cociente
Q59 una unidad menor que el predicho por las cotas del logaritmo
exacto. La nueva medición confirma ese escalón en la misma
palabra y en cuatro vecinos a una o dos unidades de significando. La variante con
denominador `1-a/2-a²/12` redondeado hacia arriba a Q66
reproduce los ocho productos nuevos del caso. En otras 352
observaciones dirigidas, el mejor de los nueve controles de la
segunda división acierta 340. Incluye los 128 productos de
desplazamiento positivo. Los doce resultados restantes corresponden
a tres desplazamientos negativos de exponente −57. Cada uno coincide
con alguna otra variante, por lo que todavía falta el control común
que selecciona el bit inferior del cociente. Separar el cociente
en un numerador Q68 con sticky y un denominador Q66 al más
cercano reproduce las 352 fronteras. Esa variante altera siete
coeficientes archivados y 32 productos del banco negativo,
todos de argumentos diádicos en ese banco. La prueba negativa
impide usar la variante como control común.

Las cotas se han probado para muestras PC53 de desplazamientos
diminutos y productos normales. Quedan la extensión de rango, PC24,
PC64, excepciones y contraste físico. La investigación está en
verificación numérica. El secuenciador y los acuses conservan la
revisión simulada anterior.
[Capturas, controles y reproducción](../evidence/log-preproduct-20261119.json).

## Segundo cociente e integración PC53

Al observar las escrituras de temporales de E8087 1.3 se distinguen
el cuadrado alineado, el numerador, el primer divisor, la corrección
alineada, el divisor completo, el cociente y el coeficiente. Se
reconocieron esos siete valores durante la instrucción en nueve
argumentos y dos relocalizaciones. La proyección conserva solo
los campos numéricos cotejados y su orden de escritura. Nave documenta
la aproximación racional sobre el residuo reducido del 8087. La
secuencia concreta que se usa aquí se obtuvo experimentalmente.
[Trabajo de Rafi Nave, Intel, 1983](https://www.sciencedirect.com/science/article/abs/pii/0165607483901515).

Para el significando reducido `m`, exponente reducido `f` y
`a = m · 2ᶠ`, el productor calcula:

- `N = 2m − Q₆₅(m·a)`. El cuadrado se alinea y se trunca
  antes de restarlo. Esto cambia el bit bajo respecto a truncar
  el resultado de la resta.
- `D₀ = 3 − Q₆₅(2a)` y `T = Q₆₆(N · 2^(f−1))`.
  El divisor es `D = Q₆₅(D₀ − T)`. La posición adicional
  de T puede propagarse por el préstamo.
- `P = Q₅₉(N / (2D))`. Se usa el escalado Q65 antes de
  normalizar, se multiplica por Y y se redondea en PC53.

La regla reproduce las tres fronteras negativas de exponente −57,
los diádicos, los dos contraejemplos originales y el caso
`3FC6EF78944C40325AD5`. El banco compara 5.488 respuestas de
archivo y 1.088 nuevas en E8087 1.3 sin discrepancias. Se verifican
además 48 coeficientes recuperados de argumentos vecinos.
Las diferencias con E8087 1.1 siguen documentadas en el recibo
anterior.

`EXPERIMENTAL_LOG_PC53` habilita ambos logaritmos para un
desplazamiento normal no nulo con exponente de −78 a −32, Y
normal y un producto con margen dentro del rango normal.
La precisión debe estar enmascarada. Para FYL2X el desplazamiento
es X−1 en la vecindad de 1 y para FYL2XP1 es X. Se conservan
los perfiles anteriores para los casos que ya admitían.
El secuenciador publica P y retira ST(0) después de las cinco
escrituras de ST(1). FNINIT durante el cálculo cancela la
operación. El perfil está desactivado por defecto.

Quedan la ampliación del rango, PC24/PC64, las excepciones
y la comparación de resultados y tiempos del PCS 86.
[Pruebas y alcance](../evidence/log-pc53-aligned-rtl-20261119.json).

## PC24 y PC64 en el productor de los logaritmos

El recíproco y el segundo cociente conservan distintas anchuras
según el campo PC. En 19 argumentos y dos relocalizaciones de
E8087 1.3 se cotejó el orden de los campos numéricos del
numerador, segundo cociente y coeficiente. Las anchuras
seleccionadas reproducen los tres campos en todos los
argumentos observados de cada precisión nueva.

| Precisión | Bits fraccionarios del recíproco | Bits fraccionarios del segundo cociente |
| --- | ---: | ---: |
| PC24 | 26 | 27 |
| PC53 | 58 | 59 |
| PC64 | 66 | 67 |

El producto de escala conserva el truncado Q65. El redondeo
final conserva el sticky del logaritmo incluso cuando el
producto de los operandos almacenados cae exactamente en
la cuadrícula de salida. En PC53 y PC64 se construyeron
productos exactos para los modos dirigidos y puntos medios
con significando retenido par. Quitar el sticky altera las
96 observaciones de ese banco. La prueba en la frontera
resuelve un caso que el banco anterior de PC53 no ejercitaba.

Coinciden las 15.544 observaciones de archivo y las 2.056
nuevas de E8087 1.3. `EXPERIMENTAL_LOG_PRECISIONS` selecciona
los bits 0, 2 y 3 para PC24, PC53 y PC64. La máscara 13 elige
las tres y `EXPERIMENTAL_LOG_PC53` conserva el acceso anterior
a PC53. Todos estos controles son opt-in y el código PC1
reservado conserva el rechazo. El productor reutiliza un
divisor con longitud configurable y el multiplicador
radix-cuatro del proyecto, con 68 bits en este camino.
El ajuste de 64 bits se conserva como configuración por
defecto del multiplicador en sus otros usos.

Se conserva el alcance de desplazamientos normales entre
exponentes −78 y −32, productos normales con margen y
excepción de precisión enmascarada. Se verifican el pop y P
después de escribir ST(1), FNINIT durante el cálculo y el
transporte de contexto en 8086 y 8088. Queda medir el chip
original, ampliar el rango y completar la entrega de
excepciones sin máscara.
[Evidencia de las tres precisiones](../evidence/log-extended-precision-20261119.json).

## Ampliación de los desplazamientos hasta −16

El productor experimental admite desplazamientos normales de exponente
−78 a −16 en PC24, PC53 y PC64. En FYL2XP1 el desplazamiento es X.
En FYL2X es X−1 y la cuadrícula de vecinos por debajo de 1 tiene
el doble de resolución que por encima. Se normaliza la magnitud de
ambas cuadrículas a Q66 antes de las divisiones. Se conserva la guarda
para Y y el producto normales, P enmascarada y el rechazo con
`|desplazamiento| >= 2^-15`.

El banco de E8087 1.3 contrasta los cuatro modos de redondeo, los
argumentos equivalentes cuando 1+X es representable, los vecinos del
cambio de exponente del recíproco y los resultados en el borde de la
guarda normal. La simulación de secuenciador comprueba el reemplazo
de ST(1), el pop y P. En pines se prueba la cadencia de las
transferencias de contexto en ambas interfaces de CPU y se verifica
que los logaritmos de registro no generan transferencias.

El tramo ampliado usa el mismo contrato de activación opt-in. Quedan
las excepciones sin máscara de este productor, el rango general y la
cualificación física de resultados y tiempos.

Coinciden 20.288 observaciones archivadas y 8.064 nuevas
de E8087 1.3. El secuenciador pasa 28.390 vectores, incluidos
38 rechazos de guarda, y conserva el rechazo con la opción
desactivada. Los 1.912 escenarios de pines verifican que el acuse de cabecera
espera al final de T4, la cadencia sin espera de cuatro relojes y
RQ/GT en T4+1.
[Resultados reproducibles](../evidence/log-extended-range-20261201.json).

## Excepción de precisión y WAIT en ambos logaritmos

La opción experimental admite el mismo dominio normal de exponente
−78 a −16 con PM enmascarada o desenmascarada. Las cinco escrituras
reemplazan ST(1) y se retira ST(0). El pop y P se publican en el
mismo compromiso de metadatos. PM=0 activa la ruta genérica de
excepción posterior y deja IR y BUSY pendientes hasta el borrado.
El [Numerics Supplement de Intel, S-19](https://ethw.org/File%3AIntel_8086_family_users_numeric_supp.pdf)
define la precisión como excepción posterior al resultado.

Los cuatro cruces de PM e IEM de E8087 1.3 verifican el resultado,
TOP, etiquetas y P tras retornar del manejador. El banco de pines
añade la observación de WAIT por la cola de la CPU simulada, su señal
de espera y un FNCLEX. Se aplica el criterio de los manuales de
Intel en S-27 y S-39 para que WAIT pueda habilitar INT pese a IEM.
La discrepancia documental con AP-113 y la comprobación física siguen
recogidas en el [contraste de IEM y BUSY](iem-busy-source-followup.md).

Coinciden las 960 observaciones del software, incluidos
240 retornos del manejador. En pines pasan 1.728
escenarios con P desenmascarada dentro de un total de 5.336.
El acuse de cabecera de FRSTOR espera al final de T4 y el retorno
de RQ/GT conserva T4+1.
[Resultados reproducibles](../evidence/log-precision-exception-20261201.json).

## Pseudodivisión para desplazamientos mayores

La fórmula acotada coincide en 89 de 168 palabras en −15
y en 430 de 2184 entre −15 y −3. El ensayo de control de −16
coincide en sus 168 casos. En el tramo mayor, una reducción iterativa
por factores binarios seguida de la fórmula de residuo y la suma
de factores en orden inverso alcanza 2127 de 2184 palabras
en el primer banco y 595 de 864 en las entradas nuevas,
donde las discrepancias son de una ULP de salida.

Los ensayos de escala del cociente y reutilización de la tabla de F2XM1
alcanzan 688 de 936 en un segundo banco. El coeficiente anterior al
producto se acotó con multiplicadores adaptativos. En dos testigos PC64
el intervalo contiene un único punto normalizado de 67 bits. Redondear a
impar el término desplazado a 68 bits o el residuo escalado a 67 bits
reproduce ambos testigos. En otra captura PC64, las dos hipótesis
coinciden en 175 y 173 de 312 casos, respectivamente. La hipótesis previa
acierta 211 palabras en ese mismo banco. Queda determinar el tratamiento
general de los bits descartados. En la frontera admitida de −16 pasaron
otras 216 observaciones de E8087 y su réplica en el secuenciador.
Incluyen ambos lados de la decisión matemática del factor 2^-15 para los
desplazamientos negativos. [Registro y recetas](log-pseudodivision.md) ·
[Datos y huellas](../evidence/log-pseudodivision-research-20261201.json).

## Reducción con escala por factor — 2026-12-12

La [nueva reconstrucción](log-factor-reduction.md) reproduce las 4.296
observaciones de los cuatro bancos de −15 a −3, los seis intervalos
del coeficiente y el lote nuevo de 1.977 casos. Dos intervalos nuevos
excluyen la hipótesis de un coeficiente siempre normalizado a 67 bits.
El RTL opcional conserva el acarreo y el bit inferior hasta el producto.
