# Suma, resta y reconstruccion conservadora GRS

Se incorporan tres bloques propios: `palim8087_grs_add`, una rotacion
`experimental/palim8087_cordic_rotate_step` y el controlador
`experimental/palim8087_cordic_inverse_grs`. Siguen separados del secuenciador.
No implementan la seleccion original de redondeos ni completan FPTAN numerico.

Son codigo y pruebas originales GPL-3.0-or-later, derivados de intervalos racionales y del
algoritmo matematico ya documentado en Nave 1983 y en el analisis de FPTAN de
Shirriff. Se reutiliza el desplazador propio con su autoria. No se consulta una
fuente nueva ni se importa o traduce RTL, microprogramas, palabras ROM o pruebas
externas. Se conserva la exposicion previa registrada en sources.json; no se
afirma un proceso sin exposicion.

## Magnitudes a escala comun

Cada operando de 68 bits tiene prefijo par P=word&~1. Si S=0 representa P
exacto; si S=1 representa P+t con 0<t<2. Las colas de las dos entradas se
consideran **independientes**, aunque las palabras coincidan. Dos copias de la
misma palabra con S=1 no demuestran que sus colas reales sean iguales.

El sumador entrega magnitud y signo separados. Las entradas no tienen signo;
una resta puede dar resultado negativo. El cero exacto tiene signo matematico
positivo: la regla de cero con signo de una instruccion queda en el llamador.

Con ninguna cola, suma y resta son exactas. Con una sola cola, la clase GRS
del resultado es unica. En una suma queda prefijo P_A+P_B con S=1. En una resta
se trabaja con D=P_A-P_B:

| Cola desconocida | Condicion | Prefijo de la magnitud | Signo |
| --- | --- | --- | --- |
| Solo A | D>=0 | D | positivo |
| Solo A | D<0 | -D-2 | negativo |
| Solo B | D>0 | D-2 | positivo |
| Solo B | D<=0 | -D | negativo |

Se fija S=1. D es par, por lo que los prefijos ajustados son no negativos.
El ajuste de dos unidades representa el intervalo abierto al restar una cola;
no es un redondeo flotante. D=0 con cola solo en B produce una magnitud positiva
desconocida y signo negativo, no cero. Los tests incluyen ese caso.

Con dos colas la suma recorre un intervalo de anchura cuatro, y la resta
tambien puede cruzar clases GRS o cambiar de signo. El bloque rechaza esa
solicitud, sin elegir un punto representativo. Rechaza igualmente un resultado
que no cabe en 68 bits. Unsupported no es una excepcion arquitectonica.

El acumulador compartido de 70 bits retiene signo y rango antes de decidir el
resultado; ese ancho es una eleccion propia. El servicio requiere dos flancos,
o tres cuando se necesita obtener el valor absoluto de una diferencia de
prefijos negativa. Dos colas se rechazan al capturar, con contador cero.
No son ciclos del 8087 ni una descripcion de su sumador fisico.

## Rotacion con anclas independientes

Bit 66 de X e Y tiene exponentes ex y ey, respectivamente. Para el indice i:

    X' = X - Y/2^i
    Y' = Y + X/2^i
    ox = max(ex, ey-i)
    oy = max(ey, ex-i)

El controlador alinea X e Y para X' mediante desplazamientos a derecha
ox-ex y ox-ey+i; para Y' usa oy-ey y oy-ex+i. Las diferencias se calculan
con 20 bits con signo para no envolver al combinar los extremos de los
exponentes de 18 bits. Distancias >=67 se saturan por el contrato GRS.

Se comparten un desplazador y un sumador. Ambas expresiones usan los **X/Y
originales**; la Y nueva nunca usa la X ya restada. La rotacion entrega las
anclas nuevas y el signo de X'. Si un hijo rechaza, devuelve ambas magnitudes
cero, sin publicar una pareja parcial valida. Una unica rotacion admite X'
negativo; la cadena completa rechaza ese caso por su contrato de coordenadas
positivas. No se atribuye ese rechazo al dominio de la instruccion original.

El contador suma los servicios de cuatro desplazamientos y dos operaciones,
mas doce flancos de despacho/captura de hijos en una operacion completa.
Los rechazos tempranos terminan antes. Pausas no consumen flancos; una
respuesta hija no se drena mientras el padre esta pausado. INIT llega a todos
los niveles y cancela incluso una respuesta hija ya pendiente.

## Cadena inversa y limites de admision

El controlador recorre 15..0 con decision[15-i], conservando magnitudes y
anclas entre rotaciones. Mascara cero copia inmediatamente las entradas;
una mascara no nula inspecciona los dieciseis indices. Cada rotacion tomada
agrega dos flancos de despacho/captura a su contador. El contador de 13 bits
se dimensiona por una cota conservadora del servicio propio, no por ciclos
historicos. Un rechazo limpia magnitudes y anclas antes de responder.

La referencia contrasta las respuestas aceptadas con trayectorias Fraction
independientes, conservando los dos valores anteriores en cada expresion.
La referencia matematica recorre las 65536 mascaras sobre una pareja exacta.
El RTL usa una seleccion de mascaras que incluye la base, todos los pares,
bloques consecutivos, una muestra de paso 64 y patrones alternos/completos;
ademas retiene todas las entradas del frontend, faltas de informacion y extremos.
Se separan en el certificado los recuentos matematicos y de simulacion.
No se ha unido en un top RTL el frontend con esta cadena; las palabras del
frontend se suministran como fixtures generadas por su modelo.

En las 1952 entradas de ese frontend se admiten 77, todas de mascara cero;
las 1875 que requieren rotacion se rechazan. **No hay un camino FPTAN numerico
habilitado por esa admision.** Conservar una palabra GRS intermedia exacta
exige mas informacion que decidir algunos redondeos finales a 64 bits. Este
resultado localiza una limitacion de nuestro contrato, no demuestra un fallo
del chip ni determina cuales son sus controles internos. Tampoco cambia el
certificado anterior de 934 parejas ambiguas: era otro instrumento con otro
contrato. No se suman ni mezclan sus admisiones.

Sigue pendiente cualificar las transferencias a temporales de 64 bits,
incluidos los controles de redondeo y las escalas originales. Este controlador
matematico no sustituye por una precision flotante de 67 bits los 64+GRS, ni
se convierte en una implementacion original por reproducir la formula.

La ejecucion local final aprueba 1872504 comprobaciones RTL: 9938 vectores
del sumador, 8031 de una rotacion y 3164 de la cadena. Se detectan 22 mutaciones
de signos, prestamo, saturacion/alineacion, orden, uso de operandos antiguos,
pausa y reset de hijos. Verilator estricto de todos los casos tambien pasa.
La exploracion racional de la cadena incluye 67524 casos y 41523 testigos de
trayectorias aceptadas; esos recuentos no se suman como comprobaciones RTL.

Los contadores, pruebas y certificados se conservan en evidence/grs-inverse*.json
y evidence/grs-rotation-certificate.json.
No se mide sintesis, ocupacion ni frecuencia en esta fase. P87ALL permanece
intacto, sin repetir la preparacion del PCS86 ni producir respuestas esperadas
de silicio a partir de este modelo.

Ejecutar en una carpeta build nueva:

    python tools/check_grs_rotation.py --iverilog-bin <bin> --output build/<nombre>

Continuacion: [temporales de 64 bits y camino CORDIC integrado](temporary64-tangent.md).
El rechazo anterior se mantiene en este contrato estricto. El nuevo bloque
decide datos redondeados mediante limites abiertos y explora perfiles explicitos;
no acredita por ello los controles originales ni cambia esta evidencia historica.
