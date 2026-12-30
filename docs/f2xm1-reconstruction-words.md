# F2XM1: transferencias y reconstruccion reciproca de palabras

Se prueban dos bloques RTL nuevos: transferencia de residuo Q82 a temporal
RNE64, y reconstruccion de numerador conservando denominador. **El enlace
numerico general sigue rechazado y no se conecta a la ISA.** El productor
de semilla anterior permanece intacto; su interfaz entrega un cociente
redondeado y admite un intervalo mas estrecho que los residuos generales.

## Por que conservar N/D

La identidad propia es y=N/D, N=r y
D=log2(e)-r/2+(ln(2)/3)*r*r/4. Para cada factor elegido i, en orden inverso:

```text
N <- N + (N+D)*2^-i
D <- D
```

Dividir N/D, redondear a 64 bits y despues reconstruir altera la palabra
final. No basta conectar el dato redondeado de la semilla existente como
si conservara toda la informacion de estas coordenadas.

Se reproducen 80 perfiles de transferencia/semilla/salida y otros 152 de
tabla y operaciones intermedias, sobre 497 argumentos PC3/RC0 conocidos.
El mejor alcanza 491/497. El perfil diagnostico fijado usa tabla ceil67,
residuo RNE64, denominador ceil67, N floor68 tras cada factor y division
RNE64 al final. Con los mismos controles, dividir antes obtiene 487/497.
Los anchos y controles son hipotesis propias ajustadas a software; no son
microcodigo, palabras ROM ni una politica fisica identificada.

## Contraste nuevo, sin encubrir discrepancias

Fuentes, perfil y plan se congelan antes de consultar otros 256 argumentos,
sin entradas anteriores. Se incluyen vecinos de factores, combinaciones y
valores aleatorios del tramo general; los cuatro RC producen 1024 capturas.
**960 coinciden y 64 discrepan**, correspondientes a 16 argumentos en los
cuatro RC. Permanecen tambien seis argumentos conocidos discrepantes.

Se conserva `candidate_rejected=true`, incluso cuando una simulacion RTL
de componentes pasa. No se admiten entradas por lista de coincidencias ni
se convierten los resultados software en respuestas del chip. Solo PC3,
mascaras/IEM activos; sin cualificacion de PC0/PC2, entrada a excepciones,
estado interno de E8087 o tiempos del coprocesador.

Los 22 argumentos difieren en una unidad del ultimo bit: 17 predicciones
quedan por encima y cinco por debajo. Uno no toma factores, siete toman uno
y catorce toman varios. Por tanto, aun hay un problema de semilla sin
reconstruccion en el extremo superior; no basta corregir el bucle inverso.

Recibo de captura `evidence/f2xm1-reconstruction-words-followup.json` y
analisis completo en `evidence/f2xm1-reconstruction-words-rtl.json`.

## Contratos RTL cerrados

`palim8087_f2xm1_residual_transfer` toma un entero sin signo Q82 de hasta
67 bits. Normaliza mediante pasos habilitados y aplica el redondeador propio
RNE64. Devuelve paquete de 80 bits y el mismo valor exactamente representado
como numerador Q83 de 69 bits. Incluye cero, empates, acarreo de exponente,
rechazo del bit superior, pausas y cancelacion. Servicio de 0 a 67 pasos.
No aplica por si solo dominio ISA o reglas nativas de precision.

`palim8087_f2xm1_reconstruct_words` toma N Q83 menor que uno, D Q66
normalizado de 67 bits y las 16 decisiones del reductor. Recorre i=16..1,
actualiza N cuando corresponde y trunca a 68 bits significativos. Devuelve
N Q83 de 87 bits en 16 pasos; D se mantiene latente y no se vuelve a
redondear. Rechaza D sin bit entero. Es un contrato explicito, no el
redondeo original del 8087 demostrado.

El entero Q83 es suficiente: al tomar cualquier factor, N nuevo es al
menos 2^-16 porque D>=1 e i<=16. Por ello floor68 tiene unidad al menos
2^-83 y el truncado entero preliminar a Q83 conserva el resultado. Si no
se toma factor, se copia N. Con N inicial<1, D<2 y producto de factores<5,
N final<14 y cabe en 87 bits Q83. No se usa un enorme registro de fracciones.

La referencia de contrato calcula con Fraction exacta, separada del RTL
entero de desplazamientos/suma/mascara. Los residuos y ambos extremos B de
la semilla generan **902 comprobaciones de acoplamiento**: transferencia,
denominador del modelo racional, decisiones y N reconstruido concuerdan.
El denominador aun se produce en el instrumento matematico, no en una
conexion del productor de semilla RTL anterior. Falta ese enlace de produccion.

Resultado: **1779 vectores de transferencia, 2083 de reconstruccion y
86108 comprobaciones RTL**. Se detectan once fallos deliberados de escala,
acarreo, sticky, pausa, cancelacion, orden, anchura y uso de entradas vivas.
Hay 68 puntos de cancelacion de transferencia y 17 de reconstruccion con
recuperacion. Lint global 46/46. Sin nueva sintesis, area o Fmax.

## Una sola campana DOS ampliada

Se agregan 240 combinaciones PC/RC que faltaban para los 22 argumentos
discrepantes. Se conservan campo a campo todos los casos anteriores y el
binario BCD. Suite **0E1D49CAF0F37D02**: **14765 observaciones, 33 modulos**.
Hasta 512 casos por modulo, usando el contador de 16 bits existente. El
mayor COM ocupa 52821 bytes, por debajo de 65280; el recolector sintetico
ejercita esos modulos completos. FAT12: 646144 bytes incluida carpeta.

Pasan el recolector completo, ocho controles de fallos y nueve pruebas del
analizador. Son datos sinteticos, no COMMAND.COM ni PCS86. Las siete
entregas anteriores conservan sus hashes. Version completa:
`palim8087-pruebas-PCS86-20261031-F2XM1-TRANSFERENCIAS`. No deben
mezclarse versiones. Recibo:
`evidence/dos-campaign-f2xm1-reconstruction-words.json`.

Siguiente: resolver los controles que distinguen los 22 argumentos, ampliar
el productor de N/D al dominio de residuo general y conectar su salida a
estos bloques. La ISA, excepciones y tiempos solo se ampliaran con evidencia
suficiente; los caminos existentes conservan sus fuentes probadas.
