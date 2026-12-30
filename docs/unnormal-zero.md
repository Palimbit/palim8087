# Suma/resta exacta de unnormal y cero a PC64

Se amplia el nucleo aritmetico desde
`7c767856d998e52197689aab4fc24770ac2460bb`: un unnormal finito no nulo sumado
o restado con un cero verdadero conserva su codificacion no normalizada a
PC=3. Se cubren ambos ordenes y signos. El valor matematico debe estar en el
rango normal temporal; los unnormals diminutos, PC24/53/reservado, pseudo-ceros
y otros dominios siguen fuera de esta ampliacion.

## Fuente y alcance

Las tablas S-25/S-26 del [manual Intel iAPX86/88, agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/)
establecen la normalizacion segun el operando de mayor valor absoluto y las
reglas de cero/signo. Se han cotejado visualmente S-70/S-71, PDF753/754, del
original previamente registrado. El recibo conserva SHA, paginas, renders y
receta. Originales/imagenes quedan fuera de Git y no se importan algoritmos.

Deduccion del caso acotado: el operando no nulo domina, no se pierde ningun
bit a PC64 y sumar/restar cero no sale del rango. Se conserva exponente y
significando crudos, con signo segun la operacion, tag valid y sin I/D/O/U/P.
No se normaliza por parecerse al resultado de una FPU posterior. La excepcion
D de un operando de memoria denormal sigue perteneciendo al transporte/conversion.

La restriccion de rango usa el exponente normalizado de trabajo ya disponible;
no convierte ese operando ni agrega una excepcion. Un exponente de trabajo
menor que1 queda fuera, en lugar de inventar la respuesta de normalizacion/U.
PC24/53 no se admiten aunque algunos valores concretos fueran exactos: sus
reglas con significancia reducida necesitan una ampliacion propia.

## Implementacion y pruebas

El unico RTL modificado es `palim8087_arithmetic.sv`: un camino de copia exacta
antes del rechazo de dominios no cubiertos. Se reutilizan detectores de cero,
unnormal y exponentes de trabajo. El secuenciador sigue leyendo operandos y
escribiendo/cobrando los cinco limbs antes de tags/pop/resultado. No cambian
memoria, arbitraje, pines, acuses ni el manejo de FNINIT.

La referencia reconstruye el valor con Fraction sobre la escala del exponente
original, sin copiar el selector de bits del RTL ni ejecutar x87 anfitriona.
Comprueba equivalencia racional y limites.9504 secuencias recorren las nueve
formas de registro add/sub/reversa/indexada/pop, TOP circular, signos, RC,
limites PC, controles capturados, pausas y respuesta retenida; INIT cancela
lectura y escritura parcial usando operandos del nuevo dominio.

130064 vectores primitivos cubren los63 numeros posibles de ceros iniciales,
dos significandos por exponente, ambos ordenes/signos, todos los PC/RC y
mascaras. Incluyen pequenos, pseudo-cero, denormal/especial y mul/div para
proteger el limite.1053482 comprobaciones de unidad y466887 integradas pasan.
La unidad exacta de la base falla; siete mutaciones deben fallar por assertion:
omitir PC/rango/orden, normalizar la copia, perder signo, filtrar a mul/div o
inventar P. No se cuentan timeouts/watchdogs como deteccion.

El banco de memoria ya incluye cero y denormales short/long en ambos sentidos
de resta. A PC64 la nueva copia permite estos casos cuando D esta enmascarada,
conservando D junto al resultado. D sin mascara sigue siendo previa y no
publica datos. Se repiten aritmetica ordinaria, unnormal normal-dominante,
memoria, transporte de bytes y lint estricto; recibos detallan las configuraciones.
Las expectativas que cambian se contrastan con el modelo anterior para exigir
que pertenezcan exclusivamente al dominio nuevo.
El auditor conserva17580 entradas ordinarias sin cambios de resultado;
en12480 entradas de memoria solo cambian126 rechazos previos del dominio nuevo.

El camino informa0 pasos de calculo habilitados, igual que otras respuestas
inmediatas del nucleo; el secuenciador conserva su trabajo de registros. Este
numero no es latencia original ni autoriza fabricar una demora historica.
Sin FPGA final identificada no hay fit/STA de placa, bitstream, nueva area o MHz.

## Observaciones originales acumulativas

UZR agrega384 casos a P87ALL: tres ceros iniciales1/32/63, exponente bruto
LZ+1 o16383, ambos signos de unnormal/cero, orden, FADD/FSUB y cuatro
RC a PC64. Son entradas/codigos propios completamente enmascarados. Se guardan
payloads/flags brutos, sin respuesta del chip incorporada. El validador revisa
el inventario compilado y rechaza ocho corrupciones.

Version `BFB08CA2F0DD9E11`:22239 genericas mas1072 BCD,56 modulos/23311 filas;
paquete `build/unnormal-zero-suite/P87DOS.zip`, fuera de Git. Se conservan todas
las21855 entradas anteriores, IDs/codigo/CRC/hash y BCD. No se ejecuta hardware.
Restan unnormal dominante general, empates, dos unnormals,
multiplicacion/division y cualificacion fisica/temporal.

    python tools/check_unnormal_zero.py --iverilog-bin PATH --output build/NEW

Recibos `evidence/unnormal-zero-*.json`; fuentes y estado global conservan la
distincion entre regla documentada, deduccion y simulacion propia.

Seguimiento de especiales: el auditor v2 fija la composicion memoria/especiales
de la base en ambos lados del contraste para aislar esta ampliacion aritmetica
de las [filas especiales posteriores](unnormal-special.md). Conserva126 deltas
y17580 resultados ordinarios; no modifica los recibos historicos v1.

La [ampliacion exacta posterior a PC24/53](unnormal-exact-pc.md) admite ahora
las copias cuya cola de precision ya es nula, manteniendo los demas limites.
El auditor v3 fija tambien el perfil aritmetico PC64 posterior para conservar
la delta historica126 sin absorber esa nueva ampliacion.
