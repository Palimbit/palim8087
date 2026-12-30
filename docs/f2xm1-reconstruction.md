# F2XM1: reconstruccion general y fallos localizados

Se investiga el intervalo desde el exponente -63 hasta 0,5. Hay un instrumento
matematico de reduccion/reconstruccion y un reductor RTL experimental probado.
**El perfil numerico general sigue rechazado y no se conecta a la ISA.**
Los productores diminutos y sus opciones conservan exactamente sus fuentes
probadas; esta fase no cambia el resultado de ninguna instruccion existente.

## Fuentes y derivacion propia

Se reconsulta el articulo original de R. Nave, paginas 222-224/PDF2-4.
Describe las tres fases y desarrolla el ejemplo de tangente; no proporciona
en estas paginas las ecuaciones ni controles completos de F2XM1.
[Nave, 1983](https://ethw-images.s3.us-east-va.perf.cloud.ovh.us/ieee/8/8b/Nave_implenent_transcendental_algos_1983.pdf).
Las tres paginas se renderizan desde el PDF fijado por SHA en RAM y se
inspeccionan visualmente. La extraccion de texto vacia no se acepta como
lectura. Se retiran los tres PNG; no se conserva PDF, ROM o codigo externo.
Recibo `evidence/f2xm1-reconstruction-source-review.json`.

La siguiente estructura es una **hipotesis matematica propia**, no una
transcripcion del algoritmo del fabricante:

1. Generar beta(i) = log2(1 + 2^-i), para i=1..16, mediante series racionales
   positivas y cotas de cola. Certificar sus palabras normalizadas floor67;
   la variante de esta fase usa el vecino superior, floor67+1.
2. Restar los factores elegidos, guardando las decisiones. La identidad
   x = residuo + suma(beta(i)) permite reconstruir factores exponenciales.
3. Con v aproximadamente residuo*ln(2)/2, usar la semilla racional
   6*v / (3 - 3*v + v*v).
4. Para cada factor elegido, desde el ultimo al primero, transformar
   y en y + (1+y)*2^-i. En coordenadas N/D, basta actualizar
   N = N + (N+D)*2^-i, conservando D.

Los logaritmos se generan con ln(1+t)=2*atanh(t/(2+t)) y la constante ln(2)
ya certificada por el proyecto. No se leen palabras de ROM. Las constantes
matematicas, sus intervalos y su procedencia quedan en el recibo de analisis.

Para z=2*v <= 2^-16, la diferencia de la exponencial respecto a la semilla
se obtiene expandiendo
(exp(z)-1)*(12-6*z+z*z)-12*z. Sus primeros terminos no nulos empiezan en
z^5/60. Los cocientes de coeficientes posteriores son como maximo 1/2:
la desigualdad se reduce a n*(n-5)>=0 para n>=5. Esto certifica una cota
relativa local menor que 2^-73. **Es la cota de esta semilla matematica**;
no acredita los errores de transferencia, tablas o redondeos originales.

## Una hipotesis congelada que no pasa

Se exploran 390 perfiles globales sobre 113 entradas PC3 ya registradas:
floor/ceil de tablas, recorte opcional del producto y ajuste global de su
coeficiente. Se selecciona por coincidencias exactas, menos cuantizadores
y coeficiente mas cercano al extremo anterior. La mejor da 111/113:
tabla ceil67, sin recorte adicional y coeficiente anterior superior menos18
unidades de su escala72. Esa cifra es un ajuste del instrumento, no una
constante identificada del chip. Dos respuestas conocidas ya lo rechazan:

- `3FEECED8CE460ED703CF`.
- `3FF5DBB958D84A513DC5`.

La hipotesis y su plan se congelan antes de consultar otras 1920 respuestas,
sin reutilizar entradas anteriores: 384 argumentos nuevos, rejilla de
exponentes, umbrales de factores, combinaciones y vecinos de 0,5.
PC3 cubre todos los argumentos y RC0..3; PC0/PC2, una muestra de 48 cada uno.

Resultado independiente: **1476/1536 palabras PC3 coinciden; 60 no**.
Son 15 argumentos distintos. En seis no se elige ningun factor, por lo
que no basta corregir las tablas o la reconstruccion: tambien falta resolver
la preparacion/semilla. Algunas discrepancias tienen signos opuestos;
un decremento final uniforme tampoco las arregla.

El RNE matematico coincide en 1364/1536 palabras, menos que esta hipotesis,
pero esa mejora no transforma sus fallos en aprobaciones. Los 480 grupos
PC/argumento observados no cambian de palabra con RC; no se extrapola esa
observacion a todos los operandos ni al chip. PC2 vuelve a producir 116
unnormal entre 192 respuestas. No se promueve ese efecto al RTL nativo.

El instrumento pasa 2727 comprobaciones y detecta tres fallos deliberados
de factores, signo de semilla y escala. Conserva la etiqueta
`candidate_rejected=true`, separada de sus comprobaciones matematicas.
Recibos `evidence/f2xm1-reconstruction-observations.json` y
`evidence/f2xm1-reconstruction-analysis.json`.

## Reductor experimental en RTL

`palim8087_exponential_reduce` adapta el reductor propio existente a las
16 constantes ceil67 generadas matematicamente. Es un contrato de palabras:

- Entrada V y primer indice j: valor real V*2^(-67-j).
- Comparacion estricta y una resta/desplazamiento por indice.
- Salida literal con escala 2^-82 y 16 decisiones. Los bits bajos no se
  reinterpretan como sticky. No valida por si solo el dominio de la ISA.
- Entre 1 y 16 pasos habilitados, pausas y respuesta retenida; INIT cancela.

La referencia usa Fraction y resta directamente los valores escalados.
El RTL pasa **2983 vectores, 75436 comprobaciones y siete mutaciones**,
incluidas igualdad, escala, indice de decision, tabla incorrecta, avance
pausado, cancelacion e indice inicial. Hay 17 puntos INIT con recuperacion.
167 vectores adicionales enlazan argumentos de la nueva captura con la
escala/decisiones del instrumento. No son observaciones de estados internos
del emulador o del silicio.

Lint estricto global: **43/43**. No se modifica el secuenciador, los
productores numericos actuales o su habilitacion; se verifican sus hashes
contra los recibos anteriores y no se repiten regresiones inalteradas.
No hay nueva sintesis, medida de ocupacion, frecuencia o calendario original.
Recibos `evidence/exponential-reduce-rtl.json` y
`evidence/f2xm1-reconstruction-lint.json`.

## Sondas originales preparadas y siguiente paso

La suite **FC0D306A6F921CB2** agrega 72 sondas: seis argumentos cruzados
con PC0/2/3 y RC0..3, para semilla, signo opuesto de fallo, umbral de factor,
reconstruccion mixta y vecino de 0,5. Ninguna presupone respuesta del chip.
Conserva los 13345 casos genericos anteriores y el BCD de 1072 filas.
Total **14489 observaciones, 61 modulos y 730112 bytes FAT12**: cabe en
720KB de datos, incluida la carpeta. EXC00=164 casos. El recolector pasa
la validacion sintetica completa y nueve pruebas del analizador; no se
ejecutan el PCS86 ni COMMAND.COM. Las cinco entregas previas se conservan.

Version nueva: palim8087-pruebas-PCS86-20261031-F2XM1-RECONSTRUCCION. Hay que
usarla completa, sin mezclar ficheros de otras suites. Recibo
`evidence/dos-campaign-f2xm1-reconstruction.json`.

El siguiente trabajo es aislar la preparacion/semilla con Q=0 y despues las
transferencias de reconstruccion con factores individuales. El reductor de
esta fase prepara esa investigacion; no completa el F2XM1 numerico general,
sus excepciones, PC fisico o tiempos originales.
