# FLDENV/FRSTOR: sustitucion de estado y fronteras de publicacion

Se amplia la validacion de las dos instrucciones desde la base
`25f632784b3ea6f1eb2511b8a1ba6e2312c2647e`, manteniendo todo el RTL y sus
acuses. El dominio admitido incluye entorno quieto y pendiente canonico;
las imagenes activas, IR aislado o B/IR remascarados siguen fuera del perfil.
No se presenta ese rechazo como una respuesta del 8087 fisico.

## Fuente y regla funcional

El [iAPX86/88 User's Manual de Intel, agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/),
S-40/S-41, describe FLDENV como recarga de14 bytes de entorno y FRSTOR como
recarga del estado completo de94 bytes. Explica la reaccion al nuevo estado al
terminar, incluidas excepciones segun flags, mascaras e IEM. Las figuras S-18/S-19
definen palabras, TOP y orden de los ocho registros en memoria. Se reconsultan
visualmente ambos originales; custodia y hashes en el recibo de fuentes.

Deduccion de implementacion: una restauracion admitida sustituye el estado,
incluido un IR anterior, y el entorno nuevo se publica con los punteros cuando
estan completos los datos y, para FRSTOR, las respuestas RAM. La publicacion en
un solo flanco es nuestro contrato interno, no un flanco de silicio identificado.
FLDENV conserva los payloads fisicos; FRSTOR copia los40 limbs segun TOP
entrante, conserva tags fisicos y no normaliza valores ni omite registros vacios.

Se conserva la politica existente: B=IR=0 reacciona a flags/mascaras entrantes;
B=IR=1 se admite con flags vivos sin mascara. Se recalcula pendiente y se borra
actividad NEU previa. B aislado, IR aislado, SW6, reservados de imagen y B/IR
retenidos sin flags vivos siguen acotados. Cargar una imagen remascarada de un
guardado no queda cualificado por haber cualificado su guardado.

## Ampliacion de pruebas propias

Los modos RESTORE_ONLY de los bancos GPL-3.0-or-later existentes ejecutan las instrucciones
D9/DD /4 y el transporte completo; no llaman directamente al selector interno
de publicacion para sustituir el recorrido de instruccion.

- **Palabras:**29852 admisiones, todos los flags64 por mascaras64 y ambas IEM,
  formas quieta/canonica permitidas y ambas longitudes. El estado previo tiene
  flags independientes, IEM opuesta y pendiente variable.9319612 checks,
  incluidos1076 rechazos acotados sin RAM/metadata nuevas.
- **Bytes:**160 admisiones,960 fallos,640 cancelaciones y136 rechazos;
  4308051 checks. Cruza flags vacios, aislados y mixtos, cuatro mascaras,
  ambas IEM,7/47 palabras y direcciones par/impar con wrap. Se pausa despues
  del ultimo byte y ante el publicador, despues de las respuestas RAM.
- **Cabecera:**458752 checks de la tabla de admision existente y cada uno de
  los13 bits reservados. La politica no cambia.
- **Pines:**928 recorridos en8086/8088 a8/12 pasos de servicio por CLK:
  384 admitidos y544 rechazos. Estado anterior quieto/pendiente IEM0/1;
  nuevo quieto, flags enmascarados o pendiente en ambas formas admitidas.
  READY, T4 final, publicador RAM y respuesta retenidos. Decoder separado
  revisa232 ventanas/configuracion, bytes/direccion/bancos, CW/IR/B e INT finales.
  Suman8508968 comprobaciones (1274580/1824340/2202880/3207168).

El primer CW capturado de la CPU se protege cambiando despues esos dos bytes
de memoria: ninguna instruccion puede releerlos. Se verifica imagen completa,
punteros/opcode, TOP/tags,40 limbs y ausencia de escrituras externas. El entorno
anterior permanece hasta el evento apareado de punteros; una respuesta retenida
no prolonga la contribucion BUSY de transporte. IR pendiente conserva la suya.

Los errores de lectura no publican el nuevo estado y conservan el anterior;
son fallos del backend propio, con cuarentena hasta INIT. Antes de recibir toda
la imagen no hay escrituras de payload. Cancelar durante su publicacion puede
dejar celdas parcialmente escritas; INIT vacia tags, sin prometer rollback.
Se prueba tambien cancelar ante el publicador final y conservar un FNENI nuevo,
sin reintento, respuesta o restauracion tardia del contexto viejo.

Once mutaciones de palabras/bytes/cabecera y cinco de pines comprueban
sensibilidad: retener IR o flags antiguos, usar mascaras antiguas, perder IEM,
publicar en cabecera, TOP de payload incorrecto, ignorar READY/error/cancelacion,
releer CW CPU o adelantar acuse de lectura. Las mutaciones que admiten estados
fuera de perfil protegen el limite declarado, no demuestran un rechazo nativo.

## Observaciones acumulativas

RST agrega42 casos DOS: FLDENV/FRSTOR por seis flags aislados y conjunto mixto,
enmascarados IEM0/1 o pendientes IEM1. Cada cuerpo19 bytes carga una imagen
propia, usa dos demoras enteras acotadas y guarda SW/CW con centinela,6 bytes.
No ejecuta WAIT/FNENI dentro de la ventana pendiente. El recolector hace CLEX
antes de su WAIT de limpieza. La demora no certifica finalizacion ni flanco INT;
los resultados se guardan brutos sin imponer IR/B originales ni reglas x87 tardias.

El plan valida42 cuerpos compilados y rechaza ocho corrupciones. El arnes DOS
intercepta toda FPU: comprueba recoleccion, no responde por el 8087.
Version `F8935DCBB99E94AE`:21855 genericas mas1072 BCD,55 modulos/22927 filas.
Todas las21813 entradas anteriores conservan IDs, codigo, CRC y hashes; BCD
no cambia. Paquete `build/restore-suite/P87DOS.zip`, fuera de Git.

Permanecen estados activos/remascarados originales, contradiccion FNSTENV/IR y
FNDISI/BUSY, solapamiento CU/NEU completo, flanco nativo FNINIT y tiempos. Sin
FPGA objetivo concreta ni cambios RTL no hay nueva sintesis, fit, ocupacion, MHz
o bitstream. Los recibos `evidence/restore-*.json` distinguen pruebas actuales y
resultados sinteticos de observaciones fisicas. CI incorpora los runners, sin
afirmar ejecucion remota.

    python tools/check_restore_controls.py --iverilog-bin PATH --output build/NEW
    python tools/check_restore_pins.py --iverilog-bin PATH --output build/OTHER
