# Normalizacion serie para coordenadas trascendentes

Bloque original GPL-3.0-or-later, separado del secuenciador. Reutiliza `palim8087_round`
para convertir una magnitud escalada a temporal real normal con PC/RC
explicitamente suministrados por el llamador. No selecciona la politica de
FPTAN, no genera excepciones ISA y no cierra los redondeos internos del chip.
Intel 1980 S-17 fundamenta el significado de G/R/S, no este calendario interno.

## Contrato numerico

La entrada contiene 68 bits positivos: un bit adicional de desbordamiento,
64 de significando y G/R/S. El exponente sin sesgo es el de su bit 66;
es una escala de interfaz, no necesariamente un numero ya normalizado.
Si S=0, los bits inferiores a R son exactamente cero. Si S=1, S resume una
cola desconocida estrictamente entre 0 y 2 unidades del bit cero.

Cada flanco de trabajo desplaza como maximo una posicion. El desplazamiento
a derecha combina con OR los bits expulsados. A izquierda, el bloque no
convierte ciegamente un resumen OR en bits conocidos. Para una precision p,
solo acepta hasta 65-p desplazamientos con S=1 en nearest/even, o 66-p
en redondeos dirigidos/chop. Mas alla, las colas posibles pueden producir
resultados distintos; devuelve `unsupported` y exige datos mas precisos.
Con S=0 se permite toda la normalizacion exacta. Un valor formado solo por S
no determina ni su exponente y tambien se rechaza.

El resultado se redondea una sola vez a p, sin pasar por un resultado previo
de 64 bits. Solo se admiten resultados con exponente normal antes y despues
del redondeo. Rangos especiales y PC reservado son diagnosticos sin flags
ISA supuestos. El cero exacto conserva signo. `response_inexact` describe la
cuantizacion de esta coordenada; no determina por si solo P de FPTAN.

## Prueba independiente

El oraculo usa intervalos racionales: prefijo exacto mas cola cero, o cuatro
testigos dentro del intervalo abierto de S=1. Los extremos se aproximan a
512 posiciones. La cuantizacion es monotona y sus fronteras son diadicas
de mucha menor profundidad; si los dos extremos redondean igual, toda la
cola redondea igual. Si no, se exige `unsupported`. El prefijo es par y el
intervalo abierto mide dos unidades: con cuanto de salida >=2 no contiene
otro numero representable en su interior. Asi la inexactitud tambien queda
determinada. Nearest necesita cuanto >=4 para no perder su guard; los modos
dirigidos pueden aceptar cuanto=2. Es una deduccion del contrato, no un dato
observado en silicio.

Se recorren todos los bits lideres, los PC/RC/signos, empates de distinta
paridad, acarreo, rangos completos del exponente y fronteras de precision
perdida. Se prueban pausa, entradas cambiantes tras captura, respuesta
retenida, drenaje pausado, drenaje/captura simultaneos y cancelacion durante
normalizacion, empaquetado y respuesta retenida.

El calendario es de 0 a 67 flancos habilitados del servicio; no son ciclos
originales de FPTAN. No hay division, multiplicador ni desplazador variable
de normalizacion. El bloque podra reutilizarse para X e Y sucesivamente,
cuando se cualifiquen la escala y las transferencias que lo alimenten.
Falta conectar el calculo numerico original y su respuesta ante P sin mascara.
