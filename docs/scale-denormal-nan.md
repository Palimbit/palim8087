# FSCALE: desnormal y NaN,2026-11-06

Se integra una pareja acotada: un desnormal canonico no nulo y un NaN canonico,
ambos con tagSPECIAL, en cualquiera de los dos ordenes. No depende de RC/PC/IC.

| D | I | Respuesta seleccionada |
| --- | --- | --- |
| Sin mascara | Cualquiera | D previa; no I nueva, ni escritura |
| Enmascarada | Sin mascara | D+I previas; no escritura |
| Enmascarada | Enmascarada | D+I; NaN original con sus80 bits intactos |

El [manual Intel iAPX86/88 de agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/),
S69/S80, documenta que D enmascarada convierte en un area de trabajo y continua;
S73/S79 define I y la propagacion del NaN. Las tablas no fijan explicitamente
la prioridad simultanea. Se selecciona D antes de I como **inferencia** del
[analisis original del chip de Ken Shirriff](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html),
que describe el procesamiento de desnormals antes de comprobar NaN. Esa
inferencia aun necesita contraste independiente con el8087 fisico. Se registro
la nueva exposicion al microcodigo mostrado; no se copio ni tradujo codigo,
ni se abrieron ROMs/repositorios enlazados.

La conversion de trabajo no cambia ST1. El NaN final sustituye solo ST0 tras
sus cinco escrituras/respuestas, conservando payload y signo sin quiet-bit ni
redondeo. D/I sin mascara no escriben RAM. TOP/CW/DP y los otros siete registros
permanecen intactos; IP/opcode avanzan. CC bruto se conserva sin calificar.
ZERO/EMPTY mantienen su barrera de admision. Solo cambia numeric_slice; ningun
RTL de bus, acuse ni estado de transporte se modifica.

El corpus propio contiene20992 contextos:72 parejas D/NaN y10 fronteras por256
controles, con ambos signos, tres payloads de cada clase, I/D/PC/RC/IEM/IC y TOP
circular. El banco verifica los ocho registros completos, flags y pendientes,
pausas/respuesta retenida y seis cancelaciones FNINIT de la nueva ruta:
escritura parcial, antes de D y antes de I, en ambos ordenes. La base exacta
0af4913 y ocho mutaciones compiladas se rechazan por asercion. El primer intento
no detectaba la mutacion J=1 porque el caso tenia fraccion cero; se conserva
ese fallo y se refuerza la frontera con fraccion no nula. No se cambio RTL para
hacer pasar ese control.

Por pines se prueban96 contextos en ocho perfiles continuos8086/8088,
servicio3/5 y24/5, READY libre/variable:768 casos y2304 comandos, con FRSTOR y
primera palabra CPU capturada antes de operar. Todos los perfiles de un mismo
ancho conservan orden fisico y retorno1CLK tras T4. Son medidas del banco propio,
no latencias originales. Las ondas se conservan comprimidas sin perdida.

La auditoria frente a0af4913 exige77856 vectores primitivos identicos y12320
inputs integrados iguales: solo32 respuestas antes excluidas pasan a NaN+D+I
con D enmascarada. Las matrices de C2/NaN, infinitos,63 bits NaN, EMPTY/ZERO,
bus y lint se ejecutan con la fuente nueva; se conservan los recibos anteriores.

El paquete PCS86 **3B663234FE6D85E5** permanece byte a byte igual:37743 filas,
86 modulos y una sola campana acumulada. Ya contiene96 observaciones D/NaN
(SNN casos120/121 y variantes D sin mascara), IEM1,IC0, PC24/53/64, todos RC,
ambas mascaras y ordenes, NaN positivo y minimo desnormal positivo. Esta parte
nativa no barre todos los payloads/signos/IC del corpus RTL. Se comprueban los
7680 inputs SNN/RC2 y los bytes del colector/paquete existente. Se conserva
FRSTOR94 -> WAIT -> operacion sobre cabecera quieta; no hay WAIT posterior a la
operacion potencialmente atrapante. No hay resultado numerico original ni
ejecucion PCS86. La reserva de salida sigue siendo16MB.

Fuera de cobertura: D con otros companeros, SPECIAL/EMPTY, unnormal general,
J=1 con exponente cero, NaN/J=0, pseudo-infinito, empates NaN de signo opuesto,
latencias originales y FPGA final/fit/STA. Esta ampliacion no cierra esos casos
ni convierte el proyecto en una candidata fiel completa.

Reproduccion: tools/check_scale_denormal_nan.py,
tools/check_scale_denormal_nan_pins.py y tools/audit_scale_denormal_nan.py;
recibos evidence/scale-denormal-*.json y campanas anteriores enlazadas.

Seguimiento FPREM2026-11-06: F128711FF1673AC2 amplia la campana a38751
filas/88 modulos y es la version vigente para la futura recogida fisica.
Los bytes del paquete3B663234FE6D85E5 se conservan como evidencia anterior.
