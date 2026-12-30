# FPTAN: normales diminutos y correccion del dominio documental

La [extension de ceros con signo](fptan-signed-zero.md) agrega -0 al perfil
experimental, conservando signo de Y y sin P nueva. Los contratos y recibos
anteriores mantienen su alcance historico; el contraste nativo sigue pendiente.

El perfil experimental admite ahora normales positivos de exponente no
sesgado -16382..-1, hasta `3FFEC90FDAA22168C234`, y +0. Se elimina el limite
artificial -82 del productor numerico. La opcion de instruccion sigue
desactivada por defecto: esto no declara un 8087 completo o cualificado
fisicamente.

## Manual original: lectura visual frente al texto extraido

La pagina S-37/PDF51 de Intel Numerics Supplement, julio1980, muestra
**0 <= theta <= pi/4** para FPTAN. La extraccion pierde las barras inferiores
de los signos; una lectura estricta anterior queda corregida. FPATAN en
esa misma pagina usa desigualdades estrictas y no se cambia su contrato.
S-53/PDF67 enumera I y P para FPTAN y advierte que no comprueba operandos.
El recibo de consulta es `evidence/fptan-tiny-source.json`.

Se inspeccionan visualmente ambas paginas, con el PDF completo solo en RAM
y hash fijado. Tres imagenes temporales derivadas se retiran despues de la
consulta. No se conserva ni redistribuye el manual. El dominio documental
no determina los bits de X/Y, el umbral interno ni el calendario del chip.

La mayor entrada binaria admitida es menor que el pi/4 matematico: no existe
una representacion temporal exacta de ese irracional. +0 no se describe ya
como fuera del dominio de esta edicion. El signo de -0 y las respuestas a
especiales restantes siguen sin cualificar. No se agregan excepciones de
una x87 posterior a entradas que el 8087 no comprueba.

## Nueva observacion numerica

`tools/probe_fptan_tiny.py` fija la campana antes de consultar E8087/E8087.LIB
1.3. Incluye once exponentes sesgados de1 a16300, tres significandos por
exponente, PC0/2/3, RC0..3, PM e IEM; suma64 muestras pseudoaleatorias
reproducibles. Total1648 casos,8255 comprobaciones,396 entradas al manejador
guest durante FPTAN. El recibo es `evidence/fptan-tiny-observations.json`.

En todos ellos X=1, Y conserva exactamente la entrada y aparece P. El menor
normal y sus vecinos no agregan D/U en esta captura. Se comprueban CW, TOP,
tags y fase del manejador propio con IRET, sin modificar mascaras para
recuperar el resultado. No es una captura al entrar al manejador ni una
prueba de IRQ/IR o recuperacion fisica. Son muestras, no un recorrido de
todos los significandos o independencia universal de PC/RC.

## Cambio RTL y modelos

Solo cambia el limite inferior de admision de exponente del productor
experimental:16301 pasa a1. El atajo ya existente k>=64 captura X=1 e Y
literalmente; no entra al producto, escala o ancla estrecha del CORDIC.
Los denormales, pseudo-denormales, unnormals, signos negativos, infinitos,
NAN y angulos superiores conservan el rechazo diagnostico del laboratorio.
Ese rechazo no se atribuye al comportamiento arquitectonico del chip.

El candidato numerico congelado y su pequeno modelo de semilla permanecen
intactos. `verification/fptan_extended_reference.py` los envuelve con el
nuevo contrato de copia para exponentes1..16300. Las constantes y los
controles de reconstruccion no cambian. El secuenciador tampoco necesita
cambios: ya admite tags normales canonicos y publica P tras el par.

## Validacion

- Productor:7602 observaciones software (5954 anteriores mas1648 nuevas),
  48900 vectores de contrato propios (16300 exponentes por tres significandos)
  y63 rechazos; total56565 vectores,909491 comprobaciones. Los48900 no son
  observaciones adicionales del emulador ni del chip.
- Once mutaciones detectadas: las ocho anteriores y restaurar el antiguo
  limite, aceptar exponente cero o perder la copia Y del atajo.
- Instruccion opt-in:4608 vectores,1072128 comprobaciones y seis mutaciones.
  Incorpora192 respuestas tiny seleccionadas, cruzadas con ocho TOP, a las
  384 referencias anteriores. P con/sin mascara, IEM, payloads, etiquetas,
  punteros, pausa y cancelacion mantienen el contrato ya documentado.
- Pasan las regresiones ordinarias tangent_stack_tb y numeric_slice_tb;
  recuperacion384/121728 con cuatro mutaciones; lint estricto38 casos.

Los recibos son `evidence/fptan-tiny-profile.json`,
`evidence/fptan-tiny-instruction.json`, `evidence/fptan-tiny-recovery.json`
y `evidence/fptan-tiny-lint.json`. Conservan fuentes, comandos, fixtures,
herramientas y las entradas consumidas. Los casos de rechazo antiguos
cambian donde ahora se admite el nuevo dominio; la prueba de recuperacion
antes situada en -83 usa infinito para seguir comprobando un rechazo real.

## Reproduccion y pendientes

```text
python tools/probe_fptan_tiny.py --output build/tiny-repeat.json
python tools/check_fptan_software_profile_rtl.py --iverilog-bin <iverilog-bin> --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --tiny-observations build/tiny-repeat.json --output build/tiny-profile-repeat
python tools/check_fptan_numeric_slice.py --iverilog-bin <iverilog-bin> --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --observations evidence/fptan-precision-observations.json --tiny-observations build/tiny-repeat.json --output build/tiny-instruction-repeat
```

La campana DOS congelada conserva su identificador y bytes. La antigua nota
de los casos FPTAN-zero-sign0 que dice fuera de dominio no debe interpretarse
como requisito de esta edicion: es una anotacion documental corregida aqui,
no un motivo para cambiar los datos o la lectura fisica futura. No se afirma
que esta nueva matriz tiny completa este preparada en esa entrega.

Pendientes: especiales/-0, vacio enmascarado con destino libre, controles y
contextos restantes, contraste nativo y tiempos. E8087 sigue excluido como
gold de faltas de pila. No se mide area o frecuencia en esta fase.
