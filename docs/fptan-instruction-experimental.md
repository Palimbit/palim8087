# FPTAN: precision e integracion experimental de instruccion

La [extension de ceros con signo](fptan-signed-zero.md) agrega -0 al perfil
experimental, conservando signo de Y y sin P nueva. Los contratos y recibos
anteriores mantienen su alcance historico; el contraste nativo sigue pendiente.

La [extension tiny y correccion visual del dominio](fptan-tiny-normals.md)
amplia el perfil hasta el menor normal positivo y confirma +0 como extremo
documentado. Las cifras/recibos anteriores conservan su alcance historico.

La [revision de referencia y recuperacion](fptan-reference-limits-and-recovery.md)
descarta E8087 como gold de pila y comprueba las secuencias de limpieza,
pendiente y P acumulada del camino opt-in, sin cambiar RTL.

El perfil numerico ya se conecta al laboratorio de instrucciones mediante
`EXPERIMENTAL_FPTAN=1`. El valor por defecto de palim8087_numeric_slice sigue
siendo 0: **no se activa FPTAN numerico en la configuracion ordinaria**.
El wrapper palim8087_numeric_fptan_slice selecciona explicitamente la opcion.
La misma opción se propaga al adaptador digital de pines. El banco
conjunto observa FPTAN y FYL2X desde ESC y FRSTOR en los dos anchos de bus.
[Regresión desde pines](fyl2x-power-two.md).

## Evidencia de precision

Se obtienen 384 respuestas nuevas de la pareja E8087/E8087.LIB 1.3: ocho
angulos (+0, pequenos y de reconstruccion), tres PC, cuatro RC, P con/sin
mascara e IEM en ambas posiciones. El recibo es
`evidence/fptan-precision-observations.json`. Mantiene las demas excepciones
enmascaradas y cada caso parte de la inicializacion de la referencia.

Un manejador guest propio instalado en el vector 16 ejecuta un marcador y
IRET real. No modifica mascaras, flags o registros para recuperar la operacion.
Los marcadores distinguen carga, FPTAN y captura/extraccion posteriores.
Hay 84 llamadas, todas durante FPTAN: angulo no cero, PM=0 e IEM=0. No hay
llamadas con +0. X/Y finales coinciden con el perfil, tambien sin mascara P;
el estado observado indica P para no cero, sin P para +0, TOP=6 y dos tags
validos. Pasan 1934 comprobaciones del instrumento.

Esta captura es posterior al retorno del manejador. **No observa el instante
en que se escriben los registros internos del emulador**, ni cualifica IRQ/IR
fisicos. En particular, no se copian sus bits software IR/BUSY al modelo del
chip. La regla generica de excepcion posterior al calculo procede de Intel:
[Numerics Supplement, julio 1980, S-19/PDF 33](https://ethw-images.s3.us-east-va.perf.cloud.ovh.us/ieee/2/2f/Intel_8086_family_users_numeric_supp.pdf),
inspeccionada visualmente. Se aplica en el laboratorio, sin afirmar tiempos
o nanocontroles originales. Tampoco se demuestra independencia universal
de PC/RC a partir de estos angulos.

## Contrato de instruccion opt-in

Con fuente canonica (+0 con tag cero o normal positivo con tag normal),
destino de push libre y dato dentro del dominio numerico experimental:

1. Se captura ST(0) y se calcula el par X/Y con el bloque contrastado.
2. Se escriben las cinco palabras de Y en el antiguo ST(0).
3. Se escriben las cinco palabras de X en el destino del push.
4. Se publican el tag final y TOP decrementado; P se publica al terminar
   ambos payloads. +0 no agrega P. Los flags anteriores siguen la politica
   sticky del control ya existente.

P sin mascara no cancela el par ni el push: se entrega el codigo de excepcion
del laboratorio tras completar los datos. El control comun registra la
excepcion pendiente y aplica IEM a la salida de interrupcion. WAIT utiliza
ese estado pendiente. Se comprueban estas propiedades del control, no se
confunden con los pulsos o tiempos fisicos de un 8087 real.

Se conserva prioridad de las faltas de pila ya cubiertas: I sin mascara no
escribe resultados; overflow enmascarado empuja indefinido y conserva el
anterior ST(0). Fuente vacia con destino libre e IM=1 sigue sin cualificar.
No se inventa D/U o la politica de operandos de una x87 posterior.

Fuentes especiales, tags/datos inconsistentes, negativos y rangos restantes
siguen rechazados como diagnostico fuera de cobertura. No es la respuesta
arquitectonica atribuida al chip para esos operandos. El seguimiento de
punteros conserva el contrato del laboratorio para intentos NEU aceptados.
El adaptador digital verifica IP y DP en los escenarios seleccionados. Los
tiempos originales y la interfaz eléctrica quedan por medir.

## Validacion RTL

`evidence/fptan-numeric-slice.json` conserva snapshots de fuentes, fixture,
comandos y hashes. El fixture usa los pares/flags observados, con adaptacion
de los ocho TOP fisicos y la regla original de excepcion posterior.

- 3072 combinaciones: 384 referencias por los ocho TOP.
- 714855 comprobaciones, con los ocho payloads inspeccionados por caso.
- Pausas, respuesta retenida, cambio RC desde CU durante la primera escritura,
  punteros de instruccion/operando y rechazo de notificacion prematura de P.
- Rechazos de dominio y recuperacion sin FNINIT; cancelacion mediante FNINIT
  durante calculo y durante cada region de escritura, con recuperacion.
- Seis fallos deliberados detectados: P prematura, Y incorrecto, destino del
  push, P sin mascara ignorada, P agregada a cero y falta de cancelacion hija.
- Pasan tambien tangent_stack_tb y numeric_slice_tb con la opcion por defecto
  desactivada. La revision estatica global pasa sus 38 configuraciones,
  incluyendo el wrapper experimental y el top ordinario.

Las pruebas parten de flags limpios. Mascaras cambiadas durante una operacion,
otros estados pendientes, recuperaciones complejas y casos especiales no se
promueven a cualificados por esta tanda. No se mide area, frecuencia o ciclos
originales; los contadores siguen siendo pasos del laboratorio.

## Reproduccion y siguiente paso

Con salidas nuevas bajo build y las dependencias locales documentadas:

```text
python tools/probe_fptan_precision.py --output build/fptan-P-repeat.json
python tools/check_fptan_numeric_slice.py --iverilog-bin <iverilog-bin> --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --observations build/fptan-P-repeat.json --output build/fptan-instruction-repeat
```

El primer comando ejecuta los originales privados fijados/escaneados en el
entorno entero controlado; el segundo usa solo el recibo numerico y RTL.
Codigo y manejador guest son GPL-3.0-or-later originales. No se redistribuye software
Intel ni se copian ROM, instrucciones o algoritmos aritmeticos del binario.

Siguiente: especiales/operandos restantes, vacio enmascarado, control/contexto
pendiente y contraste fisico antes de activar por defecto o declarar FPTAN
completa. La campana P87ALL y su entrega permanecen sin cambios.
