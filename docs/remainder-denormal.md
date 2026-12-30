# FPREM: dividendo desnormal canonico, 2026-11-06

Este documento conserva la validación de la composición inicial.
La [regla vigente para D con divisor normal](remainder-denormal-normal-20261214.md)
distingue el exponente 1 del divisor e incluye PC/RC. La composición
histórica se reproduce con la revisión `9e27656`.

Se admite ahora ST0 desnormal canonico no nulo (exponente0, J0, etiqueta
SPECIAL) con ST1 normal finito no nulo y etiquetas coherentes. El cociente
es cero, porque la magnitud del dividendo es menor que cualquier modulo normal.
Se conservan ST1, TOP, punteros y los acuses existentes.

La politica seleccionada compone tres reglas del manual original Intel1981:
S69 convierte D enmascarada a un unnormal equivalente en el area de trabajo;
S70, tablaS25, exige normalizar el resultado de FPREM con dividendo unnormal;
S81 da la respuesta aritmetica U de64 bits. Fuente: [Intel iAPX86/88,
agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/).
Las paginas originales se revisaron visualmente; los documentos se conservan
fuera del repositorio. Esta composicion es una inferencia documental de la
combinacion, no una observacion del chip.

Con D sin mascara se devuelve D previa y no se escribe ni se genera U.
Con D enmascarada se acumulan D+U. Si U tiene mascara se publica el mismo
80-bit desnormal exacto, etiqueta SPECIAL; sin mascara se publica el resultado
normalizado con exponente envuelto +24576, etiqueta VALID y excepcion pendiente.
No se aplica PC/RC ni P en esta politica exacta. El cociente0 conserva la
historia C3/C1 prescrita por la tabla4b original; los CC brutos y su mascara
de conocimiento son estados distintos. J1/exponente0 sigue excluido cuando D
esta enmascarada; no se ampliaron los pares D/NaN, modulo desnormal ni EMPTY.

Se verifican13968 entradas de nucleo y13968 contextos completos, seis abortos,
ocho fallos deliberados y rechazo del RTL previo exacto.252 cadenas enlazan
reduccion parcial, resultado diminuto y continuacion D+U en11544 instrucciones,
sin FRSTOR intermedio; el resto final se contrasta con racionales exactos.
El ensayo de pines cubre96 entradas en ocho configuraciones8086/8088 con READY,
primera palabra CPU envenenada, payloads, indicadores, punteros y RQ/GT.
Estos son ensayos propios de simulacion, sin cualificacion de tiempos nativos.

El software historico Intel E8087 no resuelve por si solo el comportamiento
original: se observan codificaciones unnormal con D sola, y tambien resultados
diminutos redondeados segun PC/modulo. Se retienen58 observaciones de software:48 difieren en codificacion/flags/etiqueta
y14 en valor. Son observaciones de software y no del chip. Se conservan las
diferencias de valor, etiqueta y flags. Se ejecutan solo los objetos1.3 ya
registrados, escaneados y fijados por hash, en VM de enteros que prohibe x87
nativo. No se incorporan objetos, ROM ni codigo Intel al repositorio.

La campana DOS agrega3072 observaciones RDN: parejas del mismo valor como
desnormal y unnormal,16 fracciones, ambos signos, cuatro mascaras D/U,
PC24/53/64 y cuatro RC. FRSTOR94 -> WAIT -> FPREM, IEM1 y captura acotada sin
WAIT tras una operacion que puede atrapar. Solo contiene preguntas; no
incluye respuestas numericas esperadas. Se conservan las38751 filas anteriores.
Campana acumulada F5A10CC33C49FBD0:41823 filas y94 modulos,1072 filas BCD incluidas.

Pendiente: confirmar esta composicion D/U y los resultados diminutos en el PCS86;
completar los patrones de cociente excluidos64^n+1/+2 y otros pares especiales;
FPTAN/F2XM1 general, integracion de maquina, sintesis/STA y tiempos originales.
No constituye una candidata fiel completa.
