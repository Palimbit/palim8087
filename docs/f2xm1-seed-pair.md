# F2XM1: productor N/D y cadena de palabras enlazada

Se completa un productor experimental de numerador/denominador y se enlaza
en RTL con reduccion, transferencia y reconstruccion de ambos extremos.
**El perfil numerico general permanece rechazado y no se habilita en ISA.**
Las palabras de salida estan verificadas para controles explicitos; todavia
no identifican el comportamiento interno del 8087 original.

## Productor y escalas

`palim8087_f2xm1_seed_pair` recibe residuo entero Q82 y 16 decisiones.
El residuo admite hasta 67 bits; el bit superior produce rechazo.
La transferencia existente obtiene RNE64 y su mismo valor N Q83 de 69 bits.
Tres productos propios 64x64 forman el cuadrado y su producto por B.
La pareja B inferior/superior se conserva como dos caminos, sin seleccion
por operando. Los dos denominadores se redondean hacia arriba a 67 bits.
Las constantes siguen generadas por intervalos matematicos propios.

La identidad de este contrato es

```text
N = r
D = A - r/2 + B*r*r/4
A = palabra nearest67(log2(e))
B = palabra floor67 o ceil67(ln(2)/3)
```

Para r normalizado con exponente <=-66, 0<r*2^65<1 y el cuadratico
es menor que el termino lineal. Por tanto ceil67(D) es exactamente A,
sin multiplicar. Para cero se entrega N=0 y D=A. Es una consecuencia del
contrato propio, no una rama nativa identificada. Para el resto se conserva
parte entera, fraccion y prestamo; los desplazamientos cubren ahora tambien
residuos mas pequenos y el extremo superior del tramo general.

Servicio de productor: de 2 a 158 flancos habilitados, incluida la
transferencia. Devuelve tambien el temporal de 80 bits y las decisiones
capturadas. Mantiene el resultado, admite consumo pausado y cancela los
dos hijos con INIT. Estos pasos no son tiempos de instruccion originales.

## Conexion de produccion de palabras

`palim8087_f2xm1_reciprocal_words` conecta el reductor existente con el
productor nuevo y dos reconstruidores. Cada uno conserva su D y actualiza
N <- N+(N+D)*2^-i, en orden inverso, con floor68. No se divide la semilla
antes de reconstruir. Se entregan N inferiores/superiores Q83 de 87 bits
y ambos D Q66; falta el cociente final y el retiro arquitectural.

El contrato de entrada es el mismo normalizado de palabras del reductor,
incluido primer indice y rechazo del bit superior. No decide el dominio
ISA de un operando de 80 bits. Tampoco se afirma que los dos cocientes
finales formen un intervalo fisico certificado: son dos caminos explicitos
de la hipotesis. Maximo de contrato: 196 flancos habilitados.

## Control cuadratico que no supera el contraste independiente

Se investigan 637 combinaciones propias de recortes antes/despues de la suma
y precision del termino cuadratico. De 1114 entradas conocidas sin factores
segun nuestro reductor, solo una combinacion ajusta todas: cuadratico
floor32, sin recorte lineal adicional y denominador ceil67.

Se congela ese perfil antes de otra captura: 128 argumentos elegidos para
distinguirlo del anterior y 128 aleatorios, todos nuevos, PC3 y cuatro RC.
La captura **lo rechaza: 328/1024 discrepancias**; el perfil anterior tiene
200/1024 en el mismo conjunto. En la cohorte aleatoria son respectivamente
12 y cuatro filas; tambien hay diferencias nuevas fuera de los casos
buscados deliberadamente. Ninguna salida cae fuera de las dos predicciones.

Se conserva el control como `EXPERIMENTAL_QUADRATIC32=0` por defecto y
variante de laboratorio, no como original. Ambas variantes tienen contrato
RTL probado; ese exito no aprueba sus resultados numericos. El resto de la
reconstruccion ya discrepaba en 21 argumentos aun usando la nueva semilla.
Ni ese ajuste ni sus porcentajes son una candidata aceptada.

Recibos: `evidence/f2xm1-seed-controls.json`,
`evidence/f2xm1-quadratic32-followup.json` y
`evidence/f2xm1-quadratic32-analysis.json`.

## Exclusion exacta de un ajuste de A

Sobre 1370 entradas sin factores del modelo se invierte la celda de salida
RNE64 para obtener todos los enteros D67 admitidos. Si son Kmin..Kmax,
el denominador real escalado debe estar en (Kmin-1,Kmax]. Esto da una
restriccion exacta sobre A. Se amplia cada intervalo sobre todos los B entre
las dos palabras vecinas, no solo el extremo elegido.

La interseccion es vacia. Los testigos mas restrictivos son
`3FC58000000000000001` y `3FEF95FA449DF6BD824D`. Se guardan sus celdas y
fracciones exactas; el analizador pasa 10601 comprobaciones. Esto descarta
un A real global, de cualquier precision, **solo** para cuadratico exacto
en esas coordenadas, ese intervalo B y denominador ceil67. No descarta otros
algoritmos/transferencias ni constituye una observacion del microprograma.

## Validacion y campana PCS86

Por cada uno de los dos perfiles: **1300 vectores del productor y 927 de la
cadena**. Total: **918366 comprobaciones RTL**, trece mutaciones detectadas.
INIT se prueba en 159 puntos del productor y 197 de la cadena, con
recuperacion, por perfil. Pausas, entrada viva, mascaras, extremos B y
resultados retenidos estan incluidos. Lint global 48/48, y lint dedicado
para las cuatro combinaciones de modulo/perfil.

707 argumentos software observados se usan como entradas para comprobar
el enlace contra Fraction exacta. **No son 707 resultados numericos
aprobados contra E8087**: se contrasta el contrato de palabras.
No hay nueva sintesis, Fmax, medida de area, IRQ/IR, PC fisico o timing.
Recibo `evidence/f2xm1-seed-pair-rtl.json`.

Suite **E430BEB3C89085A5**: **15197 observaciones, 34 modulos**, 657408 bytes
FAT12 incluida carpeta. Agrega las 256 entradas nuevas PC3/RC0; 16 tambien
cruzan el resto de PC0/2/3 y RC0..3: 432 filas nuevas. Conserva todos los
casos anteriores y el binario BCD. Mayor COM: 52821 bytes <65280.
Recolector sintetico completo, ocho controles de fallos y nueve tests de
analizador pasan. No se ejecuta COMMAND.COM ni el PCS86. Las ocho entregas
anteriores siguen intactas.

Version completa: `palim8087-pruebas-PCS86-20261031-F2XM1-ND`. No deben
mezclarse versiones. El siguiente paso es resolver las transferencias
efectivas del cuadratico y reconstruccion con las nuevas celdas restrictivas;
la division final e ISA requieren cerrar esas discrepancias y las excepciones
nativas.
