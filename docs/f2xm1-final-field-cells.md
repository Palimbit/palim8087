# F2XM1: celdas de la transferencia final

Siguen abiertas las 21 discrepancias. Esta fase estudia exclusivamente el
transporte final de N/D despues de la reconstruccion propia: reductor, semilla
corta, D y pasos floor68 permanecen fijados. No cambia RTL, ISA, tiempos o
fuentes externas, ni se consulta de nuevo E8087 o el chip fisico.

## Proyecciones de campos

Se usan los 440 argumentos factorizados de la captura emparejada previa.
En coordenadas normalizadas propias, N tiene 68 bits y D tiene 67. Se mantienen
los 64 superiores y se enumeran todas las mascaras de conservacion de los
cuatro inferiores de N y tres inferiores de D: 16 por 8, 128 perfiles.
Estos campos son una hipotesis matematica; no identifican fraccion, GRS o
bit extra de ningun registro original.

Ningun perfil mejora las 419 coincidencias. Solo conservar todos los bits
(mascaras N=15, D=7) alcanza ese resultado. Borrar campos en esta transferencia
no soluciona la reconstruccion; no se selecciona una mascara por ajuste.

## Correcciones arbitrarias bajo claves limitadas

Para cada N,D se obtiene la celda cerrada [L,U] del resultado E8087 RNE64.
Si u es una unidad del N normalizado a 68 bits, cualquier correccion final
N'=N+delta*u con D fijo necesita cumplir:

`(L*D-N)/u <= delta <= (U*D-N)/u`

Conservar ambos extremos amplia la celda cuando el resultado tiene mantisa
impar: una interseccion vacia sigue siendo una exclusion rigurosa. Los empates
RNE se verifican por separado, incluyendo cambios de binada. Se intersectan
estas celdas entre casos que comparten una clave. La correccion puede ser
cualquier numero real, no solo un entero o una mascara.

| Clave de la correccion delta | Grupos | Grupos contradictorios |
| --- | ---: | ---: |
| Una constante global | 1 | 1 |
| Solo ultimo factor | 15 | 8 |
| Solo cuatro bits bajos de N | 16 | 8 |
| Cuatro bits bajos de N y ultimo factor | 163 | 0 |
| Cuatro bits bajos de N y tres bajos de D | 112 | 4 |
| Ambos campos y ultimo factor | 268 | 0 |

Un solo grupo contradictorio impide una funcion uniforme de esa clave para
todos los casos, dentro de este contrato. Cada contradiccion conserva dos
testigos concretos y sus limites racionales. Las claves mas detalladas sin
contradiccion no son controles validados: particionan muchos casos en grupos
pequenos y no garantizan nada para argumentos nuevos, empates o hardware.
No se construye ni integra una tabla de correcciones a partir de ellas.

Por ejemplo, con la misma clave N_bajo=6, D_bajo=3, los argumentos
3FFAB5D69BAC77EC3984 y 3FF5DBB958D84A513DC5 necesitan intervalos disjuntos.
La separacion es aproximadamente 0.6897 unidades u. Para el segundo, delta
deberia estar entre -25.87591 y -2.79282; las fracciones exactas estan en el
recibo. El resultado no se puede corregir universalmente consultando solo
esos campos. Tampoco prueba que el error nazca en el ultimo paso: N y D
podrian llegar distintos por controles anteriores aun sin resolver.

## Verificacion y limites

La herramienta tools/check_f2xm1_final_field_cells.py verifica 3.080 condiciones
racionales de celdas y 112.640 condiciones de proyeccion: 115.720 en total.
Comprueba las fuentes congeladas de la captura y reproduce los 440 resultados
predichos por el perfil anterior. evidence/f2xm1-final-field-cells.json incluye
huellas LF de 14 fuentes, la entrada, 128 puntuaciones, 21 diagnosticos y los
certificados de interseccion. `passed` indica integridad del estudio, no
aprobacion numerica del 8087.

Se excluyen estas familias con D fijado y el N propio ya reconstruido; quedan
fuera cambios conjuntos N/D, otras reducciones, semilla interna diferente o
estado adicional entre pasos. El siguiente foco es como se conserva ese
estado al pasar de un factor al siguiente. No se atribuye al silicio una
regla deducida solo de estos resultados software.

La campana acumulativa CFB3D7025E502433 ya contiene los 440 argumentos. Sus
seis archivos actuales se vuelven a verificar, sin cambios. La falta de ocho
carpetas historicas anotada en la fase anterior permanece sin cambios y no se
certifican como presentes.
