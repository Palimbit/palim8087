# FPREM: resto exacto y estado anterior

2026-11-17: [captured preparation follow-up](remainder-preparation.md) preserves numerical domains/flags and adds two enabled internal service edges; virtual-port MiSTer fits pass48/50 MHz. This does not qualify original instruction clocks or hardware.

Actualizacion: [dividendo desnormal canonico y continuacion D/U](remainder-denormal.md)
documenta la composición inicial. La [regla actual de D con divisor normal](remainder-denormal-normal-20261214.md)
distingue la copia del exponente de trabajo y la salida U/P en exponente de divisor 1.

`D9 F8` dispone de un nucleo de reduccion completa para ST0 normal finito,
unnormal no nulo (incluido por debajo del minimo normal), o cero verdadero, y ST1 normal finito
no nulo. Conserva ST1 y TOP. Cuando ST0 es
menor en magnitud, devuelve el mismo valor en el formato seleccionado
según el exponente codificado y la respuesta U descrita abajo. En los demás
casos admite diferencias
de exponente de 0 a 63. Divide magnitudes mediante restas y desplazamientos,
retiene el cociente entero y normaliza el resto exacto; los patrones de CC
no cualificados que se describen abajo quedan excluidos.

El resto tiene el signo de ST0, incluido cero negativo. La resta entera y la
reducción general mantienen precisión completa. Si el resto exacto cae
por debajo del mínimo normal, la política documental conserva el
denormal exacto o ajusta en +24576 el exponente normalizado sin máscara.
La ruta gradual para el dividendo diminuto no normalizado aplica PC/RC
y señala P si descarta bits, según la evidencia indicada abajo.

La [reduccion parcial de63 bits](remainder-partial.md) ya esta integrada para
la diferencia >=64, con devolucion acotada y reejecucion software. Es un perfil
inferido/corroborado por E8087 historico, no cualificado en chip ni en ciclos
originales. Conserva el camino completo anterior y solo C2 se considera conocido
en una respuesta parcial, preservando ademas los CC brutos seleccionados.
Las [salidas crudas de FPREM](remainder-raw-tiny-20261214.md) admiten el
dividendo no normalizado con divisor infinito y el pseudocero con divisor
normal. La [extensión de las rutas diminutas](remainder-finite-tiny-20261214.md)
admite también D canónica con infinito. Quedan etiquetas inconsistentes
y empates NaN de igual magnitud y signo opuesto. El codigo 1 es
fuera de cobertura del laboratorio, no una #UD del 8087.

## Dividendo unnormal no nulo

S-70, tabla S-25, describe la normalización del resto. Con J=0, exponente
entre 1 y 32766 y etiqueta válida, el retorno rápido conserva la palabra de
ST(0) si el exponente codificado queda por debajo del divisor normal. El
divisor infinito también conserva la palabra de un no normalizado.
Cuando se entra en el cálculo, la reducción de operandos normalizables
sigue utilizando el valor de trabajo normalizado.

El [caso diminuto con divisor normal](remainder-finite-tiny-20261214.md)
tiene cociente cero. Tras la comparación de exponentes codificados se
selecciona la copia o la respuesta gradual y el ajuste U sin máscara.
La salida gradual usa unidades denormales exactas para decidir el
redondeo PC/RC. Un cálculo iniciado por un dividendo normalizable también
puede acabar en un resto subnormal. Ese cálculo mantiene la política de
reducción general. Quedan por medir los relojes originales.

Las pruebas recorren las 63 cantidades posibles de ceros iniciales no nulos,
exponentes, signos, modulos y mascaras U. El oraculo usa el valor racional y una
codificacion normal exacta, independientemente del contador de ceros del RTL.

## Valores especiales y excepciones previas

Se implementan I para pila vacia, divisor cero, divisor unnormal/denormal y
dividendo infinito. La respuesta enmascarada es real indefinite, salvo NAN:
cualquier NAN produce I y se propaga el de mayor magnitud ignorando signo.
Con I sin mascara no se modifican payloads, etiquetas ni TOP. No se inspecciona
el payload retenido de un registro vacio. Un modulo infinito con dividendo
normal finito o cero devuelve el dividendo con su signo y trata el cociente
como cero. TOP y ST1 siempre se conservan.

D enmascarada devuelve el exponente de trabajo 1 con divisor infinito
o divisor normal de exponente codificado mayor que 1. Con divisor normal
de exponente 1 se selecciona la respuesta U/P según el control guardado.
La deteccion D sin mascara conserva la prioridad previa elegida para la
aritmetica basica, despues de pila vacia y antes de NAN/I. No publica resultado.
La prioridad D frente a divisor invalido y los detalles de signos/CC todavia
necesitan confirmacion fisica. La [correccion C2 de S-79](nan-c2.md) publica
C2=0 conocido en I enmascarada por dividendo infinito o modulo denormal/unnormal;
los otros CC conservan su valor bruto sin calificar. En I sin mascara y las
otras causas I se conserva CC bruto sin calificar; no se atribuye significado
a bits que la excepcion no define. Las expectativas proceden de Intel S-19, S-69/S-70,
S-71/S-73 y S-79/S-81, no de un x87 posterior.

## Bits del cociente

S-34/S-98 de Intel agosto de 1981 describen la reduccion y C2. El texto indexado
de la hoja Intel **205835-007**, tablas 4a/4b, anade un detalle de historia:
se distribuyen Q1/Q0/Q2 entre C3/C1/C0; para cocientes pequenos algunos bits
se obtienen de C3/C1 anteriores. El modelo seleccionado queda asi:

| Magnitud del cociente entero | Nuevo C3 | C2 | Nuevo C1 | Nuevo C0 |
| --- | --- | --- | --- | --- |
| 0 o 1 | C1 anterior | 0 | Q0 | C3 anterior |
| 2 o 3 | Q1 | 0 | Q0 | C3 anterior |
| 4 o mas | Q1 | 0 | Q0 | Q2 |

Se propaga tambien la validez del bit previo; no se presenta como conocido un
bit que el laboratorio tenia sin calificar. La interpretacion de Q como
magnitud sigue la division no signada del nucleo y se marca **inferida para
operandos con signos opuestos**, pendiente del chip. No se usa el comportamiento
del x87 anfitrion como prueba. La consulta inicial fue de texto indexado. El2026-11-06 se verificaron
visualmente las tablas4a/4b de205835-007, pagina3-99, mediante render local
del original registrado. La revision fisica del8087 del PCS86 sigue desconocida.

Intel 80387 PRM de 1987, C-5, advierte de CC incorrectos en el 8087/80287
para cocientes 64^N+1 o 64^N+2, N>=1, sin especificar el valor incorrecto.
Esta incertidumbre no se resuelve usando los bits matematicamente correctos.
El nucleo detecta esos cocientes dentro de su rango de 64 bits y devuelve
fuera de cobertura sin modificar operandos, etiquetas, CC ni banderas. Es
una exclusion explicita del modelo, no una excepcion historica del chip.
Se preparan observaciones fisicas para 65, 66, 4097 y 4098 con signos/CC previos.
La tabla anterior se aplica solo fuera de esos patrones excluidos.

Los valores CC seleccionados se publican incluso cuando un bit heredado no
esta calificado: la mascara de conocimiento no puede impedir una escritura
real. El campo interno `neu_condition_unknown_mask` conserva esa distincion.
Las secuencias FXAM/comparacion/FPREM comprueban tambien que una comparacion
conserva la validez anterior de C2/C1 conforme al contrato de 1981.

## Verificacion y enlace

El oraculo usa fracciones exactas y el cociente truncado para reconstruir
ST0 - cociente * ST1. La politica de CC es un modelo de especificacion aparte,
no una observacion fisica. Las pruebas recorren patrones previos de CC y su
validez, signos, limites de 63/64 exponentes, resultados exactos/subnormales,
mascaras U y clases fuera de cobertura. Comprueban pausas, operandos capturados,
contrapresion, consumo de respuesta estando pausado e inicializacion.
El conjunto incluye la matriz de valores especiales, I/D con y sin mascara y
los patrones de cociente excluidos. Los CC de entrada de estas pruebas se
inyectan en la interfaz de estado; FLDENV real tambien tiene su propia bateria
integrada desde la etapa de contexto.

La composicion captura ambos registros, etiquetas, mascaras y estado anterior.
Tras el calculo publica exclusivamente ST0 y los CC calificados. CU puede
consultar o modificar RC durante el trabajo; FNINIT cancela lecturas, calculo
y escrituras parciales. Estas son reglas de laboratorio, no una validacion del
protocolo de bus ni del calendario original. Reproducir con
`tools/check_remainder.py` y `tools/check_lint.py`.

La bateria DOS se amplia con CC previos cargados por FLDENV antes de FPREM,
cocientes pequenos, signos, underflow y limites de reduccion parcial. Los TXT
futuros permitiran decidir estas politicas sin preparar el PCS86 por separado.
El rango documental S-53 de 15-190 relojes, tipico 125, no se implementa como
retardo fijo. No hay nueva medida de area, velocidad FPGA ni ejecucion fisica.

Revision2026-11-06: tabla4a/4b de205835-007,3-99, ya comprobada visualmente.
La tabla1981/S98 enumera bits de cociente tambien en parcial; la hoja1989
califica solo C2. El perfil conserva los bits brutos y usa conocimiento
conservador. E8087 no reproduce toda la historia de CC pequenos ni todos los
resultados diminutos de la politica exacta64 seleccionada: diferencias registradas,
no sustitucion por el x87 anfitrion. Vease remainder-partial.md.
