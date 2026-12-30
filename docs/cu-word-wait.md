# WAIT/BUSY de FLDCW, FNSTCW y FNSTSW

Se corrige la contribucion de las tres transferencias CU de dos bytes a BUSY/B
del frontend integrado. La base `8229417cd6277ae1443e6a1b69412d696c93ece3`
podia mantener una instruccion admitida sin terminar con BUSY inactivo.
El cierre es funcional en el perfil serializado del proyecto, sin afirmar
temporizacion de silicio ni el solapamiento completo CU/NEU.

## Fuente y limites de la deduccion

El [iAPX86/88 User's Manual de Intel, agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/)
describe BUSY/WAIT y sincronizacion de accesos en S-23. S-39 define FLDCW y su posible interrupcion al
exponer flags; S-40 define los dos guardados. Se revisan visualmente S-39/S-40 del original previamente
registrado, PDF722/723; S-23 conserva su revision anterior. Custodia y hashes en el recibo de fuentes. Las
citas nuevas usan la pagina del archivo. No se importa material ni codigo externo.

Deduccion: WAIT no debe continuar mientras queda una palabra por transferir
o su efecto CU por aplicar. No se deducen relojes minimos, flancos originales,
ni una nueva respuesta de bits reservados. Se conserva el snapshot del banco
para FNSTCW/FNSTSW: el B activo del transporte no sustituye el B capturado.
El instante nativo de esa captura sigue requiriendo contraste; los casos DOS
guardan datos brutos sin imponer ese valor como respuesta del chip.

## Cambio

El frontend reconoce la transaccion CU por sus flags y longitud ya capturados.
La mantiene en BUSY/B desde admision hasta respuesta final, cubriendo captura,
transferencia y efecto arquitectural. Una respuesta diagnostica retenida no
prolonga esa contribucion; IR pendiente sigue reteniendo BUSY por su cuenta.
No se agregan registros, estados o esperas artificiales. El pin conserva la
subida CPU de muestreo. No cambian acuses, READY, RQGT, contenido de la palabra,
punteros, control de excepciones ni validacion de cabecera.

FLDCW utiliza los dos bytes del dummy CPU capturado una sola vez: no adquiere
el bus ni relee memoria. Un FLDCW sin pausas puede terminar antes de que se
observe un pulso de BUSY; el banco no exige fabricar dicho pulso. Los stores
escriben exactamente dos bytes con bancos8086 o ciclos8088 correctos y acuse
posterior a T4. FNINIT conserva la cancelacion logica y drenaje ya existentes.

## Pruebas propias

`pin_cu_word_tb` reutiliza helpers GPL-3.0-or-later de `pin_context_control_tb` de la base
y prepara estados conocidos con FLDENV. Por configuracion prueba42 recorridos
normales y20 cancelaciones:248 casos entre8086/8088 y8/12 pasos de servicio/CLK.

- Quieto, flags registrados enmascarados y pendiente canonico; FLDCW
  desenmascara con ambas IEM o vuelve a enmascarar IR retenido. WAIT y su salida
  comprueban INT independientemente de la nueva contribucion BUSY.
- Destinos pares e impares con wrap20 bits; memoria modificada despues del
  dummy demuestra captura FLDCW y datos de store independientes del dummy.
- Pausa tras admision, tras capturar FLDCW antes de aplicar CW, READY en stores,
  ultimo ciclo completado con retirada pausada y respuesta retenida. Dos FLDCW
  adicionales por configuracion ejecutan sin detener el servicio.
- FNINIT desde prefetch antes de grant, con READY detenido en ambas mitades y
  tras fin fisico, o FLDCW antes/despues de captura. La FLD1 siguiente conserva
  cola, punteros nuevos y cinco limbs antes/despues del drenaje antiguo.

El frontend exacto de la base falla por BUSY/B ausente.570270 comprobaciones
(100627/145555/131884/192204) y nueve mutaciones rechazadas: BUSY o B omitidos,
liberacion antes de CW, retencion hasta consumir respuesta diagnostica, releer
dummy, contaminar snapshot FNSTSW con B activo, acuse temprano, ignorar READY
y no cancelar paquete. Un decoder separado revisa62 ventanas/configuracion
usando pines, estado visible, respuestas y marcadores, sin identificar un flanco
interno del 8087 original.

El backend de bytes agrega12 fallos: cada instruccion, ambos bytes y ambas
alineaciones. No cambia CW, flags o punteros; conserva prefijo escrito, reporta
fallo de transporte y exige FNINIT para salir de cuarentena. No inventa una
excepcion8087. Este fallo del backend es una interfaz del proyecto, no un pin
de error del 8087. Pasan1197 casos de integracion y13 mutantes de memoria.

Regresiones adicionales:168 contextos,160 colisiones anteriores,74 comandos de
pines por ancho,458752 comprobaciones de cabecera, tracking y69 tops de lint.
Comparadores mantienen247 intervalos impares/143 historicos a4 CLK y retornos
a1 tras T4, incluidos17 rechazos/ancho. Son medidas digitales propias.

## Observaciones futuras y pendientes

El grupo UWT de P87ALL agrega16 muestras por instruccion,48 total, con CW
completamente enmascarado y WAIT del recolector. Stores capturan palabra y
centinela; FLDCW queda en el entorno posterior. PIT se lee sin reprogramarlo;
no se predicen ciclos, MHz ni B reservado/nativo. Se conservan todas las
entradas e IDs anteriores. Version `0A8A031A1F519B0A`:21795 genericas mas1072
BCD,53 modulos/22867 filas, en `build/cu-word-suite/P87DOS.zip`, fuera de Git.

Permanecen temporizacion original, captura nativa B, FNDISI/BUSY, FNSTENV
pendiente, restauracion remascarada, flanco FNINIT, CU/NEU concurrente completo,
host/reset y validacion fisica. No hay FPGA objetivo concreta, fit, bitstream,
ocupacion o MHz nuevos. CI agrega el runner; ejecucion remota no afirmada.
Recibos: `evidence/cu-word-*.json`, con herramientas, fuentes y logs por hash.

    python tools/check_cu_word_wait.py --iverilog-bin PATH --output build/NEW
