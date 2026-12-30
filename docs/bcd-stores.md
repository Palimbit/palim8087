# FBSTP en la configuración ordinaria

El perfil opcional de [FBSTP fraccionario](fbstp-fractional.md) amplía el dominio normal y documenta el tramo que queda por contrastar.

`DF /6` en memoria acepta un cero verdadero con su etiqueta cero, incluido
el signo negativo, o un normal finito entero cuyo valor absoluto no exceda
999999999999999999. Produce 18 digitos BCD y el signo, sin P, sin reducir
precision por PC y sin depender de RC. Los siete bits restantes del byte de
signo se escriben cero, como especifica la tabla S-29 del escaneo de julio de
1980 ahora comprobada visualmente. Esto corrige su anterior clasificacion como
no cualificados en el analizador; los datos originales siempre se conservan.

El conversor original del proyecto usa 60 pasos de desplazamiento/ajuste
decimal, con 18 nibbles. Estos son pasos internos habilitados, no los relojes
originales. El contador publicado excluye aceptacion y espera del consumidor.
El oraculo independiente usa fracciones exactas y divisiones por diez, sin
FPU anfitriona. Las pausas, el cambio de entradas y la retencion de salida no
alteran una conversion aceptada; INIT la cancela.

La propuesta de escritura contiene diez bytes. Solo su aceptacion completa
por el consumidor permite publicar el pop. Una excepcion I sin mascara por
fuente vacia, NAN/infinito/denormal etiquetado especial, unnormal finito etiquetado valido
o normal fuera del rango decimal conserva memoria y pila. No se interpreta
el contenido retenido de un registro vacio.

Con I enmascarada se ofrece el indefinido BCD y se publica I/pop tras aceptar
los diez bytes. S-76 fija los bits 79:64 a uno y declara 63:0 indefinidos.
El proyecto escoge estos ultimos a cero: `FFFF0000000000000000`. Es una imagen
permitida, no una afirmacion sobre los bits no definidos de un chip concreto.
S-80 incluye los denormales de entrada entre las causas de I para FBSTP;
no se inventa D para esta conversion ni se cambia segun DM.

Las fracciones y las etiquetas inconsistentes siguen fuera de cobertura:
finalizacion interna 1 sin escritura, pop ni banderas inventadas. No representa una
excepcion de instruccion invalida del 8087. El conversor recibe ahora IM junto
a OM/UM; la propuesta de I sin mascara contiene datos cero sin destino valido,
y el secuenciador la suprime antes de ofrecer memoria.

Intel 1981, S-31, describe FBSTP y su pop; S-14 describe los 18 digitos/signo;
S-45 enumera solo I; S-70 prescribe I al convertir unnormal a decimal; S-111
y S-114 identifican la codificacion. La consulta es la transcripcion de una
publicacion del fabricante:
[Intel iAPX 86/88 User's Manual](https://manuals.plus/m/4f47d7ff57d4906deb323c86d1672e0670c9e45e7570680c5282bcc4fba27c90).
El dominio entero evita depender del ajuste fraccionario corregido en Intel
iRMX 273472-001, 6.5: el ejemplo 11,5 -> 11 impide adoptar el redondeo de
una FPU posterior. El complemento original de julio de 1980, tablas S-25/S-29
y S-80, se ha leido en memoria y renderizado con PDFium para comprobar sus
campos; el PDF no se guarda ni se redistribuye. Identificacion y SHA-256 en
`sources.json`. El analizador v2 compara todos los bits del BCD ordinario y
solo el prefijo definido del indefinido, reteniendo siempre la salida bruta.

La campana P87ALL ya conserva los casos P87BCD de enteros, signos, limites,
fracciones y clases especiales. No hay resultados del PCS86, cualificacion
en placa ni calendario original. FBSTP completo y las trascendentes siguen
pendientes para la candidata.

## Fronteras fraccionarias observadas en E8087

Se compararon 2104 entradas bajo los cuatro RC. En la cuadrícula probada,
el resultado es independiente de RC y se observa 11,5 → 11, coherente con
la nota 6.5 de Intel iRMX 273472-001. La referencia devuelve I cuando el
redondeo desborda los 18 dígitos. [Intel iRMX II 386 Release Notes, 273472-001](https://www.bitsavers.org/pdf/intel/iRMX/iRMX_II/).

Se localizaron 48 fronteras de dos valores extendidos adyacentes para
ambos signos. Para un modelo `floor(|x|+b)`, el valor inferior observado
impone `b < n+1−x_inferior` y el superior impone
`b ≥ n+1−x_superior`. La intersección exige a la vez
`b ≥ 1/2` y `b < 576457999841100105/1152921504606846976`, una cota
menor que 1/2. La [reconstrucción posterior](fbstp-fractional.md)
explica las 48 fronteras con una cuadrícula binaria fija y un corte
en el primer paso decimal. Quedan los semienteros altos y el
contraste físico.
[Paquete de 48 fronteras](../evidence/fbstp-fractional-bias.json).
