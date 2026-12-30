# F2XM1: alcance del estado conservado entre factores

Las 21 discrepancias siguen abiertas. Esta fase localiza limites de las
hipotesis de transporte de campos bajos; no integra un nuevo perfil ni cambia
RTL, ISA o tiempos. Usa exclusivamente las 440 observaciones software previas.

## Que estado se permite cambiar

Se mantienen el reductor propio, el N inicial RNE64, el D de producto corto y
la recurrencia floor68. Despues de un factor se conserva la parte superior
del resultado y se permiten todos los valores de sus k bits inferiores, con
k entre 0 y 4. Tambien se estudian los subconjuntos que solo borran unos o
solo insertan unos. Son coordenadas normalizadas propias, sin identificar
estos cuatro bits con el GRS fisico del 8087.

La enumeracion propaga conjuntos exactos de estados, no solo minimos y maximos.
Admite elecciones distintas en cada paso, incluso dependientes de toda la
historia. Por tanto una exclusion cubre cualquier control determinista limitado
a esos campos y fronteras, con la aritmetica y D fijados. Un resultado alcanzable
solo significa que alguna secuencia de elecciones lo permite; no que exista
una regla comun, original o valida para argumentos nuevos.

Se distinguen cuatro alcances. La salida de un paso intermedio puede cambiar
la fraccion superior en el paso siguiente mediante un acarreo aritmetico normal;
ese efecto se incluye. No se permite escribir arbitrariamente esa fraccion.

| Fronteras con cuatro bits libres | Observaciones alcanzables / 440 | Discrepancias alcanzables / 21 |
| --- | ---: | ---: |
| Solo entre factores sucesivos | 428 | 9 |
| Entrada y entre factores; salida final fija | 431 | 12 |
| Todas las salidas de factores; entrada fija | 439 | 20 |
| Entrada y todas las salidas | 440 | 21 |

La ultima fila NO es una solucion de las 21: permite escoger campos diferentes
por paso y argumento, sin regla que los produzca. No se genera una tabla de
correcciones. La libertad inicial tampoco impone la celda de la llamada externa
a F2XM1 sobre el residuo; la equivalencia con la semilla interna sigue pendiente.

## Siete testigos no tienen un paso intermedio

Con las decisiones del reductor propio, siete errores tienen un solo factor:

| Argumento | Factor |
| --- | ---: |
| 3FF0B8A9828017257231 | 16 |
| 3FF180E4565BBBA5D0F8 | 15 |
| 3FF1B8A8C9D8BE9AE998 | 14 |
| 3FF1D09F8AE8F6F13CA8 | 14 |
| 3FF5B89329BA1FA2A101 | 10 |
| 3FF7B84E236BD563BA5C | 8 |
| 3FFDA4D3C25E68DC57F3 | 2 |

Una modificacion exclusivamente entre factores sucesivos no puede afectarlos.
Esto es una propiedad del camino supuesto, no una observacion del bucle nativo.
De los otros catorce errores, cinco tambien quedan fuera de alcance incluso
con los cuatro bits libres entre pasos: doce exclusiones en total.

## Un testigo obliga a revisar tambien la entrada

El argumento 3FF1B8A8C9D8BE9AE98F toma factores 15 y 16 en el reductor.
Con entrada fija y cuatro bits arbitrarios tras cada factor, todos los estados
finales dan como maximo 3FF0FFFFFFFFFFFFFFF8. E8087 devuelve
3FF0FFFFFFFFFFFFFFF9. No basta una regla de memoria confinada a esos campos
despues de los factores, aunque se permita modificar tambien la salida final.

Permitir un campo inicial no nulo deja de excluirlo: cualquiera de los valores
1..15 admite alguna continuacion libre. El residuo exacto del reductor propio
esta dos unidades N68 por encima del N inicial RNE64. Conservar esas dos unidades
y permitir campos posteriores libres tambien deja de excluirlo. Sin esos campos
posteriores libres, usar directamente el residuo exacto sigue dando el resultado
anterior terminado en F8. No se valida asi el simple cambio N=residuo exacto,
ya investigado en familias anteriores, ni una secuencia fisica de controles.

Esta exclusion depende de D, recurrencia y factores fijados. Cambiar D, la
operacion de un paso, la semilla o la reduccion puede alterarla; no se atribuye
el fallo del chip a una transferencia concreta. El siguiente estudio debe
tratar conjuntamente la preparacion/retorno de la semilla y la transferencia
final, usando este testigo y los siete de factor aislado.

## Sentido de error y comprobaciones

El perfil esta por encima del software en 17 errores y por debajo en cuatro.
Para D positivo fijo, la suma del paso, floor68 y el empaquetado son monotonos.
Solo insertar unos nunca baja el resultado por debajo del perfil inicial;
solo borrar unos nunca lo sube. Ninguna de las dos familias puede resolver
todos los errores, aunque se permita actuar en entrada y todas las salidas.

tools/check_f2xm1_interfactor_state.py recorre 60 familias y 498.262 evaluaciones
de transicion; el mayor conjunto conserva 32 estados. Las 1.702 igualdades
de paso contra Fraction, 52.762 proyecciones racionales, 17.600 comprobaciones
de monotonia y 21.120 de anidado contrastan la implementacion. El recibo
evidence/f2xm1-interfactor-state.json conserva huellas LF de 12 fuentes,
la captura de entrada, listas de exclusiones, tamanos de conjuntos y los
diagnosticos de los 21 casos. `passed` expresa integridad del estudio.

No hay nuevas consultas E8087, fuentes externas, medidas de chip o sintesis.
La campana CFB3D7025E502433 ya cubre todos estos argumentos en PC3/RC0;
se vuelven a verificar sus seis archivos actuales sin generar otra entrega.
La disponibilidad historica de entregas queda como se registro anteriormente.
