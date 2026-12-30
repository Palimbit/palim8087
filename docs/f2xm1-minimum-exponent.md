# F2XM1 en la frontera del mínimo normal

El perfil experimental general admite entradas positivas canónicas
de exponente sesgado 1 en PC24, PC53 y PC64. La ruta reutiliza el
producto de la semilla diminuta con el coeficiente de intervalo que
ya se contrasta con E8087. La opción sigue desactivada de origen.

Intel documenta el dominio de F2XM1 en S-37, los casos U/P en S-58,
la publicación después del resultado en S-19 y la corrección de
24.576 en el exponente de destino con U sin máscara en S-20/S-68.
La tabla S-32, en S-81, describe el resultado en registro con U
enmascarada. Se desnormaliza primero y se redondea a 64 bits. [Suplemento original de Intel](https://www.pcjs.org/documents/manuals/intel/8087/).

## Resultado y excepciones

El límite de las dos clases del producto corresponde a la palabra
`0001B8AA3B295C17F0BC`. Los dos extremos del intervalo deben coincidir en
la clase y la palabra redondeada. PC, RC y UM se capturan con la
instrucción. El secuenciador escribe las cinco palabras de ST(0) y
después publica las excepciones. TOP se conserva y el resultado
subnormal recibe la etiqueta especial.

| Resultado antes del redondeo final | Efecto en este perfil |
| --- | --- |
| Normal | Palabra normal y P, con cualquiera de los dos estados UM |
| Diminuto y UM=0 | Exponente ajustado con `0x6000`, palabra normal y U/P |
| Diminuto, UM=1 y RC3 | Subnormal con exponente sesgado cero, etiqueta especial y U/P en las tres precisiones si los extremos coinciden y se supera la guarda numérica. |
| Diminuto, UM=1, PC64 y RC0 | Subnormal con exponente sesgado cero, etiqueta especial y U/P si coinciden ambos extremos redondeados. |
| Diminuto, UM=1, PC24/PC53 y RC0 | Palabra y U/P cuando los límites del redondeo directo y del doble coinciden. El arrastre al bit entero puede conservar exponente cero. C1 se publica cuando queda determinado. |
| Diminuto, UM=1 y RC1/RC2 | Palabra subnormal y P en PC24/PC53/PC64 cuando coinciden ambos límites. La bandera U queda limpia. C1 se publica cuando se determina su valor. |
| Intervalo ambiguo | Rechazo diagnóstico |

La captura E8087 pasa 1.716 resultados normales y 724 con U sin
máscara y ajuste de exponente. En 288 repeticiones, la palabra vista
por el guardado de contexto coincide con el guardado temporal directo.
Hay dos casos ambiguos del coeficiente en la muestra congelada. Con U
enmascarada se conservan 726 observaciones. E8087 añade U con RC0/RC3
y la deja limpia en los casos diminutos con RC1/RC2. En PC reducida,
su conversión también puede descartar bits que conservaría un
redondeo al formato temporal de 64 bits. Queda el contraste físico.
[Captura y testigos](../evidence/f2xm1-minimum-exponent-software.json).

La captura anterior de PC64 añadió 3.744 observaciones en 312 operandos que no
figuran en la anterior, con 42 pares de guardado directo y contexto.
En el tramo admitido coinciden palabra, etiqueta y U/P en 623 casos
nuevos y 118 históricos. Las 741 palabras coinciden también con el
cálculo matemático redondeado a 64 bits. Tres casos de los dos
conjuntos quedan fuera por dispersión de un bit entre los extremos.
La cota del coeficiente describe la referencia software y no es
una cota del coeficiente del chip.

La lectura publicada del silicio muestra que F2XM1 diminuto y
FSCALE llaman al mismo tratamiento de exponentes fuera de rango
con la misma condición. El análisis de ese tratamiento en FSCALE
indica un ajuste a la precisión seleccionada después de desnormalizar.
Eso apoya la mecánica observada de PC24/PC53. Queda por determinar
qué bits de guarda, redondeo y sticky entrega la división corta previa
de F2XM1. En la captura nueva, desnormalizar y redondear la palabra
visible del caso U sin máscara, como si fuera ese intermedio, cambia
el resultado en 15 casos PC24 y 17 PC53 de RC0. E8087 sigue el
redondeo directo en los 32. [Análisis de FSCALE en el silicio](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html) ·
[Consulta de la revisión de Granite](https://github.com/a-mcego/granite/blob/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt).

Los dos modos dirigidos de E8087 dejan U limpia aunque el resultado
sea diminuto. En PC24 y PC53 el software redondea en la escala
subnormal con la precisión seleccionada. Cerca del mínimo normal
llega a guardar el bit entero a uno con exponente cero y etiqueta
especial, observado en 224 casos nuevos. Los rechazos conservan
el diagnóstico hasta contar con resultados del 8087.
El secuenciador pasa 15.376 vectores y 3.546.588 comprobaciones.
La simulación de pines pasa 2.056 escenarios y 142.888 ciclos de
bus. Se comprueba la etiqueta especial de ST(0), las cinco escrituras
antes de U/P y el retorno de RQ/GT un reloj externo después de T4.
[Comparación y regresiones nuevas](../evidence/f2xm1-masked-underflow-20261118.json).

## Truncamiento en PC24 y PC53

Para resultados positivos, truncar al tamaño reducido antes o después
de desplazar un bit para desnormalizar da la misma palabra, siempre
que ambas operaciones conserven los bits hasta la cuadrícula de
destino. El RTL reutiliza el redondeador completo en modo truncamiento
y conserva los 24 o 53 bits del resultado desnormalizado. No se toman
resultados dudosos junto a una frontera entre dos palabras consecutivas.

Sea Q una unidad de la cuadrícula de destino en el producto interno.
Además de exigir acuerdo entre los dos extremos de E8087, se excluyen
los últimos 2⁶⁴ valores del residuo módulo Q medidos desde el extremo
superior. El incremento hasta el siguiente coeficiente es menor que
2⁶⁴ en el producto. Dicho siguiente coeficiente encierra el valor
matemático para el exponente mínimo. Así el valor matemático y los
dos extremos de software quedan en la misma celda para cada admisión.

Pasaron 2.428 casos nuevos en PC24 y 2.466 en PC53. Se rechazaron
20 y 27 casos de frontera respectivamente. Cada admisión coincide con
la palabra de E8087 y la truncada del intervalo matemático. En 21 de
los 47 rechazos, la palabra de E8087 difiere de la matemática. En 15
se obtiene esa diferencia aun cuando coinciden ambos extremos de
software, por lo que la guarda adicional cambia la admisión. Se repitió
el guardado de contexto y el par con U sin máscara en 71 controles.
Se verificaron 15.820 vectores de secuenciador y 2.312 escenarios de
pines. En todos los escenarios de pines la devolución se produce un
reloj externo después de T4.
[Recibo de truncamiento reducido](../evidence/f2xm1-reduced-chop-20261118.json).

En el primer estudio de RC0 reducido se comparó el redondeo directo con un corte
previo a múltiplos de Q/8, tomando el extremo inferior cortado y
el superior ampliado antes de redondearlos. Entre 624 observaciones
archivadas, 480 subnormales tienen la misma palabra bajo ambos
supuestos y coinciden con E8087. Otras 112 llegan al bit entero con
exponente cero y en 32 cambia el resultado dentro de las cotas.

## Primera guarda de redondeo al más cercano en PC24 y PC53

Si Q es la unidad de redondeo en el producto, el extremo inferior
se trunca primero a múltiplos de Q/8. El superior se amplía en 2⁶⁴,
lo que basta para incluir el intervalo matemático en el exponente
mínimo. Se redondean los dos extremos al más cercano con empate al
par. El redondeo y el corte son monótonos, y el corte nunca aumenta
la magnitud. Si ambos extremos producen la misma palabra subnormal,
el redondeo directo y el que pasa por el corte coinciden en todo el
intervalo. El RTL usa las mismas dos unidades de redondeo y detecta
el eventual cruce de la mitad de Q en el extremo ampliado.

En la nueva toma de 5.640 operandos y precisiones, 4.836 palabras
coincidieron con E8087 y el intervalo matemático. Quedaron 770 casos
donde ambos extremos difieren y 34 que alcanzan el bit entero con
exponente cero. La prueba exacta del RTL comprueba 9.152 productos,
incluidos empates pares e impares, el comienzo del margen de 2⁶⁴ y
el arrastre al bit entero. Las pruebas del secuenciador y bus pasan
16.024 vectores y 2.632 escenarios respectivamente. La escritura
de ST(0) precede a U/P y la devolución de RQ/GT se conserva un reloj
externo después de T4.
[Recibo de redondeo al más cercano](../evidence/f2xm1-reduced-nearest-20261118.json).

## Guarda de doble redondeo y C1 en PC24 y PC53

La ruta corta de F2XM1 llama a la misma división que FDIV. Esta
división llama al ajuste de precisión salvo en las instrucciones BCD.
Después, la ruta de exponente fuera de rango desplaza hacia la derecha y
llama otra vez al ajuste. La lectura permite que se produzca un redondeo
antes del desplazamiento. La selección efectiva de precisión de ese
primer ajuste y los bits GRS que sobreviven siguen en estudio.
[Lectura fijada del microcódigo](https://github.com/a-mcego/granite/blob/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt) ·
[Predicados en el silicio](https://www.righto.com/2025/12/8087-microcode-conditions.html) ·
[Tratamiento compartido de subdesbordamiento](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html).

Sea Q el paso final y n la parte entera del producto en unidades de Q.
El caso previo más grueso redondea en la cuadrícula Q/2. Tras ese paso,
el redondeo final sube desde un n par a partir de 3Q/4 y desde un n impar
justo por encima de Q/4. Para pasos previos binarios más finos, esos
umbrales quedan entre los del ajuste directo y los del ajuste en Q/2.
Los límites RTL comparan el menor resultado del extremo inferior con el
mayor del extremo superior ampliado. En los empates se aplica paridad
en ambos ajustes.

Si el primer ajuste aún puede alcanzar el mínimo normal, el caso queda
fuera. Para el arrastre inequívoco, el manejador conserva el bit entero
con exponente cero y etiqueta especial, y FXAM lo identifica como
denormal. En la publicación de C1 se exige también un único entero antes
del ajuste final, incluso si la palabra coincide. Se escribe C1 al
terminar las cinco escrituras de ST(0), junto a U/P. C1 permanece sin
cualificar cuando los órdenes coinciden en la palabra y difieren en
el sentido del último ajuste.

De las 5.640 observaciones previas, pasan el criterio nuevo 3.903,
incluidas 34 promociones, con C1 determinado en 3.061. Se excluyen 967
palabras que la primera guarda aceptaba. Con un plan nuevo de 1.422
casos junto a cuartos, mitades y la promoción, coinciden con E8087 y
la cota matemática las 912 palabras admitidas. En 645 de ellas también
queda determinado C1. En el estudio anterior de la promoción se admiten
739 de las 1.477 entradas de PC53 y 553 de las 1.088 muestras de PC24.
Estas cifras cuentan observaciones y condiciones del modelo, no
cobertura de silicio.

Un control independiente sobre E8087 comparó F2XM1 con FDIV por log₂(e),
elevando primero el exponente para observar el cociente normal y
usando FSCALE después. Si FDIV usa PC64, los 113 pares reproducen
la palabra, U/P y C1, tanto con FLDL2E como con los dos valores
binarios de 64 bits que encierran el logaritmo. Cambiar el
divisor modifica el cociente PC64 guardado. Dividir directamente
reproduce 95 palabras con FLDL2E y usar PC reducida antes del
desplazamiento reproduce 63. Esto identifica una secuencia
equivalente para esa muestra de E8087.

La siguiente muestra eligió 256 entradas donde los divisores vecinos
dan palabras distintas después de dos ajustes. Se verificaron los
cocientes intermedios mediante división entera exacta. En cada precisión
E8087 sigue el extremo superior del divisor en 84 casos y el inferior
en 44. No se identifica un único divisor de 64 bits para la instrucción
del emulador. La prueba proporciona entradas que distinguen los dos
divisores en el chip. El control original de la precisión interna y el
divisor elegido por el silicio siguen abiertos.
[Recibo de la guarda nueva](../evidence/f2xm1-double-round-20261118.json).

## Guarda que incluye los dos divisores

Para PC24 y PC53 con RC0 y U enmascarada se amplía el intervalo a
los recíprocos de los dos valores binarios de 64 bits que encierran
log₂(e), incluidas las cotas anteriores. El extremo inferior reutiliza
los 64 bits altos del coeficiente que ya multiplica el RTL. El extremo
superior añade 512 unidades a escala Q72. Los dos límites bastan para
encerrar ambos cocientes, el intervalo matemático y el perfil de
E8087. Se rechazan los casos que podrían cambiar de clase antes del
desplazamiento y los que producen distintas palabras tras el ajuste.
El divisor del chip sigue pendiente de identificación.

En las 5.640 observaciones originales se admiten 3.633 palabras, con
C1 determinado en 2.570. La ampliación deja fuera 270 observaciones que
pasaban la guarda anterior. También excluye los 39 testigos del estudio
independiente que antes se admitían entre los 256 casos que distinguen
ambos divisores. En el
recorrido de la promoción quedan 552 muestras PC24 y 736 entradas
PC53. Las 1.422 observaciones nuevas alrededor de los cuartos aportan
784 coincidencias admitidas, con C1 determinado en 505.

La palabra especial de promoción sigue en la pila al ejecutar una
comparación con D enmascarada. Su magnitud coincide con el mínimo
normal, y la comparación señala D. El RTL cambia temporalmente el
exponente para comparar y conserva el contexto original. El alcance,
los acuses y las excepciones pendientes están en el informe de
comparación. [Comparación de la palabra promovida](comparison.md) ·
[Recibo de RTL y ajuste](../evidence/f2xm1-divisor-guard-20261118.json).

## Redondeo dirigido en PC24 y PC53

Con U enmascarada, el perfil experimental admite los cuatro modos en
PC24 y PC53. Usa el mismo intervalo del divisor para todos. Para el
resultado positivo, redondear hacia abajo o truncar equivale a tomar
el entero inferior de la celda. Redondear hacia arriba equivale a
tomar el superior. Estas operaciones conservan la palabra si se
repiten en rejillas binarias anidadas. Si el extremo superior puede
alcanzar el mínimo normal antes del desplazamiento, se conserva el
diagnóstico. Para redondear hacia arriba se examina específicamente
el último medio paso de la rejilla.

En las 5.680 observaciones de E8087 para redondeo hacia abajo y arriba,
U queda limpia y P queda señalada. La patente de Intel también describe
la supresión de U en el redondeo dirigido con la máscara activa, aun
cuando se entrega el resultado diminuto. Esta regla no se aplica al
truncamiento. El RTL mantiene la etiqueta especial, incluso cuando
la palabra tiene el bit entero, y publica P tras las cinco escrituras
de ST(0). Esa primera revisión mantenía U enmascarada de PC64 en RC0 y RC3.
[Patente de Intel, sección V.A](https://patents.google.com/patent/USRE33629E/en).

La guarda admite 4.204 de esas observaciones dirigidas. Coinciden todas
las palabras admitidas, incluidas 47 promociones al redondear hacia
arriba. En la muestra concentrada en fronteras de truncamiento acepta
1.739 de 2.448 argumentos PC24 y 1.767 de 2.493 argumentos PC53.
En esta primera revisión del redondeo dirigido C1 se cualificaba solo en RC0. Esta prueba
contrasta el RTL con aritmética exacta y E8087. Queda la captura original.
[Recibo de redondeo dirigido](../evidence/f2xm1-masked-directed-20261118.json).

## Cocientes exactos y C1 de los modos dirigidos

La ruta corta pasa por el divisor y el ajuste de precisión. Una
división exacta puede dejar P limpia. Para cada uno de los dos
divisores candidatos es posible obtener un cociente binario exacto
cuando el significando de entrada es múltiplo de la parte impar del
divisor. Hay cuatro significandos normalizados que cumplen esa
condición en el intervalo estudiado. Cambiar el exponente desplaza
el punto binario y conserva esa condición.

En 144 combinaciones de esos argumentos, FDIV con el divisor exacto
dejó P limpia y F2XM1 de E8087 señaló P. En 81 coincidió también la
palabra de resultado. El perfil experimental devuelve diagnóstico
para esos cuatro significandos en la ruta corta hasta observar el
divisor del chip. Así se conserva la pila y se evita atribuir al
8087 la bandera del emulador en ese caso.
[Patente de Intel, sección E](https://patents.google.com/patent/USRE33629E/en) ·
[Recibo de los controles](../evidence/f2xm1-exact-and-c1-20261118.json).

El último ajuste de precisión escribe C1 cuando evalúa si debe
incrementar el significando. Con un resultado positivo, hacia abajo
y al truncar, la decisión es cero en ambos ajustes. Hacia arriba,
un ajuste previo puede alcanzar la última celda. C1 se determina
solo si el intervalo sigue en una única celda y su extremo alto
está como máximo a media unidad. La palabra admitida se conserva
cuando C1 queda sin cualificar.

Se contrastaron 192 casos con ambos valores iniciales de C1 y con
FDIV a PC64 o a la precisión reducida seguido de FSCALE, para cada
divisor candidato. El sentido coincide en los 144 casos cualificados.
Los 48 restantes son de redondeo hacia arriba. En ellos las palabras
coinciden y cambia C1 al variar la precisión intermedia. C1 se
publica al acabar la quinta escritura de ST(0), junto con P.
[Análisis del ajuste original](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html) ·
[Recibo de C1 y regresiones](../evidence/f2xm1-exact-and-c1-20261118.json).

## Redondeo dirigido en PC64 y alcance de la ruta corta

PC64 también admite RC1/RC2 con U enmascarada cuando ambos
divisores y órdenes de redondeo dan la misma palabra. En esta
precisión se usa un intervalo más estrecho, de 256 unidades Q72,
con los mismos 64 bits altos del multiplicador. La etiqueta es
especial, U queda limpia y P se publica después de escribir ST(0).
C1 de PC64 queda sin cualificar en este tramo.

La captura de 4.660 casos dio 875 admisiones hacia abajo y 875
hacia arriba. Coinciden las 1.750 palabras, banderas y etiquetas
con E8087 y las cotas racionales. El banco de pines probó 4.232
escenarios y 294.120 ciclos digitales. La devolución de RQ/GT
siguió a T4 por un reloj externo en cada escenario.
[Pruebas y ajuste MiSTer](../evidence/f2xm1-full-directed-and-short-controls-20261118.json).

La comparación con la compuerta de exponente de FPTAN apoya la
entrada a la división corta de F2XM1 hasta el exponente −64. Ambas
rutas calculan la diferencia respecto al exponente neutro y usan
la misma condición para entrar en la ruta de aproximación. El
selector del divisor también aparece en cuatro instrucciones
arquitectónicas de carga de constantes. La palabra del divisor
y la selección de precisión siguen pendientes de medida.
[Análisis del FPTAN original](https://www.righto.com/2026/09/8087-tangent-cordic.html).

Un contraste independiente capturó 3.624 casos con resultado
normal y comprobó 7.248 divisiones explícitas contra racionales
exactos. Para las 212 entradas cortas con RC0 en cada precisión,
174 resultados de E8087 en PC24 y 155 en PC53 quedan fuera de la
rejilla solicitada. Al redondear hacia arriba quedan fuera los
212 de cada precisión. El perfil ajustado al software reproduce
esa peculiaridad en la muestra. Estos datos dejan la fidelidad al
silicio de la ruta normal en espera de las sondas F2E y F2T.
[Comparación de ambas precisiones](../evidence/f2xm1-full-directed-and-short-controls-20261118.json).

## Redondeo al más cercano y truncamiento en PC64

El intervalo de 256 unidades Q72 se aplica a los cuatro modos de
PC64 con U enmascarada. En RC0 incluye tanto un ajuste directo como
el ajuste previo a media unidad seguido del redondeo en la rejilla
subnormal. La guarda que encierra ambos divisores cubre al menos media
unidad de salida para una entrada normalizada. Por ello los valores
impares, cuya intersección de redondeo es más estrecha, quedan en
diagnóstico. El truncamiento exige que ambos extremos caigan en
la misma celda.

El ensayo concentra 6.420 entradas en medias unidades, cuartos y
límites de exponente. Coinciden las 602 palabras admitidas en RC0
y las 1.220 admitidas en RC3 con E8087, el cálculo racional, U/P y
la etiqueta especial. El tratamiento de C1 se detalla abajo. Las tres
precisiones comparten la extracción de los bits de redondeo.
[Recibo de pruebas](../evidence/f2xm1-full-masked-20261118.json).

## Primera publicación de C1 en PC64 hacia abajo y por truncamiento

En los resultados admitidos con U enmascarada y RC1 o RC3, ambos
redondeos de un valor positivo pueden dejarlo igual o bajarlo.
El secuenciador publica C1=0 junto al estado al terminar las cinco
escrituras de ST(0). Las entradas excluidas conservan el diagnóstico
y el valor previo de C1. En esta etapa previa C1 al más cercano y
hacia arriba quedó pendiente.

En las dos capturas anteriores, E8087 dio C1=0 en las 875 palabras
admitidas de RC1 y las 1.220 de RC3. Un banco separado sembró C1=0
y C1=1 mediante FLDENV, comprobó el estado inicial y volvió a observar
C1 después de F2XM1. Contrastó además ambos divisores mediante
FDIV y FSCALE. En los 48 argumentos por modo, las dos divisiones
explícitas coinciden con el C1 de F2XM1 en 96/96 para RC1 y RC3.
Con RC0 coinciden 69/96 y con RC2, 48/96, aunque concuerdan todas
las palabras de resultado. Se conservan ambos casos en el paquete
DOS para el PCS 86.
[Recibo](../evidence/f2xm1-full-conditions-20261118.json) ·
[Campaña DOS](pcs86-transcendental-campaign.md).

## Cota estrecha de PC64 y el último incremento

Los dos recíprocos posibles quedan entre `base+138` y
`base+386` en la rejilla Q72. El extremo inferior sube ocho
unidades y el superior conserva su valor. El umbral de exponente
normal cruza en el mismo significando que con la cota anterior.
La anchura es 248 unidades, en vez de 256. Así puede caer por
debajo de media unidad final cuando el significando está cerca
del mínimo, lo que abre algunos resultados impares al más cercano.

El RTL conserva la guarda de cocientes potencialmente exactos.
Publica C1 en RC0 y RC2 solo si la cota también determina si el
último redondeo incrementa la magnitud. En RC0, la evidencia nueva
califica C1=0. En RC2, califica C1=1. Los dos modos sin incremento
conservan C1=0 en todo el tramo admitido. El indicador se escribe
después de completar las cinco palabras de ST(0).

Los dos barridos contienen 3.565 combinaciones distintas. Se
admiten 2.541, de las que 1.394 quedaban fuera con la cota anterior.
Incluyen 133 palabras impares de RC0 y 371 predicciones nuevas
de C1 en RC0/RC2. Todas las admisiones concuerdan con E8087 y
con ambos divisores en el control racional de once rejillas
intermedias. Pasan otras 288 ejecuciones con las dos máscaras de
P e IEM. F2V00 prepara los vecinos de un bit y ambos C1 de
entrada para el PCS 86. La identidad del divisor y la política
de redondeo nativa siguen pendientes de medición.
[Recibo y hashes](../evidence/f2xm1-pc64-narrow-20261118.json) ·
[Campaña DOS](pcs86-transcendental-campaign.md).

## Cota común de PC24, PC53 y PC64

La ruta diminuta con U enmascarada reutiliza la cota de 248
unidades Q72 en las tres precisiones. En PC24 y PC53 sustituye
la envolvente de 512 unidades. Las dos cotas cruzan hacia resultado
normal en los mismos significandos enteros. Las reglas para
palabras promovidas y cocientes potencialmente exactos se
conservan. El último ajuste puede ahora determinar C1 en más
casos, y se publica junto al estado cuando acaba la quinta
escritura de ST(0).

En 17.931 observaciones reducidas ya capturadas, la cota común
admite 13.775 palabras, incluidas 1.648 que la anterior excluía.
Las palabras, banderas y los C1 calificados coinciden con E8087.
En el barrido nuevo de 1.904 casos se observan ambos C1 de
entrada. Coinciden 1.392 admisiones. De ellas, 512 son palabras
nuevas y 368 eran palabras ya admitidas cuyo C1 ahora queda
determinado. El perfil sigue condicionado a la captura original
del divisor, los casos de frontera y la cadencia.
[Datos y pruebas](../evidence/f2xm1-common-bound-20261118.json).

La [cota superior exacta](f2xm1-endpoint-20261213.md) reduce el extremo alto de Q72 en una unidad. Añade 170 testigos de palabras y 41 de C1 con los dos divisores candidatos, sin cambiar el límite de exponente normal.

## Comparaciones después de las nuevas promociones

Cuatro entradas que la cota anterior excluía producen ahora
`00008000000000000000`, con exponente cero y el bit entero
activo. La secuencia F2XM1 y comparación se contrastó en E8087
para FCOM, FCOMP, FCOMPP y FTST, con ambas máscaras D e IEM.
Con D enmascarada, el RTL comparó ese valor como el mínimo normal,
levantó D y conservó los efectos de pila de cada instrucción.
Pasaron 256 secuencias digitales y 17.792 transferencias. Cada
devolución de RQ/GT se observó un reloj externo después de T4.
El comportamiento físico con D sin máscara sigue pendiente.
[Recibo](../evidence/f2xm1-common-promotion-consumers-20261118.json).

## Regresiones históricas del exponente mínimo

- 14.224 vectores del secuenciador, incluidos 2.304 del exponente
  mínimo. Se comprueban UM, PM, IEM, TOP, tags, cinco escrituras,
  FNINIT y WAIT. Se realizan 3.269.207 comprobaciones y se detectan
  diez defectos deliberados, incluidos el borrado de U y la opción
  que ignora U sin máscara. [Secuenciador](../evidence/f2xm1-minimum-exponent-sequencer.json).
- 1.664 escenarios de pines, incluidos 576 con la entrada mínima, y
  115.648 ciclos de transferencia. El modelo valida las cabeceras
  FRSTOR completas y devuelve la concesión un reloj externo después
  de T4. Se ensayan 8086/8088 y 8/10 MHz externos nominales.
  [Pines](../evidence/f2xm1-minimum-exponent-pins.json).
- 4.680 vectores del productor anterior y doce defectos deliberados
  con la ampliación desactivada.
  [Regresión del productor](../evidence/f2xm1-minimum-exponent-disabled.json).

El ajuste del 8087 aislado con las opciones experimentales pasa
setup y hold a 48 y 50 MHz internos en MiSTer, con 14.570 y 14.552 ALM,
respectivamente. [Mediciones y condiciones](current-resources.md).

Quedan por cualificar U enmascarada y las fronteras excluidas con el
chip físico. También siguen pendientes
PC53 general, el estado del manejador y los ciclos originales. La campaña DOS
[F2U00 para el PCS 86](pcs86-transcendental-campaign.md) conserva
las entradas de esta frontera y ambas máscaras sin resultado esperado.
