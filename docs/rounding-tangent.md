# Redondeo 64+GRS y admision parcial de FPTAN

La [integracion posterior opt-in](fptan-instruction-experimental.md) conserva
la cobertura ordinaria y agrega el dominio numerico experimental y P. Los
recibos y contratos anteriores mantienen su alcance historico.

Intel julio de 1980, S-17/S-18, define 64 bits y tres bits adicionales:
guard, round y sticky. Sticky resume todos los bits restantes mediante OR;
no es una cifra adicional de precision. PC selecciona 24, 53 o 64 bits;
01 esta reservado. La tabla S-19, S-53, declara I/P para FPTAN y advierte que
no comprueba los operandos. No autoriza aplicar las excepciones D/U ni la
reduccion de dominio de una FPU posterior.

El redondeador comun ya existente se comprueba ahora con un oraculo de
fracciones exactas. Para cada GRS con sticky=1 se contrastan cuatro colas
distintas, incluida una contribucion a 512 posiciones: todas deben dar el
mismo resultado, acarreo, inexactitud y direccion de redondeo. Se cubren los tres PC,
todos los RC/signos, empates pares/impares, extremos de significando y todos
los bits de descarte. Dos contraejemplos explicitos detectan el doble redondeo
incorrecto a 64 bits y luego a 24/53. PC reservado solo cualifica `unsupported`; sus otros
outputs no son resultados arquitectonicos. Esto valida el contrato del
redondeador, no donde el chip conserva, descarta o redondea bits durante CORDIC.
Su salida `inexact` tampoco determina por si sola el flag P de FPTAN.

## Secuenciador

`D9 F2` admite exclusivamente estas respuestas de pila:

| Condicion | IM | Respuesta |
| --- | --- | --- |
| Fuente vacia o destino de push ocupado | 0 | I anterior, sin escribir RAM, tags ni TOP |
| Destino ocupado, cualquier etiqueta de fuente | 1 | I; push de indefinido; anterior ST(0), incluso vacio, conservado como ST(1) |
| Fuente vacia con destino libre | 1 | Fuera de cobertura: par original pendiente |
| Pila sin falta | cualquiera | Calculo numerico pendiente; diagnostico fuera de cobertura |

La respuesta enmascarada sigue S-79: sustituye el destino por indefinido.
La distincion entre conservar ST(1) en el 8087 y sustituir ambos resultados
en el 387 tambien figura expresamente en la hoja Intel 80C187, diferencia 17.
Esta ultima se consulto como texto indexado de fabricante, no como ejecucion
de un procesador posterior. I precede al calculo y no agrega P, D ni U.
Los casos fuera de cobertura no publican flags, punteros ni resultados nuevos.

Se reutilizan la escritura de cinco palabras y la publicacion de metadata del
secuenciador. Los tests recorren todos los TOP, PC/RC/IM/IEM, tags de fuente
vacio/normal/cero/especial, pausa, respuesta retenida, consulta/cambio RC desde
CU durante escritura y FNINIT despues de una escritura parcial. Verifican
los ocho payloads, no solo los tags. I sin mascara conserva el estado y queda
pendiente; IEM inhibe la salida de interrupcion, no la excepcion.

## Evidencia y preguntas abiertas

El [analisis del chip de Ken Shirriff](https://www.righto.com/2026/09/8087-tangent-cordic.html)
describe escalas implicitas variables, tres caminos segun el exponente y una
pareja inicial proporcional a `(3-r*r,3*r)`, sin division. Se ha leido el
articulo completo, incluido su listado comentado. Posteriormente se consultaron
en RAM la documentacion y el desensamblado publicado de Granite, con revision,
autoria, licencia y hash registrados en `sources.json`. No se conservaron ni
distribuyeron palabras de ROM, listados ni traducciones de microprogramas.
No se declara un proceso clean-room sin exposicion. La salida comun de
overflow de FPTAN/FXTRACT apoya conservar el antiguo ST0 incluso si esta vacio;
la entrada vacia con destino libre sigue sin cualificar. Esa exposicion queda registrada.
Es una referencia de ingenieria inversa, no un ensayo fisico de nuestro PCS86.

Su interpretacion de la frontera -64 requiere contraste: la condicion impresa
para los bits altos del desplazamiento y su anotacion en lenguaje natural no
parecen concordar. No se habilita una supuesta copia exacta de angulos pequenos
basada solo en esa interpretacion. Tambien faltan la semantica completa de GRS
en cada transferencia, el redondeo del cuadrado, la escala de la pareja final
y la influencia efectiva de PC/RC. El esquema publicado recorre 0..15, desde
atan(1); dentro del dominio theta<pi/4 no se toma el indice cero. El nuevo
controlador experimental respeta esos indices y sus escalas, con constantes
matematicas calculadas por intervalos y un perfil de palabras enteras explicitamente
distinto de GRS. El prototipo Q128 anterior conserva 1..16 como perfil separado.
Esto aclara los indices publicados, sin comparar bits de ROM ni cualificar
los controles de redondeo. Vease `cordic-reduction.md`.
El perfil Q128 previo permanece experimental
y desconectado; no se ha sustituido por una simulacion de 67 bits de precision.

El [desplazador GRS serial](grs-transfers.md) implementa transferencias
matematicamente cualificadas de palabras con cola OR y se verifica enlazado
con el empaquetador. La izquierda de una cola incierta se rechaza cuando no
puede entregar una palabra exacta; no se interpreta sticky como bit literal.
Esto no decide los controles originales ni modifica la cobertura del secuenciador.

P87ALL incorpora las fronteras -64/-63/-17/-16, ambos extremos de significando,
PC/RC, P sin mascara y faltas de pila. Son observaciones pendientes, sin
respuestas numericas supuestas. Se preserva toda la campana previa.

No hay aun FPTAN numerico, tiempos originales ni resultado en placa. Recursos
y coste se siguen en `sidi-resources.md`, exclusivamente para el 8087.

Continuacion: [camino CORDIC con temporales de 64 bits](temporary64-tangent.md).
La nueva transferencia es solo de datos/tags bajo RC explicito; ni la unicidad
del dato ni los flags de un extremo determinan P de FPTAN. El camino integrado
continua experimental hasta cualificar controles originales y excepciones.
