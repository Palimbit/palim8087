# Cuadrado: conservacion GRS y dos incrementos distintos

Esta fase verifica un contrato aritmetico con enteros, no los controles del
8087 ni sus tiempos. FPTAN numerico sigue sin activarse. El instrumento propio
es `verification/booth_grs_reference.py`; la evidencia esta en
`evidence/booth-grs-instrument.json`.

## Evidencia de fuente y diferencias que importan

La [patente Intel US4338675A, III.A y III.E](https://patents.google.com/patent/US4338675A/en)
describe digitos equilibrados de radix cuatro, desplazamiento de dos bits,
acumulacion sticky por OR y una decision de redondeo posterior. Esto permite
investigar la conservacion de bits sin atribuir una politica CW a SQUARE.

La consulta ampliada al [listado fijado de Angela McEgo](https://github.com/a-mcego/granite/blob/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt)
incluye ahora FMUL 359..395, ademas de las ventanas ya registradas. FMUL
llama explicitamente a J11 tras el bucle; SQUARE no tiene esa llamada. Los
selectores de realimentacion decodificados son 0x12 y 0x13, respectivamente,
y difiere tambien un control de preparacion aun no resuelto. Por tanto,
reutilizar el ajuste final de FMUL para SQUARE requiere evidencia adicional.
No se deduce de aqui que ningun control oculto pueda incrementar la fraccion.

El resumen reproducible `evidence/fptan-square-multiply-controls.json` contiene
campos y aristas; ninguna palabra de ROM ni secuencia ejecutable. Los
significados de los selectores se apoyan en documentacion de operaciones aun
incompleta. No se descifra por analogia el control de entrada 0x25.

## Contrato matematico y conservacion

Sean a el multiplicando entero sin signo y b un multiplicador de n bits,
con n par. En el caso completo n=64. El objetivo antes del incremento es
codificar a*b / 2^n con una parte entera H y G/R/S. Para n=64 y P=a*b:

```text
H = P >> 64
G = bit 63 de P
R = bit 62 de P
S = OR de los bits 0..61 de P
W = H*8 + G*4 + R*2 + S
```

S indica una cola no nula, no el valor exacto de un tercer bit fraccionario.
Este es un formato de producto sobre una rejilla fija; no una normalizacion
IEEE ni un temporal80 terminado.

Nuestra derivacion mantiene por separado un entero con signo H, G/R/S y
el balance c. Para el siguiente par p del multiplicador:

```text
t = p + c
c_nuevo = 1 si t >= 3; 0 en otro caso
d = t - 4*c_nuevo           (d pertenece a {-1,0,1,2})
V = H + d*a
H_nuevo = floor(V/4)
G_nuevo = bit 1 de V
R_nuevo = bit 0 de V
S_nuevo = G OR R OR S       (del estado anterior)
```

El sumando es entero: no tiene cola independiente que pueda acarrear desde
GRS hacia H. Esto explica por que se puede separar su suma de la actualizacion
GRS. La division usa suelo con signo; desplazar logicamente un parcial
negativo destruye el contrato.

Si b_i son los primeros 2i bits de b, el parcial exacto tras i pasos es:

```text
T_i = a*b_i / 4^i - c_i*a
```

Se obtiene por induccion sustituyendo d=p+c_i-4*c_(i+1) en
T_(i+1)=(T_i+d*a)/4. El instrumento contrasta cada codificacion parcial
contra esta expresion racional exacta, calculada con enteros y potencias de
dos. El desplazamiento con sticky preserva sus dos bits de guarda y la
existencia de la cola aun cuando T_i sea negativo. El estado inicial de esta
derivacion es cero, incluido GRS; su correspondencia con los controles de
preparacion del chip sigue pendiente.

Tras n/2 pasos falta sumar c*a. Esa **correccion terminal de Booth** puede
ser un multiplicando entero. No es el incremento de redondeo de una unidad
en H. Este ultimo se calcula aparte, solo si el llamador lo solicita
explicitamente, a partir de G/R/S, paridad, signo y uno de los cuatro RC.
El instrumento no enlaza esa solicitud con el CW de FPTAN ni publica flags.

## Ramas cortas: identidad comprobable, condicion original pendiente

El listado muestra desplazamientos de 40 y 30 bits y literales de contador
11 y 16 para los caminos cortos de FMUL y SQUARE. No se afirma que esos
contadores identifiquen por si solos el numero de ciclos o el predicado.
Si se procesan 24 y 34 bits, respectivamente, y solo se eliminan ceros:

```text
a*(b >> 40)/2^24 = a*b/2^64     si los 40 bits bajos de b son cero
b*(b >> 30)/2^34 = b*b/2^64     si los 30 bits bajos de b son cero
```

La igualdad incluye G/R/S con la recurrencia investigada. Se comprueba sobre
2200 entradas adicionales, sin asignar a 0x25 ese predicado. La rama real,
la puesta a cero/inyeccion de acarreo y la planificacion de la nanomaquina
todavia requieren descifrado. No se concluye que la reduccion dependa de PC.

## Verificacion y uso para la integracion

```text
python tools/check_booth_grs.py --output build/booth-grs-final-20261030
python tools/audit_fptan_control_flow.py --output build/square-multiply-controls-20261030.json
```

El resultado final verifica 87423 productos: exhaustivo en 4, 6 y 8 bits,
el corpus propio completo de productos de 64 bits y las identidades cortas.
Pasan 797564 invariantes parciales y 699384 decisiones explicitas de
incremento contrastadas mediante cociente/resto exactos. Hay cobertura de
parciales negativos, cuatro digitos, balance terminal, sticky y empates
nearest/even con ambas paridades. Se comprueba que las sumas escaladas caben
en un contenedor con signo de 70 bits; no es una medicion de area.

Siete fallos deliberados se detectan: perdida de sticky, XOR en vez de OR,
balance terminal omitido, complemento negativo sin acarreo, desplazamiento
logico negativo, sticky usado como acarreo entero e incremento prematuro.
Son comprobaciones nuevas del instrumento, no pruebas RTL ni observaciones
del 8087; no se suman las ejecuciones exploratorias anteriores.

La integracion requiere cualificar el inicio y final del bucle real y las
transferencias posteriores: entradas de fraccion frente a fraccion/GRS, dos
desplazamientos del cuadrado, acarreo y copia hacia el calculo de X. El
producto exacto existente sigue siendo la referencia interna del proyecto. Los
casos de PC/RC y limites ya preparados en P87ALL siguen disponibles y no
cambian.
