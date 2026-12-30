# WAIT de contextos quietos y cancelacion de rafagas completas

Seguimiento2026-11-05: [WAIT/BUSY de CU de una palabra](cu-word-wait.md)
cierra funcionalmente el pendiente FLDCW/FNSTCW/FNSTSW del final de esta fase.

Se corrige BUSY/B durante FLDENV, FRSTOR, FNSTENV y FNSAVE sin excepcion
pendiente. Antes, el frontend podia seguir transfiriendo o publicando contexto
con BUSY inactivo: WAIT podia continuar antes de terminar. Base:
`018a0704ac034ccd72f4fb79e0654c00b934cdb3`, main de palim8087.

## Fuente y cambio

El [manual Intel agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/1981_iAPX_86_88_Users_Manual.pdf),
S-23, describe BUSY/TEST como sincronizacion hasta terminar instruccion y acceso
a memoria. S-40/S-41 exigen esperar despues de las instrucciones de contexto.
Se revisa visualmente S-23 del original ya registrado, PDF706; las demas
paginas conservan su revision anterior. No se deduce un flanco de aborto ni
una latencia exacta de decodificacion.

El frontend compartido agrega a BUSY/B el contexto admitido que todavia no
ha llegado a su respuesta final: transferencia, publicacion FRSTOR y efecto
posterior del guardado. No espera al consumo posterior de la respuesta
diagnostica. Los pines conservan su muestreo en la subida CPU existente.

La contribucion queda fuera del banco que captura el entorno. La imagen
guardada conserva su B anterior; no incorpora el B activo de esta transferencia.
No cambian IR/IEM, cabecera, contenido, estados, READY, RQGT, acuses o efecto
posterior. Los laboratorios numericos internos conservan su contrato; la
correccion pertenece al frontend integrado.

## Banco y sensibilidad

`pin_context_control_tb` adapta helpers propios GPL-3.0-or-later del banco de colisiones
en la base citada. Construye campos y cuarenta palabras de payload distintos,
TOP variable y memoria propia. El scoreboard usa direcciones/bancos y prefijo
escrito de los pines, e inspecciona acuses internos en su flanco de aceptacion.
No hay vectores nativos ni ejecucion de CPU externa.

Cada configuracion ejecuta34 cancelaciones: FRSTOR/FNSAVE, par/impar con wrap,
antes de grant, READY del primer ciclo, ultimo header, primer/ultimo payload,
ciclo siguiente ya anunciado, retirada final pausada y propiedad de peer.
Dos casos FRSTOR cancelan tras devolver el bus mientras aun publica payload.
DB E3 y la siguiente FLD1 estan realmente prefijadas. FLD1 se ejecuta antes
de drenar el ciclo antiguo/devolver el peer; sus cinco limbs se inspeccionan
antes y despues. No puede aparecer acuse/respuesta/puntero/escritura RAM vieja
que destruya el estado nuevo. FNSAVE conserva exactamente su prefijo escrito.

Otros ocho casos/configuracion cubren WAIT de las cuatro instrucciones quietas
y ambas alineaciones. Retienen READY y retirada final: devolver el bus no
puede soltar BUSY/B antes de publicacion/post-efecto. Verifican14/94 bytes,
instantanea anterior y respuesta unica.

Total:168 casos,136 cancelaciones y32 WAIT,8086/8088 a8/12 flancos/CLK.
1712328 comprobaciones (257893/373491/438530/642414). El frontend exacto de
la base falla por BUSY/B ausente antes del primer grant. Siete mutaciones
fallan por assertions: omitir BUSY, omitir B, soltarlos al terminar bytes antes
del post-efecto, ignorar cancelacion, borrar prefetch, acuse temprano e ignorar
READY. Un decoder VCD separado revisa42 ventanas/configuracion con pines,
respuestas y marcadores propios; no identifica aceptacion interna del silicio.

## Regresiones

Los bancos previos comparaban B con la instantanea durante la transferencia.
Ahora exigen BUSY/B explicitamente y siguen comparando todos los otros campos.
El rechazo pausado mantiene B activo hasta retirada logica, validacion completa
y ausencia de payload. Al terminar conserva la comparacion completa.

Los comparadores historicos mantienen commits, datos y estimulos congelados.
`PALIM8087_CONTEXT_BUSY` selecciona solo la asercion de B activo en rechazo
pausado del RTL actual; la base conserva su oraculo original. Hashes del banco
instrumentado y comandos distinguen esos perfiles. No cambia trafico.
Permanecen247 intervalos impares a4 CLK,143 del perfil historico/ancho,
retorno normal1 CLK tras T4 y17 rechazos/ancho a1 CLK. Las variantes lentas
siguen detectadas. Pasan tambien74 comandos/ancho del banco general de pines,
40 mutantes, las160 colisiones anteriores, memoria compartida y tracking.
Lint estricto69 tops, sin exenciones nuevas. No son porcentajes de fidelidad.

## Equipo real y limites

P87ALL agrega64 observaciones CWT:16 muestras por instruccion de contexto,
mascaras completas y WAIT del recolector. Guarda dos valores brutos PIT; no
predice ciclos, MHz ni flanco BUSY. Imagenes/operandos propios, sin modificar el
temporizador. Conserva entradas e IDs previos. Campana `5BBFBC7922BA055C`: 21747
casos genericos mas1072 BCD,52 modulos/22819 filas. Paquete fuera de Git:
`build/context-control-suite/P87DOS.zip`.

FNINIT conserva la politica de retirar publicacion logica y drenar ciclos
anunciados con READY. Estas pruebas protegen ese contrato del proyecto;
**el flanco original de aborto sigue sin determinar**. No se resuelven
FNDISI/BUSY, FNSTENV pendiente, restore remascarado, CU/NEU completo, host/reset,
CPU independiente o electricidad. No hay FPGA objetivo concreta, fit,
bitstream, ocupacion o MHz nuevos. CI agrega el runner; ejecucion remota no
afirmada. Recibos: `evidence/context-control-*.json`.
Queda por analizar separadamente WAIT/BUSY en transferencias CU de una palabra
(FLDCW/FNSTCW/FNSTSW); esta fase no las cualifica.

    python tools/check_pin_context_control.py --iverilog-bin PATH --output build/NEW
