# palim8087

El proyecto implementa el coprocesador 8087 para integración en cores
FPGA de PC. El destino de ajuste es MiSTer/DE10-Nano con Cyclone V
5CSEBA6U23I7. Se miden el 8087 y su interfaz digital aislados.
Los perfiles de bus de 8 y 10 MHz son objetivos externos nominales.
El servicio interno se ajusta a 48 y 50 MHz. La frecuencia del 8087
instalado en el PCS 86 y la temporización por instrucción siguen por medir.
[Medidas y recursos](current-resources.md).

El PC1512 sobre MiSTer ejecutó físicamente P87NEXT: 308/308 filas,
sin bloqueos. Dos discrepancias funcionales detectadas en esa versión
han motivado la [fase de regresión del 3 de diciembre](mister-p87next-fixes.md).
El nuevo RTL admite suma/resta con desnormal temporal muy separado y
FPATAN PC64 diádico de escalas 26–33 bajo la opción existente. El RBF corregido se ha entregado en MiSTer con un nombre nuevo
(PC1512_8087_R2_20261203.rbf), conservando el RBF y la captura anteriores.
La segunda captura física R2 confirma 304/308 coincidencias E8087,
cuatro constantes del perfil documentado y ninguna diferencia en los
campos numéricos comparados (175/175 controles racionales). Las 30
diferencias C1 ya se reproducen con el perfil experimental en las
[regresiones de retirada C1](round-c1-retirement.md); R3B
ha confirmado los 30 cambios en placa, sin diferencias CC. La revisión
actual del componente no se ha desplegado sobre R3.

Las 21 discrepancias de reconstrucción F2XM1 PC64 están resueltas
frente a E8087. PC24 general y el exponente mínimo llegan a la
simulación por pines. El subdesbordamiento enmascarado se admite con
guardas en los cuatro modos de las tres precisiones. Se exige acuerdo
ante un posible doble redondeo y se deja en diagnóstico el arrastre
dudoso al mínimo normal.
La [primera rotación CORDIC PC64](fpatan-pc64-first-rotation.md)
completa la frontera FPATAN d15 en simulación. La [fase d14](fpatan-pc64-d14.md) integra uno/dos giros y corrige la primera normalización de X. El [controlador común PC64](fpatan-pc64-vectoring.md) integra ya d0–15, con los límites de admisión positivos normales 0 < Y < X y una acumulación serial de los 15 ángulos. La [precisión reducida](fpatan-reduced-vectoring.md) conserva las coordenadas e integra PC24 y PC53 en el mismo controlador, con un residuo distinto. El [productor sin giros](fpatan-no-rotation.md) completa las bandas normales PC24/53 y la igualdad X=Y en las tres precisiones, permitiendo sustituir las antiguas tablas PC53. El [subdesbordamiento PC24/53](fpatan-reduced-underflow.md) añade U enmascarada y sin máscara al productor compartido. El [extremo Y=±0](fpatan-zero-y.md) incorpora su palabra, etiquetas y P/C1 observados sin otra división. El [cierre de FPATAN](fpatan-completion.md) añade operandos con signo, C1 de U PC64 y formatos crudos acotados; cubre todo el dominio documentado de Intel bajo el perfil combinado. Las ampliaciones de F2XM1, FPATAN y FBSTP
son experimentales y quedan deshabilitadas en la configuración
ordinaria. La candidata fiel sigue pendiente. El estado de cada
bloque, las limitaciones y los recibos están en el
[informe de estado](global-status.md).

La [campaña DOS del PCS 86](pcs86-transcendental-campaign.md)
reúne 49.897 observaciones en una sola ejecución. Hay 2.662 recetas
FPATAN adicionales previstas para el próximo paquete acumulado. Su recogida se ha
ensayado de forma sintética y queda pendiente el 8087 físico.

## Historial de desarrollo

El 18 de noviembre se midió la habilitación local de la aritmética a 48 MHz con +2,777 ns y 9325 ALM y 50 MHz con +1,744 ns y 9326 ALM. Se conserva la cadencia del proyecto en las pruebas de los perfiles externos de 8 y 10 MHz. Los tiempos originales y la placa siguen pendientes. [Control del decodificador y medidas de MiSTer](decoder-control-timing.md).

Actualizacion2026-11-17, segunda fase: [FPREM preparado](remainder-preparation.md), **9391 ALM a48 MHz internos (+2.014 ns)** o **9420 ALM a50 MHz (+1.173 ns)**,5440 registros/dos M10K. Perfiles externos8/10 MHz comprobados en simulacion; tiempos originales y placa pendientes. Solo el8087 implementado, sin CPU del PC ni trascendentales generales completas.

Etapa anterior: Actualizacion2026-11-17: destino **MiSTer FPGA**. La [preparacion de operandos](operand-preparation.md) mide **9394 ALM,5180 registros y dos M10K** en Cyclone V5CSEBA6U23I7. El objetivo interno48 MHz pasa con slow setup **+0.493 ns**; objetivos externos8/10 MHz y calendario original siguen pendientes de cualificacion. Las medidas Cyclone IV siguientes son historicas. No hay candidata completa.

El ajuste histórico del [8087 aislado](current-resources.md)
en Cyclone IV dio 20.580 LE, 4.823 registros y dos M9K.
Tuvo un margen de setup de −9,636 ns a 48 MHz internos.
Ya esta preparado el [analizador de capturas DOS](numeric-campaign-analysis.md);
la campana43743/98 se conserva y no se ha ejecutado en hardware.

[Suma/resta exacta con dominante unnormal](unnormal-dominant-exact.md)
ya integrada para PC24/53/64, registro y memoria; inexactos/tiny/empates
conservan sus limites. Campana acumulada actual:43743 filas,98 modulos.

FPREM: [continuacion desnormal D/U](remainder-denormal.md) integrada y
probada en simulacion; fidelidad fisica pendiente. DOS de esa fase:41823 filas.

El [perfil parcial63 de FPREM](remainder-partial.md) ya permite bucles completos
sobre resultados normales/cero:96 cadenas y3880 instrucciones enlazadas, ademas
de la validacion por pines. El paso y las fronteras originales siguen pendientes
de hardware; se conservan las diferencias del software Intel como evidencia.
Campana actual: F128711FF1673AC2,38751 observaciones y88 modulos DOS.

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

Proyecto de coprocesador Intel 8087 sintetizable para FPGA, pensado para Olivetti PCS 86,
Amstrad PC1512 y Amstrad PC1640, con reutilizacion futura. Repositorio de desarrollo:
`palim8087-dev`.

La [validacion numerica desde los pines](pin-numeric-special.md) enlaza los
casos unnormal/infinito/cero con la CPU, memoria y estado final; no cualifica
resultados de silicio ni tiempos originales.

La [copia exacta unnormal/cero a PC24/53](unnormal-exact-pc.md) amplia
suma/resta sin perder bits ni inventar excepciones; los casos inexactos
permanecen pendientes.

[Estado global actualizado](global-status.md): base funcional e interfaz
integradas en simulacion; candidata fiel, tiempos y placa todavia pendientes.
La [campana FNINIT/WAIT/RQGT](pin-control-collisions.md) corrige BUSY durante
lecturas de operandos; el seguimiento actual comprueba160 casos de colision sin adelantar acuses.
Las [rafagas impares8086](odd-burst-packing.md) ya combinan bytes y palabras
alineadas:10 bytes escritos pasan de10 a6 ciclos, con acuses posteriores a T4.
El [guardado completo tras remascarar una excepcion](remasked-pending-save.md)
ya conserva la imagen pendiente y aplica INIT despues del ultimo acuse;
restauracion de esa imagen y FNSTENV pendiente mantienen limites explicitos.
El [WAIT/cancelacion de contexto](context-wait-and-cancel.md) ya mantiene
BUSY/B hasta completar transferencia y efectos:168 casos nuevos protegen el
estado creado despues de FNINIT frente al drenaje antiguo.
El [WAIT/BUSY de FLDCW/FNSTCW/FNSTSW](cu-word-wait.md) ya cubre captura,
transferencia y efecto CU sin prolongarse por respuesta diagnostica retenida.
248 casos nuevos conservan snapshot, punteros y acuses posteriores a T4.

Prioridad actual: cerrar bloques implementables de integracion y mantener
F2XM1 experimental hasta obtener controles suficientemente sustentados. El
[transporte de memoria palabra/bytes](memory-word-port.md) ya esta conectado
al motor de [contextos de7/47 palabras](context-memory-transfer.md), con
base capturada, confirmacion por palabra completa y bloqueo ante fallos.
El [enlace de memoria compartida](operand-memory.md) ya ensambla operandos
numericos, completa guardados y arbitra con los contextos:1185 comandos,
trece defectos deliberados detectados. El [seguimiento CPU](cpu-tracking.md)
ya identifica ESC ejecutadas, captura direcciones y reutiliza la primera palabra
observada. El [enlace de pines](pin-bus.md) ya incorpora muestreo digital,
RQ/GT0/1 y ciclos por palabra. La comparacion de ondas propias reduce de5 a4
relojes las mitades partidas y fija la devolucion normal a1 reloj tras T4.
La validacion completa de la cabecera capturada durante T4 reduce la frontera
FRSTOR de5 a4 relojes:143 intervalos a4 por ancho en la comparacion historica
que selecciona el empaquetado anterior. El nuevo camino impar ya mide4 CLK sin
esperas mediante [preparacion en T4](odd-t4-preparation.md):247 intervalos
integrados, con acuses posteriores y cabecera validada antes del payload.
La lectura de payload exige esa validacion; la retirada logica de cabecera y
los acuses conservan su ruta y no se adelantan.74 comandos por ancho,
17 cabeceras rechazadas sin lectura de pila, lint69/69. Los efectos de
guardado, estado y punteros conservan su confirmacion final.
La [adquisicion y devolucion RQ/GT](rqgt-timing.md) elimina relojes
sobrantes en concesion/reenvio y recupera el primer ciclo CPU tras devolver
el bus;80 casos nuevos cubren tambien cancelacion y esperas READY.
El [retorno tras rechazar cabecera](rejected-header-return.md) ya baja
de3 a1 reloj tras T4 en ambos anchos, con cabecera completa validada y sin
adelantar los acuses, incluso al pausar su retirada logica.
Quedan contraste CPU/chip independiente, validacion electrica y tiempos
de instrucciones; no es aun una candidata fiel completa.

Alcance vigente: exclusivamente el coprocesador 8087 y su propia interfaz.
Las maquinas citadas son consumidoras futuras; adaptar o medir cores completos
queda fuera de este trabajo. Todas las cifras de ocupacion aqui son del 8087.

Estado en desarrollo: control y pila compacta, cargas de enteros y reales,
aritmetica basica de registros con precision/redondeo seleccionables,
conversiones de salida (incluido [FBSTP de enteros exactos hasta 18 cifras](bcd-stores.md))
y secuenciacion de escrituras. Incluye reglas del 8087
para infinitos, NAN y excepciones de rango. No es todavia una candidata completa:
faltan instrucciones, casos unnormal restantes, cualificacion independiente
de CPU/bus y tiempos originales.
[Contrato y limites vigentes](arithmetic-and-stores.md) ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¾ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¾ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¦ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¦ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¾ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¦ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¦ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¦ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¦ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â·
[Medicion historica de la etapa de cargas](numeric-validation.md) ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¾ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¾ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¦ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¦ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¾ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¦ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¦ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¦ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¦ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦Ãƒâ€šÃ‚Â¡ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â·
[Etapa anterior de control/almacenamiento](validation.md).

El bloque de calculo sera independiente de cada maquina. Los adaptadores
deberan resolver instrucciones, operandos, acceso a memoria, sincronizacion
con la CPU y excepciones segun el hardware de cada sistema.

La frecuencia interna de servicio y el tiempo visible del coprocesador son
requisitos distintos. No se afirmara una velocidad soportada hasta medir la
implementacion completa, sus restricciones de reloj y las latencias por
operacion. Vease [contrato inicial](design-contract.md).

El objetivo es la fidelidad al 8087 original, incluidos tiempos, excepciones y
peculiaridades. Una implementacion parcial no cambia ese objetivo. SiDi queda
descartada como destino y se preve una FPGA mayor, aun sin modelo fijado. Las
medidas de SiDi quedan como referencia historica; no se limita la fidelidad
para encajar en esa placa.

Fuentes y limites de consulta: [inventario](sources.json).
El banco paralelo inicial queda como referencia en [register-file.md](register-file.md).
El [subconjunto de control](control.md) gestiona inicializacion, mascaras,
excepciones notificadas por una futura unidad numerica, INT/BUSY y operaciones
de pila. El [almacen compacto](serial-register-file.md) conserva los 80 bits
y los transfiere en cinco palabras. Pruebas:

```text
python tools/check_register_file.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_control.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_context.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_context_instructions.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_numeric.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_arithmetic.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_unnormal_add.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_tangent_kernel.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_extended.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_compare.py --iverilog-bin <directorio-con-iverilog-y-vvp>
python tools/check_memory.py --iverilog-bin <directorio-con-iverilog-y-vvp>
```

Si Icarus esta en PATH, omitir `--iverilog-bin`. Cada ejecucion usa un directorio
nuevo bajo `build/`; para repetir, indicar otro con `--output build/<nombre>`.
La definicion de CI incluye estas pruebas y Verilator, pero GitHub Actions
permanece deshabilitado en el repositorio; los resultados actuales son locales.

[Contrato de cargas y ciclos](numeric-loads.md) ·
[Preguntas de fidelidad pendientes](open-fidelity-questions.md).
La etapa anterior de control y cargas se midio en 895 LE y una M9K. Esa cifra
no mide el conjunto actual. La [medicion solicitada para SiDi](sidi-resources.md)
dio 22688 LE y 2 M9K para el subconjunto `7d6fa46`. Tras compactar FSCALE,
FRNDINT y FPREM, aquella instantanea dio 16430 LE y 3192 registros,
siempre solo del 8087 y aun sin FPTAN numerico. El fit de una instantanea
intermedia cabe, pero falla setup interno a 48 MHz. No es una medida final
del coprocesador completo ni una cualificacion de placa.

[Cobertura y siguiente desarrollo](roadmap.md). Codigo original del proyecto
bajo licencia GPL-3.0-or-later (ver NOTICE.md); las publicaciones de referencia conservan sus derechos.

[Nucleo CORDIC experimental](tangent-kernel.md): calcula las coordenadas
X/Y de un perfil matematico de tangente. Los 67 bits originales son 64+GRS;
sus transferencias internas y los resultados numericos siguen pendientes.
[Redondeo y excepciones de FPTAN](rounding-tangent.md): redondeador comun
contrastado con fracciones exactas y faltas de pila parcialmente integradas.
[Normalizacion serie de coordenadas](transcendental-pack.md): acepta
64+GRS con escala explicita y rechaza las colas ambiguas antes de publicarlas.

[Raiz cuadrada FSQRT](sqrt.md): calculo y secuenciacion con precision y
redondeo seleccionables; pendiente de contraste fisico y tiempos originales.
[Transferencias de registros y alias](register-transfers.md), intercambio,
signo y constantes exactas 0/1 con comprobacion de todos los registros fisicos.
[FRNDINT](round-to-integer.md) conserva el rango temporal y procesa
tambien unnormals validos, sin limitar el resultado a un entero de 64 bits.
[FXTRACT](extract.md) separa normales finitos y ceros, conservando la
regla del 8087 original de producir dos ceros del signo de la entrada.
[FSCALE](scale.md) escala normales y ceros sin alterar ST1 ni TOP;
incluye correcciones de exponente sin mascara dentro del dominio documentado.
[FPREM](remainder.md) calcula el resto exacto en el dominio de reduccion
completa, con historial de CC; la reduccion parcial grande sigue pendiente.
El estado de condicion se comprueba tambien en secuencias FXAM/comparacion/FPREM:
los bits preservados conservan su validez y esta no altera los valores escritos.
[Comparacion y examen](comparison.md) incluye FCOM/FCOMP/FCOMPP, FTST,
FXAM y sus campos de condicion propios del 8087.
[Formas de memoria](memory-arithmetic.md) conectan enteros y reales a las
operaciones basicas y a la comparacion, con los mismos limites de fidelidad.
[FBLD exacto](bcd-loads.md) y [diagnostico BCD para el chip fisico](diagnostic-bcd.md).

[Transferencia de contexto](context-transfer.md): bloque independiente para
imagenes de 14/94 bytes, pila en orden logico y etiquetas fisicas, con memoria
compacta, pausas y cancelacion. El banco compacto publica conjuntamente CW/SW/TOP
y las ocho etiquetas en contextos inactivos o con excepcion pendiente canonica.
La composicion de contexto conecta esa publicacion a memoria y pila: valida la
cabecera antes de aceptar los registros, conserva el contexto previo si la
rechaza y bloquea accesos hasta FNINIT si falla una escritura interna. Guarda
instantaneas completas.
[Punteros persistentes e instrucciones de contexto](pointers-and-context-instructions.md):
FLDENV/FNSTENV/FRSTOR/FNSAVE ya pasan por el secuenciador en el dominio cubierto,
con efectos posteriores al guardado y conservacion de punteros durante INIT.
Incluye restauracion de excepciones pendientes y FNSAVE posterior a una
excepcion sin mascara. FNSTENV pendiente, imagenes activas/incoherentes, la
clasificacion exacta por instruccion y el contraste fisico siguen pendientes.

[Campana DOS unica para el 8087 fisico](diagnostic-suite.md): `P87ALL`
agrupa formatos, instrucciones, excepciones, entorno y muestras de tiempo
brutas. Preparada para recoger todo en una sesion cuando el PCS86 este
disponible; las verificaciones del recolector usan respuestas sinteticas.

[Constantes originales](constants.md): las siete cargas estan implementadas
con el perfil fijo de la tabla Intel de 1987. Cuatro difieren en un bit de los
valores modernos redondeados al mas proximo; la discrepancia entre publicaciones
queda documentada y pendiente del contraste fisico ya preparado en P87ALL.

FPREM incorpora casos de pila, infinito, divisor invalido y NAN, con supresion de
escrituras ante I/D sin mascara. FSCALE incluye respuestas enmascaradas de rango
y redondeo gradual. [Pendientes para la candidata](candidate-readiness.md).

FPREM admite tambien dividendos unnormal no nulos cuyo valor se puede normalizar
en rango; la normalizacion se hace sobre una copia antes del resto exacto.

La normalizacion de FPREM cubre tambien unnormals diminutos con modulo normal:
U enmascarada entrega el denormal exacto y U sin mascara el exponente corregido.

El [producto entero completo](transcendental-product.md) y la
[pareja racional experimental](tangent-seed.md) preparan el camino FPTAN
sin division ni redondeo flotante intermedio. Se verifican contra fracciones
exactas y con el empaquetador GRS; aun no habilitan el FPTAN numerico de la ISA.

La [reduccion CORDIC normalizada](cordic-reduction.md) recorre 0..15 y
se enlaza con esa pareja mediante una transferencia nearest64 explicitamente
experimental. Un [instrumento RTL de intervalos](cordic-inverse-interval.md)
comprueba la reconstruccion inversa sin convertir sticky en un bit exacto.
El datapath de produccion y los controles originales de redondeo siguen pendientes.

El [desplazador GRS serial](grs-transfers.md) conserva la cola a derecha
y rechaza las transferencias a izquierda que no pueden expresarse exactamente.
Su composicion con el empaquetador se contrasta directamente contra valores
racionales en PC/RC. Aun no selecciona las transferencias internas de FPTAN.

La [suma/resta GRS y cadena inversa conservadora](grs-reconstruction.md)
ya tienen RTL propio y contraste racional. Rechazan los resultados cuya clase
intermedia no se puede determinar; las transferencias originales a temporales
de 64 bits siguen pendientes. La cadena no habilita FPTAN numerico.

El [camino CORDIC con temporales de 64 bits](temporary64-tangent.md)
ya integra frontend, reconstruccion y ambas coordenadas en RTL experimental.
Los cuatro perfiles explicitos admiten las 1952 entradas validas del conjunto;
sus diferencias de bits requieren contraste antes de seleccionar controles
originales o habilitar FPTAN en la ISA. P87ALL ya contiene casos para compararlos.

La [revision de controles y escala original](fptan-original-controls.md)
deriva las asignaciones de salida y verifica una copia de campos en RTL.
La escala mitad de la interna sigue siendo inferencia de fuente, pendiente
de captura. La documentacion vigente deja controles de redondeo sin descifrar;
el nuevo perfil X-arriba/copia-Y supera la cota ensayada y no se selecciona.

La comprobacion posterior del cuadrado separa su ruta del ajuste de precision
habitual, sin demostrar independencia de PC/RC. Un analizador sin oraculo
numerico deja listas 218 comparaciones entre controles de la campana existente;
sus 19 controles sinteticos pasan. FPTAN numerico sigue pendiente de cualificar
los productores, y la entrega al PCS86 no necesita modificarse.

La [investigacion del cuadrado y GRS](square-grs-investigation.md)
verifica su conservacion matematica en un bucle Booth con signo y separa
la correccion terminal del incremento de redondeo. Pasa 87423 productos y
797564 invariantes parciales; es evidencia del instrumento entero, aun sin
descifrar los controles originales o activar FPTAN numerico.

El [contrato experimental de transferencias hacia X](square-x-fields.md)
ya ejecuta las dos derechas de fraccion y la resta con campos bajos y acarreo
explicitos: 753808 comprobaciones RTL y seis fallos detectados. La preparacion
por copia literal y el perfil normalizado anterior siguen diferenciados;
elegir las mascaras y el estado GRS originales continua pendiente.

La [preparacion literal integrada](tangent-field-frontend.md) ya conecta
reductor, copia de fraccion, producto y semillas X/Y en RTL experimental,
incluidos residuos copiados a cero. Pasa 734040 comprobaciones y siete fallos
deliberados; conserva explicitos los controles pendientes. El contraste de
reconstruccion exacta es matematico y no habilita FPTAN numerico.

La [comprobacion pasiva de E8087](e8087-object-audit.md) verifica formato
y dependencias por nombre de los objetos archivados, con 256 pruebas propias
del inspector. El [enlace y banco de referencia](e8087-reference-runner.md)
ya ejecuta la pareja Intel 1.3, con 2360 casos FPTAN y 156 repeticiones
reubicadas. Para 2^-30 distingue la alternativa X=C-Q-1 en doce CW. Son
resultados software: no habilitan FPTAN numerico ni sustituyen el contraste fisico.

El [contraste de reconstruccion](e8087-reconstruction-comparison.md)
compara 66 hipotesis con E8087: el perfil de seguimiento coincide en
1917/1952 casos retenidos y 245/256 aleatorios nuevos. Las 528 semillas
pequenas estudiadas coinciden en X/Y; quedan 147 contraejemplos separados
de reconstruccion. No se seleccionan aun controles de produccion.

El [aislamiento posterior de constantes](e8087-software-candidate.md)
obtiene un candidato numerico que coincide en X/Y con los 3888 pares
software anteriores y 2066 nuevos, incluidos fronteras y PC/RC. No identifica
la ROM fisica ni habilita FPTAN en la ISA. El [traslado a RTL experimental](fptan-software-profile-rtl.md)
ya coincide con los 5954 pares, pasa 548463 comprobaciones y detecta ocho
fallos deliberados. Faltan excepciones, dominios, secuenciador y tiempos. Se limpian temporales propios sin
tocar originales o pruebas finales.

La [integracion de instruccion experimental](fptan-instruction-experimental.md)
enlaza FPTAN bajo una opcion desactivada por defecto. Publica P despues de
los dos resultados, incluso sin mascara; pasa 3072 combinaciones y 714855
comprobaciones. Las configuraciones ordinarias conservan su cobertura.
Siguen pendientes especiales, contexto completo y cualificacion fisica/temporal.

La [revision de pila y recuperacion](fptan-reference-limits-and-recovery.md)
registra discrepancias del emulador en 1536 casos y verifica 384 secuencias
del camino opt-in. No cambia RTL ni promueve las faltas de pila software
a comportamiento del chip.

El [perfil tiny](fptan-tiny-normals.md) elimina el limite artificial -82:
ahora admite normales positivos hasta exponente -16382. La lectura visual
del manual corrige el dominio a 0 <= theta <= pi/4. Sigue opt-in, con
7602 observaciones software y el contraste nativo/temporal pendiente.

El [camino de ceros con signo](fptan-signed-zero.md) ya conserva -0 en Y
sin agregar P. Pasa la matriz IM/PM/IEM/PC/RC y los ocho TOP en la opcion
experimental; la configuracion ordinaria y la entrega PCS86 no cambian.

[F2XM1](f2xm1-reference.md) dispone de base matematica certificada,1488
capturas software y517 comprobaciones del instrumento; su dominio completo sigue pendiente.
La nueva entrega PCS86 B0CA26E1543A45C0 conserva todos los casos anteriores
y agrega24 sondas:14387 filas,61 modulos y un disquete de datos720KB.

El [primer productor F2XM1 tiny](f2xm1-tiny-envelope.md) contrasta3105
observaciones admitidas y rechaza115 ambiguas, con211992 comprobaciones y
ocho mutaciones. Este productor es solo de datos.

El [enlace F2XM1 experimental](f2xm1-instruction-experimental.md) ya
sustituye ST(0) con el resultado tiny/ceros admitido y conserva TOP, tambien
con pila llena y P sin mascara. La opcion queda desactivada por defecto;
no cubre F2XM1 completo ni tiempos originales. La entrega de esa fase
7B069AB8057CB146 incluye ocho sondas mas:14397 filas,61 modulos, aun en720KB.

La [ampliacion de precisiones y dominio tiny](f2xm1-precision-domain.md)
incorpora PC0/PC2/PC3 y el exponente -64 en otra opcion desactivada por
defecto. Contrasta nuevas capturas y conserva el perfil anterior; no acredita
los controles del chip ni completa el dominio hasta0,5. La entrega de esa fase
es A36A0500FA70B154:14417 observaciones,61 modulos y728064 bytes FAT12.

La [investigacion de reconstruccion F2XM1](f2xm1-reconstruction.md)
agrega un reductor logaritmico experimental probado y localiza fallos de
semilla sin reconstruccion. La hipotesis general conserva15 discrepancias
nuevas y no se habilita. La suite de esa fase es FC0D306A6F921CB2:
14489 observaciones,61 modulos,730112 bytes FAT12, aun en720KB de datos.

La [semilla reciproca F2XM1](f2xm1-reciprocal-seed.md) ya dispone de
productor de datos PC3 para exponentes -63..-17, con958267 comprobaciones
RTL y3196 capturas nuevas coincidentes. Conserva dos alias y aun no se
enlaza a la ISA o a la reconstruccion. La suite PCS86 vigente es
F4767C112A222F24:14525 observaciones en57 modulos y727040 bytes FAT12.

La [fase de transferencias y reconstruccion reciproca](f2xm1-reconstruction-words.md)
agrega RTL Q82->RNE64 y reconstruccion N/D floor68: 3862 vectores, 86108
comprobaciones y once fallos detectados. El perfil numerico general sigue
rechazado: seis argumentos conocidos y 16 nuevos discrepan. No se conecta
a ISA ni se modifica el productor de semilla existente. Campana completa
posterior 0E1D49CAF0F37D02: 14765 observaciones, 33 modulos, 646144 bytes
FAT12; conserva todos los casos anteriores.

El [productor N/D y la cadena de palabras](f2xm1-seed-pair.md) ya enlazan
reduccion, transferencia y ambos reconstruidores en RTL: 918366 comprobaciones
y trece fallos detectados. No completan el cociente ni la ISA general.
La hipotesis cuadratica floor32 se rechaza con captura independiente; una
exclusion exacta acota por que no basta ajustar A. Campana posterior
E430BEB3C89085A5: 15197 observaciones, 34 modulos, 657408 bytes FAT12.

El [cociente final y resultado experimental](f2xm1-quotient.md) completan
la cadena de palabras hasta paquetes de 80 bits: 1649154 comprobaciones y
doce fallos detectados. El perfil general mantiene 72 discrepancias; no se
habilita ISA ni se cualifican controles originales. La campana E430BEB3C89085A5
ya contiene los testigos necesarios y se conserva sin otra entrega.

Las [celdas inversas de preparacion](f2xm1-preparation-cells.md) excluyen
36 familias de divisor y dos sesgos globales del numerador bajo hipotesis
explicitas; no identifican controles nativos ni cambian el RTL. La campana
573CA94973D030F8 agrega 126 sondas y conserva todo lo anterior: 15323 filas,
34 modulos, 660480 bytes FAT12. El perfil general sigue experimental.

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

Las [celdas de transferencia final](f2xm1-final-field-cells.md) descartan
128 proyecciones de bits bajos como solucion y excluyen correcciones finales
de N basadas solo en sus bits bajos, incluso consultando los bajos de D, bajo
la cadena fijada. Se conservan pares de testigos contradictorios y 115720
comprobaciones. Siguen 21 discrepancias; no cambia RTL ni se adopta un ajuste.

El [alcance del estado entre factores](f2xm1-interfactor-state.md) muestra
que siete fallos tienen un solo factor en el reductor propio. Permitir cualquier
valor de los cuatro bits bajos solo entre pasos deja doce errores imposibles
bajo la cadena fijada. Un testigo exige revisar tambien la entrada, incluso
liberando los campos de salida. Las21 discrepancias siguen abiertas; las
secuencias alcanzables no constituyen una regla original ni se integran en RTL.

El [contraste de cola de semilla y cociente final](f2xm1-seed-tail-final.md)
prueba 146 contratos conjuntos sobre los2322 argumentos previos sin superar
2301 coincidencias. Conservar el residuo exacto arregla un caso y rompe dos.
El contrato generico G/R/resto coincide con la descripcion de Intel, pero el
retorno de J14 previo al bucle sigue sin cualificar. Las21 discrepancias
permanecen abiertas; no cambia el RTL ni la campana DOS actual.

La [interfaz J14 y los campos separados](f2xm1-j14-interface.md) acota
la transferencia explicita de cociente sin atribuirle una politica GRS o escala
no documentada.128 hipotesis uniformes de retencion no mejoran el perfil actual;
los controles implicitos del ayudante siguen pendientes. Las21 discrepancias
permanecen abiertas, con el RTL y la entrega DOS sin cambios.

El [contraste de controles y PC/RC](f2xm1-control-witnesses.md) agrega336
observaciones software de los21 testigos y siete controles:25/28 argumentos
cambian con PC y ninguno con RC fijo PC. Un FDIV independiente coincide con
las12 predicciones de precision/RC. Los controles J14/FDIV no se equiparan;
las anomalias PC2 no se atribuyen al chip. Siguen21 errores PC3/RC0, sin cambios
RTL o de entrega DOS; las348 peticiones ya estaban preparadas.

El [contraste PC/RC de residuos](f2xm1-residual-controls.md) agrega336
observaciones, con112 replays PC3 inalterados. Los perfiles previos explican
las72 respuestas tiny y88 ordinarias PC3. Una cota independiente de la semilla
excluye diez resultados software PC2 manteniendo los factores y la aritmetica
supuestos; no identifica comportamiento del chip. Siguen21 discrepancias
PC3/RC0, sin cambios RTL/ISA o de la entrega DOS actual.

Las [envolventes de reduccion](f2xm1-reduction-enclosures.md) permiten
cambiar los factores con cualquier redondeo convencional de precision minima
24/53/64. Siguen excluyendo ocho/diez/diez datos PC2 bajo la familia propia;
no justifican ajustar RTL a esas anomalias.6048 verificaciones de inclusion,
sin nuevas capturas. Las21 discrepancias PC3/RC0 siguen abiertas.

Las [celdas afines de factores aislados](f2xm1-isolated-affine-cells.md)
excluyen una correccion comun de las dos ganancias desplazadas mediante cuatro
testigos, permitiendo coeficientes reales sin limitar la busqueda. Ajustes
independientes por indice si encajan la muestra, pero no se adoptan como
hardware ni solucion general. Las21 discrepancias permanecen abiertas.

Las [ganancias dependientes del desplazamiento](f2xm1-shift-gain-cells.md)
tampoco cierran las celdas PC3/RC0: nueve familias reales y la separacion por
paridad quedan excluidas bajo el modelo fijado.19296 comprobaciones racionales,
sin tablas ajustadas por indice o cambios RTL. Siguen21 discrepancias abiertas.

El [estudio de acarreos bajos](f2xm1-low-carries.md) contrasta72 perfiles:
el mejor alcanza420/440, corrige cuatro errores y crea tres, por lo que no se
adopta.64 certificados muestran que los mismos operandos con sticky admiten
tres sumas codificadas distintas. Las21 discrepancias del perfil actual siguen
abiertas; no se cambia RTL ni se atribuye esa ambiguedad al chip.
[FNSTENV y controles](fnstenv-controls.md): cualificacion ampliada con
flags enmascarados/IR=0, fallos y cancelacion; IR pendiente sigue acotado.

[FLDENV/FRSTOR y controles](restore-controls.md): sustitucion de estado
tras datos/RAM, matriz completa admitida y928 recorridos de pines; sin cambiar acuses.

[Suma/resta PC64 de unnormal con cero](unnormal-zero.md): nueva copia
exacta en rango normal, conservando la codificacion original y el signo.

[Unnormal con infinito/cero](unnormal-special.md): respuestas especiales
acotadas, I/Z previas y D de origen de memoria, con sus limites documentales.

[Reloj continuo y fases de servicio](pin-service-ratios.md):28 perfiles
y fases, incluidas las cinco del patron24/5, mantienen la cadencia de4 relojes.
FRSTOR conserva cabecera completa, rechazo registrado y acuses.
