# Suma/resta exacta con dominante sin normalizar,2026-11-06

Se amplian FADD/FSUB/FSUBR de registro y memoria cuando el operando de mayor
magnitud es un unnormal finito no nulo. Ambos operandos deben ser finitos no
nulos y de magnitud distinta. Se admite la rejilla exacta PC24/53/64 del
exponente bruto dominante, resultado matematico en rango normal y fraccion
bruta no nula con J0. Se conserva la escala del dominante, signo aritmetico,
etiqueta VALID, ST1/destino indexado, TOP y pop segun la forma de instruccion.

No se admite resultado inexacto, diminuto, empate de magnitudes ni cruce a J1.
No se redondea y luego se presenta el redondeo como una copia exacta: ademas
de ausencia de perdida en la operacion normalizada, se comprueban los bits
perdidos al volver a la escala dominante y la rejilla PC en esa escala.
El medio bit bruto sigue excluido aunque sea representable a PC normalizado.
No se generan P/U/O por el hecho de conservar una codificacion unnormal.

La tablaS25, S70 del [Intel iAPX86/88 User's Manual, agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/),
prescribe que la normalizacion del operando de mayor magnitud determina la
del resultado de suma/resta. S17/S18 describen representabilidad y precision.
Son los originales ya registrados y revisados visualmente. Mantener el
exponente bruto dominante en el subconjunto exacto es la seleccion documental
del proyecto, corroborada por software Intel; no es una nueva medida del chip.

El camino reutiliza alineacion/suma/resta/normalizacion existentes y restaura
la fraccion bruta solo si todos los controles de exactitud pasan. Las parejas
inicialmente admitidas para trabajo pueden terminar fuera de cobertura sin
publicar payload, flags ni pop. No se modifica el secuenciador ni RTL de bus,
por lo que no se introducen acuses adelantados. La D de memoria sin mascara
sigue deteniendo antes de aritmetica; con mascara sobrevive si la suma concluye.

La referencia independiente usa Fraction y la unidad de la rejilla bruta;
no replica la restauracion por desplazamientos del RTL. Se prueban todos los
63 recuentos de ceros iniciales, ambos signos/ordenes, PC/RC y fronteras.
Hay51384 vectores primitivos,6912 formas integradas y13824 transferencias de
memoria, con errores/cancelaciones y fallos deliberados. El contraste de pines
abarca96 contextos en ocho perfiles8086/8088/READY, todos los payloads,
indicadores, punteros y RQ/GT. Las cifras verificadas y sus fuentes se congelan
en evidence/unnormal-dominant-*.json; no son tiempos ni pruebas del silicio.

E8087 historico1.3, en VM de enteros y con objetos ya escaneados/fijados por
hash, observa113 entradas de suma/producto:24 sumas del dominio exacto coinciden;
las demas sumas son preguntas sobre dominios excluidos. Entre22 preguntas de
producto hay dos resultados con J1, frente a la regla general unnormal de
S70. Se retienen todos los resultados; no se implementa multiplicacion finita
unnormal basandose en esa contradiccion. No hay codigo/ROM/objetos Intel en Git.

La campana DOS acumulada agrega1536 observaciones UAD y384 UMQ, incluidas
fronteras inexactas, precisiones y pseudo-cero de producto. FRSTOR94 -> WAIT ->
operacion, estado inicial quieto y mascaras/IEM; ninguna respuesta original
esperada va incrustada. Conserva las41823 filas anteriores. Total43743 filas,
98 modulos, con los1072 casos BCD incluidos. Usar la exportacion cuyo SUITE.ID
corresponda a esa entrega; las anteriores permanecen como historia.

Sigue pendiente la confirmacion fisica, los dominios inexactos/diminutos y
empates, el producto/cociente unnormal, las trascendentales generales y la
cualificacion de maquina, frecuencia y recursos. Esto amplia cobertura real
de instrucciones; no declara una candidata8087 completa.
