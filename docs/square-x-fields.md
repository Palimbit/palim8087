# Preparacion del cuadrado y transferencia de campos hacia X

Esta fase implementa y prueba un contrato experimental de campos. No asigna
los controles pendientes del 8087 ni habilita FPTAN numerico en la ISA.

## Observaciones publicadas y preparacion

El [analisis FPTAN de Shirriff](https://www.righto.com/2026/09/8087-tangent-cordic.html)
distingue copias de fraccion hacia X y copias con redondeo hacia Y. La
preparacion incluye la copia de tmpC a la fraccion de tmpA y la puesta a cero
del registro de suma antes del bucle. El listado fijado confirma selectores
distintos, pero no resuelve todas las acciones de la nanomaquina.

La consulta de [CREATE_DENORM en FSCALE](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html)
muestra que copiar la fraccion y generar/copiar GRS pueden ser operaciones
separadas. Por ello una anotacion de desplazamiento no basta para decidir
si se conserva, borra o regenera una cola.

El [estudio del sumador](https://www.righto.com/2026/06/intel-8087-adder-reverse-engineered.html)
describe seleccion de acarreo y entradas complementadas. La anotacion cin=0
de la resta de X motiva comprobar sus campos inferiores; no se convierte
automaticamente en una resta entera de una unidad sin conocer esos campos.

Los selectores consultados y sus limites quedan en
`evidence/square-x-accesses.json`. Sigue sin descifrarse el control completo
de preparacion. No se importa ROM, listado o codigo de otro proyecto.

## Una copia de fraccion no equivale a normalizar y redondear

Derivacion propia sobre el perfil matematico actual del reductor: si su
palabra residual R usa unidad 2^-82, copiar sus 64 campos superiores da
s=R>>3 con unidad 2^-79. Su exponente implicito es -16; s puede tener ceros
delante, incluso ser cero. No debe imponerse una normalizacion IEEE a esa
identidad de campos.

En 1952 palabras de nuestro reductor, 946 copias eliminan bits no nulos y
dos dejan fraccion cero. Hay 15616 comprobaciones cambiando solo los tres
bits bajos, sin cambiar la fraccion copiada. La perdida absoluta es inferior
a 2^-79. Estos son datos de constantes matematicas y palabras literales del
proyecto, no una captura ni una certificacion del GRS nativo. El perfil
normalizado RNE64 anterior conserva su historial y sigue siendo otra hipotesis.
Sus resultados de error no se trasladan automaticamente a este contrato.

## Dos desplazamientos y una resta de patrones

Sea P=s*s, H=floor(P/2^64) y k el desplazamiento explicito. Si no se incrementa
H entre copias, las dos derechas de fraccion cumplen:

```text
Q = floor(floor(H/2^k)/2^k) = floor(P/2^(64+2k))
```

El prefijo Q no necesita los bits inferiores del producto para esta
identidad. No autoriza a perderlos en otro consumidor o a suponer que el
productor no incremento H. En las 1952 palabras estudiadas, agregar una
unidad a H tampoco cambia Q con k=16; esto no es universal ni descarta que
un cambio de GRS altere la resta posterior.

Para estudiar esa resta se usan **patrones fisicos explicitos**, no dos
intervalos matematicos sticky. Sea C=3*2^62, a y b campos de tres bits y c
un acarreo explicito. Una suma con complemento de 67 bits produce:

```text
resultado = (C-Q)*8 + a-b-1+c
X_fraccion = C-Q-1 + floor((7+a-b+c)/8)
prestamo_de_una_unidad = (a+c <= b)
X_grs = (a-b-1+c) mod 8
```

Esto acota la ambiguedad, bajo ese contrato, a dos valores consecutivos de X.
Con c=0 hay prestamo en 36 de los 64 pares de campos y no en 28. Con c=1
las cuentas son 28 y 36. Incluso cin=0 puede acabar sin prestamo si a>b.
Falta determinar que patrones y mascaras entrega realmente cada control.

## Bloque RTL experimental

`palim8087_square_x_fields` recibe el producto ya separado en H/GRS, k,
ambos campos bajos y acarreo. Selecciona H, ejecuta dos derechas y la resta
de patrones; devuelve Q, la fraccion X, sus tres bits inferiores y el GRS
original del producto como metadato separado. No genera, selecciona o
presupone el estado original de los campos bajos. No contiene puerto CW/RC.

Admite k=16..63, donde el resultado conserva el marco positivo normal; otros
valores se rechazan como fuera del contrato, sin excepcion arquitectonica.
Captura todas las entradas, respeta pausas, respuesta retenida e INIT. Son
tres flancos de servicio habilitados tras captura para una peticion admitida,
no tres relojes del 8087. Todavia no esta conectado al secuenciador numerico
ni sustituye al productor exacto de 128 bits del prototipo.

Pasan 67658 vectores y 753808 comprobaciones RTL. Se detectan seis fallos:
acarreo forzado, cada cola eliminada, campo de fraccion desplazado,
segunda derecha omitida y contador duplicado que desborda seis bits.
Verilator estricto del nuevo bloque y de todos los casos registrados pasa.
La comprobacion usa una division entera unica y resta con signo como oraculo,
en lugar de copiar las etapas RTL. No se repite sintesis ni se mide area.

## Contraste ya preparado

Para la entrada 2^-30 (`3FE18000000000000000`), el certificado local identifica
doce casos existentes en P87ALL. Bajo las hipotesis indicadas en el recibo,
los dos resultados de X son `3FFFBFFFFFFFFFFFFFFC` y `3FFFBFFFFFFFFFFFFFFB`.
Son predicciones condicionales de campos, no respuestas acreditadas del chip;
no predicen excepciones ni seleccionan CW. El analizador PC/RC existente
podra comparar sus capturas cuando esten disponibles.

Los recibos `square-x-fields.json`, `square-x-transfers.json`,
`square-x-accesses.json` y `square-x-lint.json` conservan fuentes y hashes.
P87ALL no cambia. El siguiente paso es cualificar las mascaras y el estado
bajo real que sale de SQUARE y de sus desplazamientos, antes de elegir una
de estas salidas.
