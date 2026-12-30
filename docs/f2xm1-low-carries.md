# F2XM1: acarreos bajos e informacion sticky

Las21 discrepancias del perfil PC3/RC0 siguen pendientes. Esta fase ensaya
el transporte de campos bajos, manteniendo las constantes y la semilla/D
propias. No cambia RTL o ISA ni se adopta la mejora parcial observada.

## Ensayos de campos y acarreos

Se alinean los terminos de N+(N+D)*2^-i, o sus tres sumandos separados,
en coordenadas propias67/68 normalizadas o ancladas al factor. Se contrasta
descartar cola o hacer jam, con recorte opcional de N+D antes de desplazar.
Sobre los campos alineados se compara suma entera, OR del bit inferior y
bloqueo de acarreo desde el campo bajo hacia la fraccion superior. Los cuatro
bits bajos de la coordenada68 no identifican cuatro GRS fisicos. No se simulan
anchuras nativas, desbordamiento de registros o controles originales.

Las72 combinaciones uniformes se contrastan con los440 argumentos factorizados.

| Politica | Mejor coincidencia /440 |
| --- | ---: |
| Suma aritmetica | 419 |
| OR del bit inferior | 420 |
| Acarreo del campo bajo bloqueado | 258 |

Los mejores tres perfiles corrigen cuatro errores previos y rompen tres casos
antes correctos. Sus20 errores no son una solucion de los21 del perfil actual.
No se selecciona esa variante ni se afirma un progreso de fidelidad nativa.
Ademas los mejores perfiles usan jam desactivado: su bit inferior es un bit
numerico truncado, no un sticky cuya semantica se haya identificado.

## Por que un sticky no es un bit numerico completo

Se usa la codificacion propia E(x): parte entera con su bit inferior sustituido
por el OR de toda la cola. Para un prefijo par P, el codigo P+1 representa
cualquier valor del intervalo abierto (P,P+2). Para dos prefijos pares P,Q,
estos tres ejemplos tienen exactamente los mismos operandos codificados:

| Colas reales tras P,Q | Codigo de la suma real |
| --- | --- |
| 1/4 y1/4 | P+Q+1 |
| 1/4 y7/4 | P+Q+2 |
| 7/4 y7/4 | P+Q+3 |

Sumar los dos codigos como enteros devuelve P+Q+2. Mantener OR en el bit bajo
devuelve P+Q+1. Ninguna de esas reglas puede representar siempre las tres
posibilidades.64 pares de prefijos, incluidos grandes prefijos, verifican
esta ambiguedad mediante576 comprobaciones racionales.

Es una restriccion de informacion del modelo, no una observacion del8087.
No demuestra que el hardware pierda esos datos: puede conservar otras colas,
flags o estados. Tampoco demuestra que esta ambiguedad cause los21 errores.
Impide justificar una correccion nativa solo por cambiar suma por OR o por
tratar cada sticky como una unidad exacta antes de sumar.

## Verificacion y continuidad

tools/check_f2xm1_low_carries.py --output build/NUEVO reproduce el estudio.
285936 alineaciones se comprueban con Fraction y se verifican desplazamientos
exactos de operandos. Se reproduce la base419/440 y se registran las regresiones
de cada variante. evidence/f2xm1-low-carries.json conserva fuentes, entrada,
puntuaciones, fallos y los64 certificados de ambiguedad. Las fuentes de la
captura previa se verifican antes de ejecutar el analisis.

Sin nuevas capturas, fuentes externas, cambios de coeficientes, sintesis,
pruebas RTL repetidas o limpieza. La campana DOS actual ya contiene los440
argumentos PC3/RC0 y sus seis archivos se verifican, sin otra entrega.
Sigue pendiente identificar el estado que conserva el paso antes de comprimir
la cola, junto con las incertidumbres de semilla/D y escalas originales.
