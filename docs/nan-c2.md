# NaN de FSCALE y C2 en FPREM,2026-11-06

Se reconsulta visualmente el original registrado de Intel iAPX86/88 agosto1981,
S-79 tablaS-32. La [pagina del archivo Intel](https://bitsavers.trailing-edge.com/components/intel/8086/)
presenta ese manual. No se adquiere otra copia ni se importa el documento.
No se usa una FPU posterior, microcodigo traducido ni una medicion PCS86.

## NaN canonicamente codificado en FSCALE

Se admite exponente32767, bit entero1 y fraccion no nula, con tagSPECIAL.
Puede estar en ST1 frente a ST0 normal finito coherente, en ST0 con ST1 normal
finito dentro del dominio de factor ya admitido, o en ambos registros.
Con I enmascarada se propaga el NaN de mayor magnitud ignorando signo, sin
forzar un bit quiet ni redondear su payload. Con I sin mascara no se escribe
ST0. Todos los NaN de este8087 producen I: no se presupone la division de una
FPU posterior entre NaN quiet/signaling. PC/RC no modifican el payload.

ZERO conserva su atajo por etiqueta antes de RAM e I. EMPTY conserva su
ruta anterior; EMPTY/SPECIAL, D, pseudoencodings, infinito emparejado con NaN,
y empate de magnitud con signos opuestos permanecen fuera. No se deduce una
prioridad nueva entre excepciones ni se amplian factores indefinidos.
Se leen los dos operandos solo despues de las guardas; el selector opera sobre
copias capturadas. El resultado usa las cinco escrituras existentes y sus
respuestas antes de publicar tags/flags. ST1/TOP/CW/DP se conservan.

## C2 definido para algunas respuestas I de FPREM

S-79 exige real indefinido y resto completo cuando el dividendo es infinito
o el modulo es denormal/unnormal. Tras las prioridades ya seleccionadas,
I enmascarada publica ese resultado y C2=0 conocido. C3/C1/C0 conservan sus
bits brutos y pierden cualificacion; no se inventa un cociente para ellos.
El RTL previo conservaba C2=1: la reproduccion da SW2401 frente a2001.
Tambien fallaba la cualificacion incluso cuando el bit bruto ya era cero.

No se extiende esa fila a un divisor cero aislado, EMPTY ni NaN. D sin mascara
conserva su preexcepcion y CC previo. I sin mascara no escribe el resultado
ni C2; sigue la politica previa de CC bruto sin calificar. No se corrige D/I
por deduccion de este unico bit. El nucleo describe el C2 del resultado I;
el secuenciador suprime esa publicacion cuando I no esta enmascarada.

## Evidencia y limites

La matriz de contexto propia prueba18432 casos FPREM y8064 FSCALE, todos los
TOP, dieciseis CC previos, mascaras I/D, PC/RC, IEM y carga util completa de
los ocho registros. Comprueba respuestas retenidas/pausas, escritura exacta
solo de ST0 y FNINIT antes de metadata o durante escritura parcial, seguido
de un valor nuevo que debe sobrevivir. El RTL anterior falla en ambos
dominios; ocho mutaciones compiladas fallan por asercion, sin timeout como
criterio. La auditoria de33064 inputs FPREM identicos permite solo160 cambios
de condition_mask0 a4, siempre I/indefinido en la fila documentada.

Desde pines se prueban128 contextos por ocho perfiles8086/8088,3/5 o24/5,
READY libre/variable:1024 casos y3072 comandos FNINIT/FRSTOR/operacion.
Se comprueban todos los payloads, CC bruto y cualificacion, punteros, primera
palabra CPU reutilizada y bus devuelto1CLK despues de T4. No son MHz/ciclos
originales ni evidencia electrica. Ningun RTL de bus o acuse cambia.

La campana acumulada agrega7680 observaciones sin respuestas esperadas:
RC2 con4608 contextos/CC/TOP/mascaras y SNN con3072 NaN/PC/RC y fronteras D.
Se reutilizan solamente inputs de los contextos, descartando resultados,
C2 y flags esperados antes de producir los COM. IEM1, sin WAIT en el cuerpo,
recuperacion acotada. Los empates/D aun excluidos son observacion bruta.
El colector y los paquetes anteriores se preservan; no hay ejecucion fisica.
Se requieren16MB libres para resultados de la campana ampliada.

Reproducir con tools/check_nan_c2.py, tools/check_nan_c2_pins.py,
tools/audit_remainder_c2_delta.py, tools/check_remainder.py, tools/check_scale.py,
las regresiones EMPTY/bus/lint y tools/check_scale_empty_transport.py con
--groups SNN,RC2. Recibos nuevos evidence/nan-c2-*.json; historicos intactos.
FPGA final, fit/STA, recursos, tiempos originales y candidata fiel completa
siguen pendientes.

Aclaracion del control negativo de pines: pins-a/prior-policy conserva el
nucleo FPREM nuevo y sustituye solo el secuenciador anterior; se retiene como
control incremental. El recibo nan-c2-exact-pin-prior recompila adicionalmente
ambos RTL anteriores y verifica todos los demas contra la base Git exacta:
falla en la cualificacion C2 del comando3. El perfil actual pasa. Las matrices
de registro ya rechazaban la base completa en ambos dominios.

Seguimiento de bits: tools/check_scale_nan_bits.py prueba1008 vecinos que
difieren en cada una de las63 posiciones de fraccion, ambos ordenes/signos e
I con/sin mascara. Pasan; dos mutaciones (truncar los32 bits bajos o comparar
incluyendo signo) fallan por payload. Refuerza la misma regla documental sin
ampliar RTL ni introducir nuevas preguntas fisicas. Paquete DOS sin cambios.
Recibo evidence/nan-bits-rtl.json; los anteriores mantienen sus snapshots.

Correccion de preparacion DOS,2026-11-06: S-23 exige sincronizar la NEU.
Las recetas actuales son FRSTOR94 -> WAIT -> operacion. Se prueba que la imagen
entrante tiene B/IR claros y todos sus flags enmascarados; WAIT es seguro antes
de la operacion aunque I/D de esta queden sin mascara. No se agrega WAIT despues
de ella. El constructor solo permite esa excepcion de montaje de siete bytes;
el observador ejecutado requiere el WAIT y detecta su sustitucion por NOP.
Los paquetes anteriores de seis bytes no deben usarse para contraste fisico;
se conservan inmutables como historia de construccion/simulacion. La nueva
campana conserva IDs e inputs, con CRC/codigo recompilados para la sincronizacion.

Seguimiento2026-11-06: la [pareja canonica desnormal/NaN](scale-denormal-nan.md)
ya distingue D previa y D+I tras enmascarar D. Su orden se mantiene inferido,
pendiente de chip. Las restantes combinaciones D y las codificaciones no
canonicas conservan sus limites; los recibos de esta etapa no se reescriben.
