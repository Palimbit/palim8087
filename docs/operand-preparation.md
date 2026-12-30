# Preparacion registrada de operandos y destino MiSTer, 2026-11-17

Base: af48ed242f2b6c9521528f072fd8174d064572a5. Rama de trabajo:
work/operand-preparation-20261117. Alcance: solo el8087 implementado y su
interfaz digital; no CPU del PC, perifericos, bitstream o programacion.

El destino es MiSTer FPGA. Dispositivo de medida: Cyclone V 5CSEBA6U23I7 de la
DE10-Nano. Identidad contrastada en lectura con boards/mister/PC1512.qsf del
core PC1512, que no se modifica. No se importan RTL, tests, ROM ni microcodigo
externos.

## Relojes y alcance de la medida

Objetivos externos: perfiles8 y10 MHz. El reloj interno de servicio se mantiene
en48 MHz para comparar antes/despues. Eso no significa emular un8087 historico
a48 MHz. A48 MHz de servicio, la relacion6 equivale nominalmente a8 MHz y la
relacion24/5 a10 MHz. Las simulaciones de pines prueban secuencias de enables,
fases y datos; sus timestamps no son una medicion de MHz en placa ni acreditan
calendarios originales por instruccion/operandos.

## Cambio RTL

Solo cambia rtl/palim8087_arithmetic.sv respecto a la base, conservando los
otros79 archivos RTL. Se capturan ambos operandos crudos80, operacion, PC/RC
y mascaras al aceptar. El analisis anterior combinaba ceros iniciales, shift,
exponentes efectivos, comparacion y seleccion hacia aligned_operand en una ruta.
Ahora cuatro estados de servicio separan:

| Estado interno | Trabajo |
| --- | --- |
| PREPARE_CLASSIFY,10 | Clases cero/normal/unnormal y ceros iniciales capturados |
| PREPARE_NORMALIZE,11 | Significandos desplazados y exponentes efectivos con signo |
| PREPARE_SELECT,12 | Magnitudes estrictas y eleccion del dominante, incluidos empates |
| PREPARE_SETUP,13 | Guardas del dominio y preparacion de alineacion/add/sub/mul/div |

Los estados0..9 conservan sus valores. No se amplian dominios, ni cambian las
reglas NaN/D/Z, PC/RC, rango, signo/codificacion, admision exacta unnormal o
excepciones. La normalizacion de trabajo no es un evento U por si misma.
Las entradas vivas posteriores no intervienen. Todas las etapas se detienen
con step_enable=0; INIT cancela cualquier etapa y no produce una respuesta vieja.
Se conservan el orden y los requisitos de confirmacion de las solicitudes RAM,
publicacion de tags/TOP/punteros y acuses del bus; el computo tarda cuatro pasos
internos adicionales antes de continuar.

Son cuatro pasos de servicio adicionales, tambien para las antiguas respuestas
inmediatas de copia/rechazo del kernel. response_cycles los cuenta; no representan
cuatro CLK originales ni cuatro ciclos de CPU. No se introducen falsas rutas,
multiciclos artificiales ni constantes de espera para afirmar fidelidad temporal.
La concurrencia CU/NEU y los calendarios nativos siguen pendientes.

## Fit interno MiSTer, misma composicion

Quartus Prime Lite21.1.0 Build842, palim8087_pin_slice, puertos virtuales;
48 MHz internos. Modelos Slow1100mV100C y Fast1100mV-40C del dispositivo industrial.
No se ejecuta assembler ni programador. Trascendentales generales desactivadas.

| Instantanea | ALM tras fit | Registros | M10K | Slow setup ns | Slow hold ns | Fast setup ns | Fast hold ns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Base af48ed2 en Cyclone V | 9444 | 4833 | 2 | -1.400 | 0.255 | 10.647 | 0.121 |
| Preparacion registrada | 9394 | 5180 | 2 | +0.493 | 0.249 | 11.935 | 0.118 |

Se supera la comprobacion interna de setup/hold en los dos modelos medidos;
se ganan1.893 ns de peor setup, con50 ALM menos y347 registros mas. Los registros
no se suman a ALM como otra ocupacion independiente. La memoria logica es1664 bits.
No se convierten estos ALM en LE del Cyclone IV ni se comparan directamente con
los20580 LE historicos. Tampoco es el tamano final del8087 completo.

La ruta mas ajustada pasa ahora de numeric_slice:operand_a[55] hacia
remainder_unit:response_data[34], con margen0.493 ns. Es margen reducido para
futura integracion o ampliacion; un fit de IP con puertos virtuales no es el fit
ni el cierre I/O de un core MiSTer completo. Ni bus8/10, latencias originales,
PLL/CDC, reset, pads ni placa fisica quedan certificados por ese resultado.

Se conservan avisos reales: la sugerencia RAM_STYLE=M9K heredada se sustituye por
bloques disponibles de Cyclone V y el fit informa dos M10K; no se oculta esa
advertencia. Tambien se conservan los avisos de puertos virtuales/pin de reloj sin
asignacion fisica, periodo truncado a20.833 ns y los avisos de la composicion. El
campo de modo de reloj RAM no se extrajo en este formato Cyclone V: null no se
presenta como verificacion de Single Clock. Los informes completos quedan fuera del
repositorio.

## Verificacion y procedencia

La referencia matematica y las reglas originales no se modifican. El fixture
denso49152 y el aritmetico21285 coinciden con los publicados de la base. El banco
denso verifica pausas en las cuatro etapas nuevas y diez puntos de cancelacion,
respuesta retenida y relevo en un flanco. Detecta seis fallos deliberados: modo
obsoleto, cola perdida, dominante incorrecto y uso de entradas vivas en ceros
iniciales, normalizacion y operacion. El banco comun conserva cancelaciones en
ALIGN/MULTIPLY/DIVIDE despues de completar preparacion, sin confundirlas con
abortar solamente el nuevo frontend.

Los runners aceptan salidas nuevas y delimitadas mediante build_storage.py. Las
fuentes compiladas, herramientas, fixtures, logs y ondas de cada tanda se fijan por
hash. Evidencia final: evidence/operand-preparation-*.json.

Las pruebas de pines incluyen CPU8086/8088, READY libre/variable, primera palabra
CPU envenenada, contexto completo, datos/flags/punteros y devolucion despues deT4.
Se anade2/4 (48/8) a3/5 y24/5 (48/10), conservando el control negativo anterior.
La matriz general de fases comprueba tambien las cinco fases iniciales24/5.
No se cambian los acuses ni se prepara payload antes de validar toda la cabecera.

El cierre de integridad lista cada recibo y sus hashes, fuentes, limites y
posibles diferencias exclusivamente documentales. No todos los recibos historicos
se atribuyen al RTL final: los de esta fase identifican su snapshot real. La suite
DOS30FB409E9289F8D1,43743 observaciones/98 modulos, permanece intacta y sin ejecucion
fisica nueva. El informe de auditoria del17 de noviembre sobre af48ed2 se conserva
como snapshot de esa revision; esta mejora posterior se registra por separado.

Pendientes: calendarios originales, chip fisico, resto de ISA/excepciones,
integracion de consumidor y cualificacion de placa. No hay candidata completa.

## Resultados de esta fase

- Aritmetica ordinaria21285 vectores/3471011 checks; memoria12480 secuencias/
  416191 checks. Los vectores y resultados esperados se conservan.
- Denso49152 solicitudes/2265219 checks, diez cancelaciones de estados,
  cuatro pausas nuevas, seis mutantes y relevo/retencion de respuesta.
- Unnormal exacto51384 kernel/6912 registro/13824 memoria;1111116/339561/
  3465788 checks, ocho mutantes, base anterior rechazada y18 fallos/22 cancelaciones.
- Pines1152 escenarios/3456 comandos/5645692 checks en12 configuraciones;
  la politica anterior se rechaza por resultado funcional, no por timeout.
- Fases28 sin esperas,56 READY y128 patrones:212 configuraciones,15688 comandos,
  11302903 checks. Se mantienen cuatro CLK sin esperas y retorno1 trasT4;
  seis corrupciones de observador, dos mutantes de cadencia y uno de READY.
- Lint estricto69 configuraciones aprobado. Fit/STA interno MiSTer aprobado
  en los modelos citados, con los avisos y limites anteriores.

No se suman estos recuentos como porcentaje de fidelidad. Los base_commit de
algunos runners son anclas historicas de oraculos/pares experimentales, no el
commit de todas las fuentes compiladas; los hashes del snapshot identifican
esas fuentes. only_RTL_changed del recibo de fases describe el modulo sustituido
entre los dos miembros del experimento de cabecera, no el diff de esta rama.


Seguimiento de compatibilidad de bancos: los controles negativos de
check_unnormal_zero.py y check_unnormal_exact_pc.py se adaptan a operand_a_raw/
operand_b_raw/operation_mode/precision_mode. Se conservan los defectos inyectados
y esperados numericos; no hay otro cambio RTL ni nuevo fit. Pasan130064 kernel/
9504 secuencias con7 mutantes, y85824 kernel/13824 secuencias/9408 bytes con11
mutantes; ambas bases anteriores se rechazan. Los recibos legacy y el cierre
compatibility enlazan este seguimiento con el commit de implementacion989340d.
