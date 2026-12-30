# Nucleo matematico experimental para FPTAN

`rtl/experimental/palim8087_tangent_kernel.sv` implementa una referencia
hardware sintetizable del esquema de Nave 1983: 16 decisiones CORDIC,
aproximacion `3*r/(3-r*r)` y reconstruccion inversa de coordenadas X/Y.
Los 16 angulos se calculan con intervalos racionales de atan, no proceden
de una ROM del 8087. La salida son dos temporales de 80 bits, no una
tangente escalar con X fijado a uno.

Es un **perfil matematico Q128 experimental**. Los 67 bits del 8087 son 64
mas GRS, no 67 bits de precision flotante. Falta cualificar sus transferencias
internas, escalas por etapa, RC/PC y resultados numericos de FPTAN.
El modulo esta separado del secuenciador: el calculo numerico de D9 F2 sigue
fuera de la ISA ejecutable; las faltas de pila ya admitidas se describen en
`rounding-tangent.md`.
No acredita bits de silicio, efectos de pila/punteros ni tiempos originales,
y no cierra por si solo FPTAN para la candidata.

## Dominio y contrato

Acepta normales positivos `0 < angulo < pi/4`. La mayor entrada temporal
admisible se obtiene por intervalos de pi: `3FFEC90FDAA22168C234`; su siguiente
codificacion queda fuera. Ceros, negativos, denormales, unnormals e infinitos/NAN
se marcan fuera del dominio numerico, sin inventar excepciones de instruccion.
Por debajo de `2^-32`, X=1 e Y=entrada satisfacen la cota de error; es una
aproximacion del prototipo, no una afirmacion del algoritmo/bits del chip.

Para las demas entradas la escala Q128 representa exactamente los 64 bits
del angulo. Se reducen 16 angulos, se multiplica el residuo por si mismo
en 128 pasos y se divide en otros 128. Se reconstruye de i=16 a i=1 usando
los valores anteriores de ambas coordenadas, y se codifican a nearest/even
de 64 bits. Son 289 pasos habilitados; las respuestas inmediatas cuentan cero.
No se implementa una espera de 450 relojes ni se infiere una frecuencia FPGA.

La aceptacion captura la entrada; pausas, retencion de respuesta y consumo
con el trabajo pausado conservan los datos. Se permite consumir una respuesta
y aceptar otra en el mismo flanco. INIT cancela cada fase y una salida retenida.
Una invariante interna violada evita emitir coordenadas truncadas silenciosas.

## Cota independiente

El certificado racional comprueba la sucesion de angulos y el margen al limite
pi/4. Cada constante tiene error inferior a `1/2^128`, y el residuo final es
menor que `2^-16`. Cotas alternadas de seno/coseno dan
`0 < tan(r)-3*r/(3-r*r) < r^5/8`. El producto de ganancias de las 16 rotaciones
es menor que cuatro. Cuantizacion de division, cuadrado y rotaciones queda
acotada conservadoramente por `128/2^128` en cada coordenada y `4096/2^128`
en el cociente. Las coordenadas son positivas, X > 1/2 y Y < 1.

Para angulos >= `2^-32`, el error relativo anterior al empaquetado queda
acotado por `3/(8*2^64) + 4144/2^96`. El redondeo de las dos coordenadas agrega
como maximo `2*u/(1-u)`, `u=2^-64`, incluyendo su producto con el error previo.
El total es menor que el objetivo publicado `3*2^-64`. Para angulos menores
se usan `tan(x)>=x`, `sin(x)<=x` y `cos(x)>=1-x*x/2`.

Esto es una derivacion del perfil matematico, no una prueba formal de
equivalencia RTL ni un oraculo del 8087. El verificador usa simultaneamente
operaciones enteras directas para los bits del perfil y series de seno/coseno
independientes para el cociente real. Comprueba transiciones de atan, pi/4,
el borde pequeno, entradas aleatorias y todas las decisiones CORDIC en ambos
sentidos. Otro juego prueba empates pares/impares, sticky y carry del
codificador. Las pruebas fisicas deben cualificar por separado los dos
payloads originales y las banderas, sin usar estos resultados como respuesta
de silicio esperada.

Reproducir con `tools/check_tangent_kernel.py` y `tools/check_lint.py`.
Base historica y discrepancias de dominio: [transcendental-basis.md](transcendental-basis.md).
No se ha medido area, fmax, coste ni comportamiento en placa.
