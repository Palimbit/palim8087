# Pendientes para una candidata fiel

## FSCALE — 2026-12-14

La [ruta con desnormal canónico](scale-denormal-finite-20261214.md) conserva
los bits del significando con D enmascarada cuando el exponente de trabajo
queda dentro de rango. D sin máscara se retira como excepción previa en las
parejas acotadas. Se validó en E8087, secuenciador y pines. La
[salida de rango](scale-denormal-range-20261214.md) añade U gradual, O
enmascarada y O/U sin máscara. La [palabra extrema de exponente](scale-exponent-word-20261214.md)
cubre también los ajustes brutos de U para ST(0) desnormal canónico. El
[extremo con operandos normales](scale-normal-extreme-20261214.md) se
integra con U y O sin máscara. La [ruta U enmascarada con entrada normal](scale-masked-normal-20261214.md)
cubre PC24/53/64, la etiqueta con J=1 y C1 bajo opción. Quedan el
contraste físico y las parejas especiales fuera de las guardas. FPREM ya
integra las [salidas crudas y el subdesbordamiento de dividendos diminutos](remainder-finite-tiny-20261214.md),
además de [D canónica con divisor normal](remainder-denormal-normal-20261214.md)
y con infinito.

## Actualización FPATAN — 2026-12-09

El [cierre de FPATAN](fpatan-completion.md) integra todas las rutas del dominio normal documentado de Intel, signos, U PC24/53 y C1 PC64, Y cero y formatos crudos con guardas contrastadas. FPATAN general y U reducida no son trabajo RTL pendiente en dicho dominio. Quedan la campaña física del chip, calendario nativo y los formatos declarados indefinidos, que se mantienen como diagnóstico.


FPATAN reducido amplía PC24/53 d≥64 y PC24 d=33–63 con cocientes
normales inexactos, incluyendo P y C1. La [opción PC64 d=33](fpatan-pc64-gap33.md) cubre el límite no diádico B>=A mediante los GRS del divisor. La [ampliación sub33](fpatan-sub33.md) añade PC24 d=24–32 y PC64 d=32 B<A. La [tabla PC64](fpatan-pc64-table.md) admite d=32 B>=A y d=31 B<A; [d=31 B>=A](fpatan-pc64-gap31.md) también queda admitido. Todas las opciones mantienen el perfil ordinario. El [productor común PC64](fpatan-pc64-general-rtl.md) admite d=16–30 y d15 B<A y puede sustituir las tablas d31/d32. El [cierre posterior](fpatan-completion.md) cubre el dominio normal documentado, signos y U de las tres precisiones; quedan el contraste físico y los resultados oficialmente indefinidos.
[División corta](fpatan-reduced-short.md) · [PC24 medio y frontera](fpatan-pc24-gap33.md).

El productor experimental de FYL2X y FYL2XP1 pasa de ESC a pines
en PC24, PC53 y PC64 con desplazamientos normales de exponente
−78 a −16 y producto normal, con P enmascarada o desenmascarada.
La [ampliación de FYL2XP1](fyl2xp1-tiny-boundary.md) cubre además X con
exponentes de −16382 a −79 e Y normal, incluido subdesbordamiento
con ambos valores de UM. Pasan 8.160 casos por perfil C1 y 2.736
escenarios de pines. La [extensión de ambos logaritmos](log-offset-boundary.md)
admite también la transición a subnormal y el exponente ajustado de U
sin máscara para los desplazamientos de −78 a −16. Suma 4.618 casos
por perfil C1 y 5.328 escenarios de pines. La opción queda desactivada
por defecto.
Las pruebas ejercitan los cuatro redondeos, las fronteras alrededor
de 1 y el efecto de WAIT, IEM y FNCLEX tras P.
La [reducción por factores](log-factor-reduction.md) cubre los exponentes
−15 a −3 para ambos desplazamientos con Y normal. Pasan 6.273 vectores
por C1 y 3.648 escenarios de pines. Los [límites del exponente −2](log-factor-edge.md)
amplían ambos desplazamientos y completan el intervalo de X normal
documentado de FYL2XP1 con Y normal. Pasan 7.329 vectores por C1 y
2.992 escenarios de pines en esa fase. La [normalización de FYL2X](fyl2x-normalization.md)
reconstruye el exponente general con Y normal hasta una cota que
evita el desbordamiento. La ruta posterior admite todo el rango de Y
normal y reproduce el desbordamiento con y sin máscara en simulación.
El dominio normal documentado de ambos logaritmos está cubierto bajo
opción. Los formatos fuera de dominio quedan como diagnóstico. Faltan
el contraste físico y el calendario. La fase de FPTAN añade una
regresión de fronteras sobre el par X/Y y la retirada del secuenciador.
[Desbordamiento de FYL2X](fyl2x-overflow.md) ·
[Logaritmos y fronteras de FPTAN](transcendental-boundaries-20261213.md).
[Alcance y validación](transcendental-boundaries-20261119.md#excepción-de-precisión-y-wait-en-ambos-logaritmos).

El [exponente mínimo de F2XM1](f2xm1-minimum-exponent.md) ya admite
el resultado normal y U sin máscara con exponente ajustado en las tres
precisiones. La ruta experimental admite además U enmascarada con
RC0, RC1, RC2 y RC3 en las tres precisiones. La palabra debe quedar
determinada incluso si se redondea antes y después del desplazamiento.
En PC64 se admiten también palabras impares al más cercano y se publica
C1 cuando el incremento queda determinado. El perfil PC53 general reproduce E8087 bajo opción experimental, con captura física pendiente. La [cota superior del subdesbordamiento](f2xm1-endpoint-20261213.md) amplía las palabras y C1 determinados en las tres precisiones. Los casos que separan los dos divisores candidatos quedan para el chip original.

La [versión experimental de FBSTP fraccionario](fbstp-fractional.md)
ya pasa de ESC a memoria con I enmascarada o sin máscara y pop tras
el último acuse. Los [semienteros de cociente exacto](fbstp-midpoint-exact-20261213.md)
quedan admitidos en los exponentes 52–59. Siguen en diagnóstico los
restos no nulos del primer 1/32 de cada celda del cociente. Quedan por
explicar sus desacuerdos y contrastar el chip. [Estado global actualizado](global-status.md).

Los objetivos externos de 8 y 10 MHz modelan la interfaz CPU/8087.
El ajuste de 48 y 50 MHz internos mide el servicio propio del
coprocesador en MiSTer. El calendario por instrucción, los tiempos
eléctricos y la relación entre los relojes de la máquina original
requieren contraste físico. La lista vigente se abre en el
[informe de estado global](global-status.md).

## Refit obligatorio de la versión final

El ajuste se repetirá al cerrar el coprocesador. Se reservará la versión
final exacta y se verificará de nuevo el 8087 aislado (ALM, registros,
RAM, setup/hold) con las opciones finales. En el destino MiSTer se
repetirá asimismo el ajuste completo de cada consumidor que se entregue,
con sus restricciones y las cuatro esquinas. Mantener separados 8/10 MHz
externos y 48/50 MHz de servicio; no afirmar el calendario original a
partir del fit. No se destina el 8087 a SiDi. El perfil C1 nuevo no
sustituye este control final. El PC1512 R3 con C1 y 8086 compacto supera
el fit intermedio y la campaña física R3B de 308 casos (30 C1
corregidos, sin regresión). Semilla 10, margen positivo pero estrecho.
Al cerrar el 8087 se compararán CPU ordinaria y compacta con idéntica
revisión del 8087, restricciones, configuración y semillas. No inferir
ahorro global de una cifra por jerarquía ni sacrificar margen temporal
por ocupación.

## Historial de validaciones

El 18 de noviembre se midió la habilitación local de la aritmética a 48 MHz con +2,777 ns y 9325 ALM y 50 MHz con +1,744 ns y 9326 ALM. Se conserva la cadencia del proyecto en las pruebas de los perfiles externos de 8 y 10 MHz. Los tiempos originales y la placa siguen pendientes. [Control del decodificador y medidas de MiSTer](decoder-control-timing.md).

Segunda fase2026-11-17: [preparacion FPREM](remainder-preparation.md), misma
fuente a48 MHz internos **9391 ALM/+2.014 ns** y a50 MHz **9420 ALM/+1.173 ns**;
5440 registros y dos M10K. Ambos modelos internos de setup/hold pasan. Perfiles
externos8/10 MHz sinteticos comprobados; falta calendario nativo, I/O/placa e ISA
restante. No se declara candidata fiel completa. La ruta ajustada pasa ahora por
control/seleccion desde command_modrm hacia registros del bloque aritmetico.


Primera fase2026-11-17: destino **MiSTer FPGA** (Cyclone V5CSEBA6U23I7).
[Preparacion registrada de operandos](operand-preparation.md): **9394 ALM,
5180 registros, dos M10K**, slow setup **+0.493 ns a48 MHz internos**;
los dos modelos internos medidos superan setup/hold. Objetivos externos8/10 MHz;
calendarios originales, interfaz electrica y placa siguen pendientes. No hay
ISA completa ni candidata fiel cualificada. Las cifras Cyclone IV siguientes
son historia del6 de noviembre, no medida del destino MiSTer.


El ajuste histórico de Cyclone IV del [8087 aislado](current-resources.md)
ocupó 20.580 LE, 4.823 registros y dos M9K. Su margen de setup a 48 MHz
internos fue −9,636 ns.
Ya esta preparado el [analizador de capturas DOS](numeric-campaign-analysis.md);
la campana43743/98 se conserva y no se ha ejecutado en hardware.

[Suma/resta exacta con dominante unnormal](unnormal-dominant-exact.md)
ya integrada para PC24/53/64, registro y memoria; inexactos/tiny/empates
conservan sus limites. La campaña de esa etapa contenía 43.743 filas en 98 módulos.

El [dividendo desnormal canonico de FPREM](remainder-denormal.md) ya completa
las cadenas parcial -> diminuto -> D+U:252 cadenas y11544 instrucciones.
La respuesta combina S69/S70/S81; contradicciones E8087 retenidas y contraste
fisico pendiente. Campana anterior F5A10CC33C49FBD0 conservada como historia.

El [perfil parcial63 de FPREM](remainder-partial.md) ya permite bucles completos
sobre resultados normales/cero:96 cadenas y3880 instrucciones enlazadas, ademas
de la validacion por pines. El paso y las fronteras originales siguen pendientes
de hardware; se conservan las diferencias del software Intel como evidencia.
La campana anterior F128711FF1673AC2 se conserva como evidencia historica.

La [combinacion desnormal/NaN de FSCALE](scale-denormal-nan.md) ya distingue
D previa, D enmascarada seguida de I y retorno del NaN exacto, sin adelantar
acuses. El orden D/I se infiere del analisis del chip; contraste fisico pendiente.
Las96 sondas D/NaN siguen incluidas en la campana acumulada.

Los [infinitos documentados de FSCALE](scale-infinity.md) ya cubren retorno con
signo, I previa/enmascarada y NaN/infinito, conservando ZERO/EMPTY y los acuses.

Los [NaN acotados de FSCALE y C2 de FPREM](nan-c2.md) ya distinguen
I previa de respuesta enmascarada: payload NaN intacto y C2 completo solo
en la fila original documentada. No cambia ningun acuse ni RTL del bus.

El [fallo EMPTY acotado de FSCALE](scale-empty.md) ya publica I e indefinido
con mascara, conservando ZERO primero, ST1 y TOP; SPECIAL/EMPTY permanece
pendiente. La campana DOS acumulada agrega1344 observaciones sin perder las anteriores.

La [copia exacta unnormal/cero a PC24/53](unnormal-exact-pc.md) ya conserva
la codificacion dominante cuando la cola PC es nula y el valor esta en rango
normal. Los casos inexactos y diminutos conservan su limite.

La [campana numerica desde pines](pin-numeric-special.md) comprueba960 casos
en ocho configuraciones continuas8086/8088, con primera palabra CPU conservada,
resultado80, flags y punteros finales. Es simulacion propia; no cierra los
casos aritmeticos todavia excluidos ni sustituye el contraste original.

La [matriz de reloj continuo y fases](pin-service-ratios.md) prueba212
configuraciones,28 de ellas sin esperas con cadencia cualificada, y reduce
dos fronteras FRSTOR de6/7 a4 en fases cortas,
manteniendo cabecera capturada completa, rechazo registrado y acuses.
Todavia no cualifica reloj original, calendario numerico ni timing de FPGA.

Los [casos unnormal con infinito/cero](unnormal-special.md) amplian resultados
especiales e I/Z previas, conservando D de memoria en respuestas exitosas.
No cierran pseudo-ceros ni aritmetica general de significancia reducida.

La [copia aritmetica PC64 de unnormal con cero](unnormal-zero.md) ya amplia
sumas/restas exactas dentro del rango matematico normal, sin normalizar el
resultado ni alterar acuses. No cierra el unnormal dominante general.

La [cualificacion de FLDENV/FRSTOR](restore-controls.md) cubre29852 admisiones
de palabra, fronteras/fallos por bytes y928 recorridos de pines. El estado
previo se sustituye al terminar; estados activos/remascarados siguen abiertos.

La [cualificacion de FNSTENV y controles](fnstenv-controls.md) ya incluye todos
los pares flags/mascaras sin IR, fallos en cada byte y192 casos de pines.
Se conserva todo el RTL; IR pendiente y su WAIT posterior permanecen abiertos.

El [WAIT/BUSY CU de una palabra](cu-word-wait.md) ya esta integrado y probado
en248 casos, sin alterar acuses/snapshots. Este cierre funcional no cualifica
temporizacion nativa ni el solapamiento completo de controles con NEU activa.

El [WAIT/cancelacion de contexto integrado](context-wait-and-cancel.md) corrige
BUSY/B durante contexto quieto y prueba168 casos adicionales sin adelantar
acuses. Flanco nativo FNINIT y limites de IR/restore siguen abiertos.

Seguimiento: [FNSAVE tras remascarar](remasked-pending-save.md) cierra el
rechazo del guardado completo de ese estado alcanzable, manteniendo INIT tras
el ultimo acuse. Restauracion de esa imagen y FNSTENV pendiente siguen acotados.

Resumen vigente: [estado global](global-status.md). La
[campana FNINIT/WAIT/RQGT](fninit-abort-investigation.md) ya prueba152 casos desde
bytes realmente prefijados en la cola. Corrige BUSY/B durante lectura de
operandos previa a NEU y conserva cola, acuses y IRQ pendiente hasta retirada.
El flanco nativo de aborto FNINIT y otras colisiones todavia no esta cualificado.
La correccion de [rafagas impares8086](odd-burst-packing.md) ya esta integrada
por defecto, manteniendo acuses y barrera de cabecera. La [preparacion T4](odd-t4-preparation.md)
ya mide4 CLK sin esperas, incluida la frontera FRSTOR impar. Faltan
cualificacion original y conciliacion FNDISI/BUSY.

Cambio de estrategia2026-11-02: priorizar integracion implementable mientras
F2XM1 sigue experimental. El [transporte palabra/bytes](memory-word-port.md)
ya esta conectado al [motor de contexto7/47](context-memory-transfer.md), con
base capturada, acuse por palabra completa y bloqueo de fallos hasta INIT.
Ya esta [conectado al secuenciador numerico](numeric-context-memory.md) para las
cuatro instrucciones soportadas, incluidos efectos posteriores, punteros y
recuperacion FNINIT. Los [ensambladores y el arbitro interno](operand-memory.md)
ya comparten el backend con operandos numericos/CU y confirman guardados tras
retirar sus efectos. El [seguimiento CPU por eventos](cpu-tracking.md) ya captura
ESC/direcciones y reutiliza la primera palabra leida por la CPU. El
[perfil digital de pines](pin-bus.md) implementa muestreo, RQ/GT0/1 y ciclos por
palabra. Las ondas propias ya muestran mitades partidas cada4 relojes y
devolucion normal1 reloj tras T4; entre palabras distintas143 intervalos de lectura/escritura quedan a4 mediante
preparacion en T4. La comprobacion completa de la cabecera capturada durante
T4 reduce la frontera FRSTOR de5 a4. La retirada logica HEADER conserva su
ruta posterior; validar datos capturados no constituye un acuse. La preparacion de escritura conserva
el indice pendiente y no anticipa errores locales, pop o INIT posterior al guardado. Los acuses siguen al
final de T4 y no se lee payload sin cabecera completamente validada. Son medidas de la tuberia propia, no tiempos
originales ya cualificados.
Faltan contraste CPU/chip independiente, adquisicion/devoluciones excepcionales,
deteccion host/reset, temporizacion electrica y tiempos de instrucciones.
No se ha completado la interfaz fisica ni reducido las21 discrepancias F2XM1.

La [adquisicion/devolucion RQGT](rqgt-timing.md) ya corrige relojes adicionales
en adquisicion, reenvio y recuperacion;80 casos comprueban fases y observacion
CPU inmediata, incluidos cancelacion y READY detenido. Se conserva el reloj
muerto de intercambio. La [marca de fin fisico tras rechazo](rejected-header-return.md)
ya reduce3 ->1 reloj tras T4 en las17 cabeceras por ancho, sin anticipar
acuses ni perder datos al pausar la retirada logica. Si no se valida a tiempo,
se conserva el cierre por sesion sin decision anticipada.
Es evidencia sintetica; faltan colisiones y contraste nativo independiente.

Los [acarreos bajos y sticky](f2xm1-low-carries.md) no cierran PC3/RC0: la
mejora parcial420/440 crea tres regresiones y se rechaza. Se documenta la
informacion perdida al sumar codigos sticky, sin identificar aun el estado
nativo adicional. Siguen21 errores del perfil actual, RTL/ISA inalterados.

El [estudio de ganancias por desplazamiento](f2xm1-shift-gain-cells.md)
excluye nueve dependencias sencillas y una separacion por paridad, conservando
semilla/D/reduccion propios. No identifica controles originales y siguen21
discrepancias PC3/RC0. Sin nueva seleccion de perfil ni cambios RTL/ISA.

Las [celdas afines aisladas](f2xm1-isolated-affine-cells.md) descartan una
correccion uniforme de ganancias con un certificado de cuatro argumentos.
Las calibraciones independientes por indice no cualifican controles originales
ni casos de varios factores. Siguen21 discrepancias PC3/RC0; RTL/ISA inalterados.

Las [envolventes de reduccion por precision](f2xm1-reduction-enclosures.md)
no explican todos los datos PC2 ni permitiendo cambios de factores. Se conservan
como diagnostico software sin cualificar y se vuelve al foco PC3/RC0:21
discrepancias pendientes. No hay nueva seleccion de perfil o cambio RTL/ISA.

El [contraste de residuos por PC/RC](f2xm1-residual-controls.md) confirma los
perfiles anteriores en sus dominios y excluye explicar diez datos PC2 solo
mediante una semilla no negativa con factores/aritmetica fijados. Reduccion,
escala, perdidas intermedias y peculiaridades software siguen por separar del
chip. Las21 discrepancias PC3/RC0 permanecen abiertas; no cambia RTL/ISA.

Las [capturas de controles PC/RC](f2xm1-control-witnesses.md) extienden las
observaciones software de los testigos: dependencia de PC y ausencia de efecto
RC en esta muestra, frente al control FDIV correcto. No cualifican J14 o las
anomalias PC2 como silicio. Las21 discrepancias PC3/RC0 siguen abiertas y no
se habilita un perfil numerico nuevo.

La [auditoria de interfaz J14](f2xm1-j14-interface.md) distingue la copia
explicita del cociente de los controles implicitos aun sin cualificar. Las128
hipotesis de campo bajo separado no mejoran las21 discrepancias. Falta resolver
como se preparan/finalizan GRS y escala en el ayudante; no se habilita la ISA.

El [contrato conjunto de cola y cociente](f2xm1-seed-tail-final.md) no mejora
las21 discrepancias en146 perfiles sobre2322 entradas. La division generica
G/R/resto queda contrastada con Fraction y la descripcion Intel; no cualifica
el retorno de J14 ni la seleccion original de controles F2XM1. Esa interfaz
previa al bucle sigue pendiente; no se integra la variante de residuo exacto.

La [investigacion del estado entre factores](f2xm1-interfactor-state.md) acota
las 21 discrepancias generales sin resolverlas. Siete testigos usan un solo
factor bajo el reductor propio; doce no se explican liberando cuatro bits
solo entre pasos. Preparacion/retorno de semilla y salida final siguen pendientes;
no se ha seleccionado una regla original ni ampliado la ISA.

Estado F2XM1 actualizado: las [celdas de transferencia final](f2xm1-final-field-cells.md)
mantienen 21 discrepancias en el perfil general. Se excluyen 128 proyecciones
finales como solucion y varias familias de correccion con D fijo; no se
identifican controles originales. El estado entre factores sigue pendiente.
La ISA permanece sin ampliar y la campana acumulativa actual ya cubre los testigos.

La [extension tiny y correccion visual del dominio](fptan-tiny-normals.md)
amplia el perfil hasta el menor normal positivo y confirma +0 como extremo
documentado. Las cifras/recibos anteriores conservan su alcance historico.

La [revision de referencia y recuperacion](fptan-reference-limits-and-recovery.md)
descarta E8087 como gold de pila y comprueba las secuencias de limpieza,
pendiente y P acumulada del camino opt-in, sin cambiar RTL.

La [base F2XM1](f2xm1-reference.md) separa matematica/software y discrepancias
de PC. El [primer productor tiny](f2xm1-tiny-envelope.md) admite resultados
unicos de su perfil experimental. El [enlace opt-in](f2xm1-instruction-experimental.md)
ya retira un solo ST(0) y P posterior, tambien con pila llena; la campana
DOS de esa fase incluyo ocho sondas de precision sin mascara. La
[ampliacion posterior](f2xm1-precision-domain.md) agrega PC0/2/3 y el
exponente -64 en otra opcion, sin cualificar controles nativos.

La [investigacion de reconstruccion](f2xm1-reconstruction.md), la
[semilla reciproca](f2xm1-reciprocal-seed.md) y las
[transferencias de palabras](f2xm1-reconstruction-words.md) condujeron al
[productor N/D enlazado](f2xm1-seed-pair.md). Sus recibos conservan los
fallos y limites de cada fase; el recorte floor32 fue rechazado con captura
independiente y no se selecciona como original.

El [cociente final posterior](f2xm1-quotient.md) completa en RTL el contrato
de palabras hasta dos paquetes de 80 bits. Sus 1649154 comprobaciones no
aprueban el perfil general: aun discrepa en 72 argumentos conocidos, y la
variante floor32 en 103. No se habilita la ISA. Quedan controles numericos
originales, dominios/PC, efectos arquitecturales, especiales/excepciones
y tiempos. La suite de esa fase 573CA94973D030F8 conserva PC3/RC0 para esos testigos.

Las [restricciones de preparacion](f2xm1-preparation-cells.md) descartan
36 familias de divisor y dos sesgos globales de N para reproducir las
observaciones software bajo hipotesis fijadas. No se extrapola al silicio
ni se eligen controles por una mejora parcial de la topologia. Se preparan
los trece argumentos testigo en toda la matriz PC/RC de la campana vigente.


El [producto corto experimental F2XM1](f2xm1-short-product.md) elimina los
51 fallos conocidos de semilla:1882 argumentos distintos coinciden con E8087,
incluidas2048 observaciones independientes nuevas sin discrepancia. La cadena
RTL opcional pasa1441294 comprobaciones; las variantes anteriores se regresan.
Quedan21 discrepancias de reconstruccion general y controles nativos pendientes;
la ISA no se amplia. Campana acumulativa04F57A7F814A118F:16011 observaciones,
36 modulos,683008 bytes FAT12; preserva las diez entregas anteriores.


La [investigacion de transferencias entre factores](f2xm1-factor-transfers.md)
conserva las21 discrepancias:12307 configuraciones etiquetadas no cierran el
perfil. Los134 casos de factor aislado excluyen correcciones enteras fijas
acotadas para tres indices bajo controles fijados. Se preparan24 testigos
en toda la matriz PC/RC: suite8FEE4C9EC424891A,16047 observaciones,36 modulos,
684032 bytes FAT12. No se cambia RTL ni se selecciona un ajuste parcial.


La [fase GRS y escalas F2XM1](f2xm1-grs-fields.md) conserva las 21
discrepancias, con trazas por factor, certificados de cola y tres familias
de controles rechazadas. La auditoria historica acota cuatro interfaces
pendientes sin traducir microcodigo ni cambiar RTL. Se completa la cobertura
fisica preparada de los 2322 argumentos: suite458A1287F9A64159,17559 filas,
39 modulos y728064 bytes FAT12; conserva las doce entregas anteriores.


El [contraste emparejado de residuos](f2xm1-residual-pairs.md) reproduce440
originales y consulta430 residuos por cuatro RC. Las1376 observaciones de
semilla ordinaria coinciden; las344 tiny coinciden con su perfil previo.
Una envolvente racional excluye arreglar17 casos solo con bits ocultos bajo
D/reconstruccion fijados, sin acreditar esa equivalencia interna. Los21 siguen
abiertos. Campana CFB3D7025E502433:22719 filas,49 modulos, dos transportes720KB
para reunir en disco duro antes de una sola recogida; trece entregas preservadas.


La [cota de reconstruccion independiente de escala](f2xm1-scale-free-bounds.md)
excluye dos testigos ordinarios (y uno diminuto) bajo la familia de pasos floor
con precision >=68, para cualquier escala positiva comun N/D y la semilla
externa supuesta. Una relajacion de un solo paso centra esos testigos en el
ultimo factor; no identifica su control original.60 ensayos directos tampoco
mejoran419/440. Los21 desacuerdos siguen abiertos y el RTL no cambia. La
campana actual y sus dos transportes permanecen verificados, sin nueva entrega.

La [captura de vecinos y transferencia F2XM1](f2xm1-neighborhood.md) del 18 de
noviembre reproduce los 21 desacuerdos del perfil vigente. El ensayo de
cociente temprano y transferencia separada reproduce 12 de esos casos,
introduce dos desacuerdos en los 440 originales y sube a 936/965 en una
muestra independiente. Sigue como hipótesis de trabajo, fuera de la ISA.

La [reconstrucción general en PC3](f2xm1-general-pc3.md) ya reproduce los
21 testigos contra E8087. Hay una opción experimental de pines con regresiones
de integración y ajuste en MiSTer a 48/50 MHz internos. PC24 general se
probó después en el [perfil experimental PC24](f2xm1-general-pc24.md).
Siguen pendientes PC53, el chip físico y el calendario original.

Una regresion local aprobada no equivale a completar el 8087. La candidata
funcional necesita cerrar las instrucciones y dominios definidos pendientes;
la cualificacion del coprocesador necesita ademas su interfaz y tiempos.
El alcance vigente es solo el 8087; no incluye adaptar ni medir cores de PC.
No se rebaja este alcance para llamar candidata a una implementacion parcial.

Estado 2026-10-31: el [perfil numerico FPTAN en RTL experimental](fptan-software-profile-rtl.md)
ya contrasta 7794 observaciones software E8087 y pasa sus pruebas de protocolo.
Incluye [ambos ceros](fptan-signed-zero.md) y normales positivos hasta el menor normal.
El [enlace de instruccion opt-in](fptan-instruction-experimental.md) ya esta
probado para ese dominio con P posterior al par. La opcion ordinaria sigue
desactivada; faltan especiales, otras excepciones, contexto y tiempos.

| Bloque | Pendiente concreto |
| --- | --- |
| ISA | Confirmación física de F2XM1 general PC53 y sus excepciones (las 21 discrepancias PC64 están resueltas frente a E8087 y PC24/PC64 llegan a pines bajo opción); FYL2X general y especiales (potencias de dos, vecindad PC53 con fronteras exactas contrastadas con E8087 1.3 y desbordamiento enmascarado por cota contrastados en secuenciador y pines bajo opción), contraste físico de FPATAN (dominio documentado y extensiones de signo, U/C1 y formatos crudos acotados integrados; entradas oficialmente indefinidas sólo diagnóstico), FYL2XP1 con producto general fuera de la cota diminuta enmascarada; cualificación del FPTAN experimental en dominios y excepciones restantes; semienteros con exponentes 52–59 y validación física de FBSTP |
| Aritmetica | Unnormal dominante general, empates normal/unnormal, dos unnormals y multiplicacion/division finita de significancia reducida; pseudo-ceros, D/Z pendiente y especiales aun excluidos. Suma/resta con normal dominante, copias exactas PC24/53/64 con cero y especiales unnormal/infinito/cero ya implementados en sus dominios |
| FPREM | Cualificación original de reducción parcial y de D, CC incorrectos para 64^N+1/2 y signos del cociente. [D canónica con divisor normal](remainder-denormal-normal-20261214.md) |
| FSCALE | D enmascarada en ST(1) con factor fuera del dominio, especiales fuera de las guardas, PC reservado y contraste físico. |
| Contexto | FNSTENV con excepcion pendiente, IR remascarado e imagenes activas |
| Punteros/constantes | Resolver observaciones de instruccion/clock y discrepancia documental de los bits constantes |
| Interfaz propia del 8087 | Reset/identificacion de host, colisiones originales pendientes, contraste CPU/chip independiente, WAIT/TEST real y electricidad. Seguimiento ESC/cola, direcciones, WAIT/BUSY y RQ/GT ya integrados y probados con modelos propios; adaptadores de cada PC fuera de alcance |
| Tiempos | Calendarios por operacion/operandos/bus y frecuencia real del coprocesador del PCS86 |

FPTAN dispone de un [nucleo matematico experimental](tangent-kernel.md),
con cotas racionales independientes. Su perfil Q128 no acredita los redondeos
de 64+GRS ni las transferencias internas originales. Su calculo sigue separado
del secuenciador. Ya se admiten [faltas de pila documentadas](rounding-tangent.md),
pero esto no cierra el FPTAN numerico de la tabla anterior.

Tambien existen un producto exacto 64x64->128 y una pareja racional de 68 bits
para residuos pequenos, con el empaquetado PC/RC comprobado. Son componentes
previos; no cualifican la secuencia interna de redondeo del chip ni completan
el calculo FPTAN del secuenciador. Vease `tangent-seed.md`.

La reduccion normalizada experimental 0..15 ya se enlaza con una transferencia
nearest64 y esa pareja; la reconstruccion inversa se contrasta como oraculo
racional y con un [instrumento RTL de intervalos](cordic-inverse-interval.md).
Falta su datapath de produccion y cualificar las transferencias originales. El perfil
de palabras enteras del reductor no convierte S en una cifra de precision.
Vease `cordic-reduction.md`.

El [desplazador serial GRS](grs-transfers.md) y su enlace con el empaquetador
estan verificados numericamente, incluida la distincion entre una palabra
intermedia exacta y un redondeo final unico. No cualifican por si solos la
seleccion de escalas y controles originales del reconstruidor.

Hay [sumador/restador GRS, rotacion y cadena inversa conservadora](grs-reconstruction.md).
Sobre el conjunto actual del frontend, sus 77 admisiones son todas copias
sin rotacion; los 1875 casos con rotacion se rechazan. Es una limitacion
de este contrato de salida intermedia exacta, no una cobertura FPTAN numerica
ni una observacion del 8087. Faltan las transferencias/redondeos a 64 bits.

El [nuevo camino con temporales de 64 bits](temporary64-tangent.md) integra
el frontend RTL y decide datos redondeados por limites abiertos, sin exigir
una palabra GRS intermedia unica. Cada perfil RC explicito admite las 1952
entradas validas del frontend; ninguno se ha elegido como original. Faltan
cualificar puntos/controles de transferencia, constantes, PC/RC, caminos
pequenos/especiales y excepciones antes de conectar FPTAN al secuenciador.

La [auditoria de controles y escala](fptan-original-controls.md) separa
asignaciones de salida derivadas de fuente de controles aun sin descifrado
suficiente. El empaquetador y el camino de copia final estan probados; no
acreditan como originales los bits producidos antes. La hipotesis X-arriba
con copia final Y supera el punto de control de error del modelo. Ni esa
exclusion ni los perfiles que pasan deciden PC/RC del 8087 real.

La revision posterior acota las llamadas del cuadrado y registra una
discrepancia entre selectores publicados, sin implementar una equivalencia
conjeturada. El analizador de capturas ya permite 218 comparaciones PC/RC
de casos existentes y pasa 19 controles sinteticos de integridad e
interpretacion. No son nuevas pruebas RTL o de silicio ni cierran ese bloqueo.

La [derivacion del cuadrado con GRS](square-grs-investigation.md) ya conserva
colas en una recurrencia entera Booth y distingue su balance terminal del
incremento de redondeo. Se contrasta sobre 87423 productos, pero falta asignar
los controles y transferencias reales de SQUARE a ese contrato; no se cambia
el productor de la ISA ni se acredita la rama corta original.

El [contrato de campos hacia X](square-x-fields.md) dispone de RTL probado,
incluidos dos desplazamientos y el efecto de ambos campos bajos sobre el
prestamo. Falta identificar sus valores/mascaras originales y la preparacion
real del cuadrado. La copia literal del residuo tampoco equivale al perfil
normalizado RNE64 anterior. No se extrapola su cobertura a FPTAN numerico.

La [cadena literal de preparacion](tangent-field-frontend.md) integra esas
copias con el producto y las semillas X/Y, manteniendo la copia cero. Pasa
734040 comprobaciones RTL con controles explicitos. La reconstruccion de
sus dos extremos se comprueba solo con Fraction exacta y no cierra la
seleccion de controles originales o la integracion numerica en la ISA.

La [auditoria de contenedores E8087](e8087-object-audit.md) confirma una ruta
posible de referencia software con registros y simbolos coherentes. No se
habian resuelto relocaciones, custodia/seguridad para ejecucion o fidelidad
numerica en aquella fase. El [banco posterior](e8087-reference-runner.md)
si obtiene resultados software de la pareja 1.3: 2360 casos y contraste de
X=C-Q-1 para 2^-30 en doce CW. El [contraste de reconstruccion](e8087-reconstruction-comparison.md)
fija una hipotesis con 1917/1952 coincidencias retenidas y 245/256 nuevas
aleatorias. Conserva 147 desacuerdos y 528 semillas pequenas coincidentes
en X/Y; faltan controles, excepciones y chip fisico. No se cierra la ISA FPTAN.

Hay trabajo implementable con documentacion y simulacion, pero los casos sin
una regla original suficiente requieren mejores fuentes o los resultados de
P87ALL. Ya se preparan conjuntamente, para medirlos de una vez. No se usara
una FPU posterior ni un resultado matematicamente razonable para fingir una
peculiaridad verificada del 8087.

La [medicion historica de recursos](sidi-resources.md) se conserva como evidencia. Aquella
instantanea compactada dio16430 LE; no mide el conjunto actual de interfaz/transporte. La
medida antigua de 895 LE y una M9K solo describia control/cargas. SiDi queda descartada como
destino, que desde el 2026-11-17 es MiSTer FPGA: completar instrucciones tiene prioridad
sobre encajar en E22. Faltan medir el coprocesador completo, cualificar tiempos y validar en
placa; no hay reloj identificado ni candidata completa.

El [candidato numerico software posterior](e8087-software-candidate.md)
reproduce 3888 pares anteriores y 2066 nuevos. Las constantes globales se
ajustan entre alias numericamente compatibles, sin ROM o controles fisicos
identificados. El traslado a [RTL experimental](fptan-software-profile-rtl.md)
ya reproduce esos 5954 pares completos. Antes de ISA siguen pendientes
dominios, excepciones y efectos arquitecturales; tambien el contraste fisico
y los tiempos originales.
