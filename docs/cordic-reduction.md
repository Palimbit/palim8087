# Reduccion normalizada y enlace a la pareja racional

El controlador experimental `palim8087_cordic_reduce` recorre los indices
0..15 publicados para FPTAN. Es un perfil de palabras enteras: los bits bajos
son cifras literales, **no** una cola OR ni 67 bits de precision flotante.
No implementa las transferencias GRS originales ni habilita FPTAN en la ISA.

Base documental: [FPTAN e indices del algoritmo, Shirriff 2026](https://www.righto.com/2026/09/8087-tangent-cordic.html)
y [ancho de constantes CORDIC, Shirriff 2020](https://www.righto.com/2020/05/extracting-rom-constants-from-8087-math.html).
Estas referencias de ingenieria inversa no sustituyen una captura original.

Cada constante se calcula mediante intervalos racionales independientes:
`C_i=floor(atan(2^-i)*2^(67+i))`, 67 bits. Para i=0 se usa un intervalo de
pi/4, sin copiar FLDPI ni datos de una ROM. `generate_cordic_constants.py`
genera/verifica la tabla y sus certificados; no se importa una imagen ROM.
El indice publicado no certifica que estos bits sean los de cada revision
del chip ni determina los controles de redondeo de su sumador.

En el paso i, R tiene unidad `2^(-67-i)`. Se resta C_i si R>C_i; la igualdad
se conserva por definicion del perfil experimental. El bit de decision ocupa
15-i. Antes del paso siguiente se duplica R, cambiando la escala. Las
constantes normalizadas crecen: despues de cada paso, R<=C_i<2^67, por lo
que el desplazamiento intermedio cabe en 68 bits. Al terminar la unidad es
2^-82, equivalente al ancla -16 en el bit 66. Para una entrada normal de
exponente e, el primer indice es -e-1 y la palabra inicial es significando<<3.
En 0<angulo<pi/4, el indice cero no se toma. El residuo queda por debajo de
2^-15, que requiere incluir exponente -16 en el contrato de la pareja racional.

`palim8087_tangent_frontend` enlaza la reduccion con una transferencia explicita
nearest/even a 64 bits y la pareja racional. Es una politica matematica
seleccionada para experimentar, sin atribuirla al chip. Al entrar al packer,
la palabra residual se desplaza a izquierda una posicion y su ancla pasa a
-17: asi su LSB literal queda por encima de S, fijado a cero. Reinterpretarlo
directamente como sticky perderia informacion, especialmente al normalizar
residuos pequenos. La pareja acepta exponentes -82..-16 para cubrir ese enlace.

El frontend acepta normales positivos con exponente -16..-1 hasta el ultimo
temporal menor que pi/4. No implementa los caminos diminuto o solo polinomio
ni sus flags. Publica las dos magnitudes GRS, escalas y decisiones para una
futura reconstruccion. Las excepciones y efectos de pila siguen separados.

La reduccion tarda 16-primer_indice flancos de servicio. El frontend suma
esos pasos, los del packer, 35 de la pareja y seis de despacho/captura. Pausas
y contrapresion se coordinan entre todos los hijos; INIT cancela cada fase.
Estos contadores no son relojes originales ni una medida de frecuencia FPGA.

La referencia usa fracciones con angulos de escala fija, sin reproducir los
desplazamientos del RTL; verifica conservacion del angulo y escala final.
Otro certificado aplica rotaciones inversas exactas, con los X/Y anteriores
en ambas expresiones, y contrasta el cociente empaquetado con cotas de seno y
coseno. Ademas existe un [instrumento RTL de intervalos](cordic-inverse-interval.md)
para reconstruir la informacion GRS conservada; no es el datapath original ni
una observacion fisica. No sustituye la cualificacion de las transferencias
64+GRS y PC/RC originales antes de conectar la instruccion al secuenciador.
