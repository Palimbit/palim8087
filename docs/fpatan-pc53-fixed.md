# FPATAN PC53 con cociente de escala fija

El perfil `EXPERIMENTAL_FPATAN_PC53_FIXED=1` se habilita junto con
`EXPERIMENTAL_FPATAN_TINY=1`. Abarca operandos X e Y normales y positivos
con diferencia de exponentes sesgados de 24 a 63. La opción adicional
viene desactivada. La entrada y la retirada usan los registros físicos y
el secuenciador de FPATAN ya existentes.

Sean A y B los significandos enteros de X e Y, y d la diferencia de
exponentes. Entre 31 y 63, la salida observada lleva exponente sin sesgo
`−d−2` y significando entero `floor((B × 2^52) / A) × 2^7`.
Tiene bit entero cero y etiqueta VALID. El valor codificado es el
cociente dividido por 64, dentro de la precisión del truncado.
El modo RC del llamador no altera esa palabra. P se publica con el pop;
la máscara de precisión y el IEM gobiernan el pendiente y el pin
digital como en las demás rutas de FPATAN.

En RTL se pide al divisor existente el cociente PC64 truncado.
Si B es menor que A, el divisor normaliza una posición adicional y
se retira también una posición más al extraer el campo fijo.
Así se obtiene la misma parte entera que una división de A y B en
escala fija. Las cinco escrituras de ST(1) se completan antes de
publicar el nuevo TOP, las etiquetas y P.

Para las diferencias de 26 a 30 se aplica la corrección descrita
más abajo. En 64 reaparece la forma
normal y se conserva el perfil de cocientes exactos cuando corresponde.
La anomalía se trata como comportamiento del software histórico.
Quedan por contrastar en el chip la palabra no normalizada,
su uso por instrucciones posteriores y el calendario de FPATAN.

El manual de Intel de 1980 describe FPATAN para `0 < Y < X`.
La tabla de Nave de 1983 incluye ambos extremos, `0 ≤ Y ≤ X`.
En un contraste preliminar de E8087, X=Y normal positivo entregó
π/4 en las tres precisiones, mientras que el cero de Y con X mínimo
normal produjo otro formato. La selección de este perfil exige
la diferencia de exponentes indicada.
[Suplemento original de Intel](https://www.pcjs.org/documents/manuals/intel/8087/) ·
[Artículo de Rafi Nave](https://www.sciencedirect.com/science/article/abs/pii/0165607483901515).

El barrido original confirma 9.028 palabras dentro de las 33
diferencias de 31 a 63, con ambos órdenes de significando, vecinos
de celdas exactas y los cuatro RC. FNSAVE y FSTP coinciden en 144
sesiones con los runtimes E8087 1.1 y 1.3. Incluyen 112 testigos del
tramo admitido y controles a ambos lados.

Pasan 23.686 vectores de secuenciador y 33 controles con FPATAN
activo y la opción fija apagada. El banco conjunto de pines pasa
5.760 escenarios y 400.320 ciclos. Se conservan los acuses y la
devolución de RQ/GT un reloj después de T4. El 8087 aislado pasa
el ajuste interno de MiSTer a 48 y 50 MHz.
[Capturas y regresiones](../evidence/transcendental-precision-20261119.json).

Una prueba conjunta del secuenciador contrasta 16 secuencias
FPATAN→FXAM y FPATAN→FTST con E8087. FXAM clasifica la palabra como
no normalizada. FTST da resultado positivo y D enmascarada.
Ambas conservan la palabra, TOP y tag. Las demás operaciones consumidoras
y el comportamiento del chip quedan por comprobar.
[Recibo de las secuencias](../evidence/fyl2x-near-power-pc53-20261119.json).

## Corrección del residuo entre 26 y 30

Sea `q = (B/A) × 2^52`. E8087 1.3 conserva la misma codificación de
escala fija en este tramo y entrega `floor(q − 1/8)` cuando está
activa la corrección. Entre 26 y 28 está activa en todo el dominio
de significandos normales positivos. En 29 y 30, la decisión
equivale a comparar `(B/A) × 2^(30−d)` con
`0xB504F334 / 2^31`. El umbral medido queda por encima de √2 y
se distingue de él en los dos bancos de la frontera. Entre 31 y 63
se conserva el cociente truncado sin corrección.

El RTL usa los tres bits siguientes del cociente truncado y un
comparador de 32 bits. Guarda la decisión un reloj de servicio
antes de seleccionar el significando. Las escrituras de ST(1), TOP,
etiquetas y P siguen el mismo orden que el resto de FPATAN.

En 2.045 ejecuciones independientes de E8087 1.3 coinciden la
palabra, P, TOP y etiqueta. 260 observaciones cruzan la frontera de
32 bits. En el contraste con E8087 1.1, enlazado con la interfaz
1.3, hay 19 diferencias entre 158 ejecuciones. El perfil reproduce
1.3 y queda pendiente su calificación física. Esta fase conservaba
fuera las diferencias 24 y 25. La ruta añadida más abajo las admite
fuera de las bandas de transición. Las rotaciones generales siguen
abiertas.
El caso FNINIT al comienzo de la corrección cancela la instrucción
antes de escribir en la pila. Un segundo FPATAN retira la palabra
correcta. FNSAVE y FSTP confirman las 19 diferencias de revisión
en 39 casos repetidos con otros enlazados.

Pasan 36.412 vectores activos
y 34 controles con
la opción fija apagada. Se verifican 6.792 escenarios de
pines, 472.040 ciclos de bus, cuatro relojes externos
sin espera y todos los retornos RQ/GT un reloj después de T4.
[Recibo de la corrección](../evidence/fpatan-residual-log-rounding-20261119.json).

## Primera corrección cúbica acotada entre 24 y 25

Para `s = B/A`, la corrección de la palabra de escala fija consume
`ceil(s³ × 2^(49−2d) / 3)` octavos de una unidad de cociente.
En d=24 consume de uno a seis octavos. En d=25 consume uno o dos.
El cociente truncado proporciona los tres bits que deciden si se
resta una unidad. Los puntos donde aumenta la corrección se
comparan con un prefijo de diez bits fraccionarios, además del bit
entero. La primera revisión excluía el prefijo que contiene cada raíz cúbica y sus
dos vecinos. En esas bandas la guarda evitaba elegir entre el
umbral matemático y el observado en el emulador.

Se midieron 116 celdas del cociente con 1.975 observaciones. Otro
banco incluye 1.980 entradas, con 1.220 admitidas y 760 dentro
de las bandas. Las 1.220 admitidas coinciden con E8087 1.3 en
palabra, TOP, etiqueta y P. Al repetir parte del conjunto con el
ejecutor híbrido 1.1 aparecen tres diferencias admitidas en d=25.
El perfil sigue la revisión 1.3 y mantiene abierta la comprobación
en silicio. El caso de varios octavos falla con la revisión previa
y pasa con la actual. FNINIT puede cancelar la corrección antes de
la primera escritura. FNSAVE y FSTP reproducen las tres diferencias
de revisión en los 15 casos de comprobación. Pasan 38.384 vectores de
secuenciador y 7.296 escenarios de pines. Todos los retornos
RQ/GT ocurren un reloj después de T4.
[Recibo de 24 y 25](../evidence/fpatan-24-25-log58-20261119.json).

## Umbrales que cierran las bandas de 24 y 25

Se midió cada transición con cuatro fracciones del cociente que
caen en el octavo donde cambia la palabra. Cada conjunto conserva
una intersección común al variar denominador, escala y RC. El
límite elegido es el primer cociente de 53 bits que aplica la
corrección mayor para ese octavo. La comparación se realiza después
del cociente PC64 truncado. El resultado espera la misma escritura
de ST(1), el pop y P que en la revisión anterior.

Las 2.106 observaciones nuevas de E8087 1.3 coinciden con palabra,
TOP, etiqueta y P. El oráculo vuelve a acertar las 4.723 observaciones
de los tres bancos históricos de 24/25. De las 162 observaciones
contrastadas con E8087 1.1, 48 difieren. FNSAVE y FSTP reproducen
esas diferencias. El caso de control falla con el RTL que aún
rechazaba la banda y pasa con la revisión actual. FNINIT cancela
la corrección antes de la primera escritura y la repetición
entrega la palabra esperada. Pasan 38.510 vectores de
secuenciador y 7.424 escenarios de pines con todos los
retornos RQ/GT en T4+1. El perfil conserva la selección de
E8087 1.3 y sigue desactivado por omisión. El comportamiento en
silicio y la ruta general de FPATAN siguen abiertos.
[Recibo del cierre de bandas](../evidence/fpatan-bands-log-sign-20261119.json).

**Continuación (2026-12-08):** el [productor común sin giros](fpatan-no-rotation.md) reproduce la palabra fija PC53 en d15 B<A y d16–63 sin las tablas de transición. Puede sustituir esta opción sin cambiar los resultados de los bancos históricos. Las observaciones originales quedan preservadas.
