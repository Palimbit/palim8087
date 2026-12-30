# FPREM: preparacion registrada y margen MiSTer,2026-11-17

Base b08592f437dfd24e7c53d8d53a697eaa97c4f5e5. Solo el8087 implementado con interfaz
digital; no CPU anfitriona, perifericos ni core completo de PC. MiSTer/DE10-Nano, Cyclone
V5CSEBA6U23I7.

## Cambio y fidelidad

La ruta ajustada anterior pasaba de operand_a hacia response_data de FPREM,
combinando ceros iniciales, desplazamientos, exponentes y respuesta especial.
Se capturan ambos operandos80, tags, CC/mask, DM/UM y ceros iniciales al aceptar.
PREPARE registra el normalizado y exponente efectivo; DISPATCH selecciona la
misma politica anterior antes de reducir o responder. REDUCE/NORMALIZE conservan
sus valores1/2; IDLE sigue0. La codificacion de estado se amplia a3 bits para3/4.

Hay **dos pasos internos habilitados mas en todos los caminos**, incluidos
cero, NaN, excepcion previa y unsupported. No son dos CLK originales ni un
calendario de instruccion nuevo. No cambian dominios, pasos parciales63, datos,
D/U/I, historia CC bruta/conocida, tags, excepciones ni acuses. Las guardas,
operandos y modos usan los campos capturados; pause e INIT conservan prioridad.
El cero conserva el contador de ceros iniciales64 propio de FPREM, no el63 del
otro kernel aritmetico. Las respuestas unsupported siguen siendo diagnosticos
del proyecto, no excepciones nativas que completen la ISA.

Solo cambia remainder.sv entre80 RTL; los otros79, incluidos aritmetica/bus,
son identicos a la base. Las87 referencias de verification no cambian. No se
importan algoritmos, ROM, microcodigo, pruebas o respuestas externas. Todos los
cambios son GPL-3.0-or-later originales. Las contradicciones software/silicio y los limites
originales de FPREM permanecen abiertos como en remainder-partial/denormal.md.

## Medidas internas, misma fuente

Quartus Prime Lite21.1.0 Build842, palim8087_pin_slice y puertos virtuales;
Slow1100mV100C/Fast1100mV-40C. No assembler, bitstream ni programador.

| Instantanea | Servicio MHz | ALM fit | Registros | M10K | Slow setup/hold ns | Fast setup/hold ns |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Base b08592f | 48 | 9394 | 5180 | 2 | +0.493 / +0.249 | +11.935 / +0.118 |
| FPREM preparado | 48 | 9391 | 5440 | 2 | +2.014 / +0.258 | +12.439 / +0.122 |
| Misma fuente, otro ajuste | 50 | 9420 | 5440 | 2 | +1.173 / +0.253 | +11.501 / +0.118 |

Ambos objetivos internos pasan en los dos modelos medidos. A48 MHz se gana1.521 ns
de peor setup respecto a la base, con3 ALM menos y260 registros mas. A50 MHz
hay otra colocacion/optimizacion, no otra ISA ni mas precision. Registros incluidos
en la ocupacion ALM; memoria logica1664 bits. No comparar directamente con LE/M9K
del antiguo Cyclone IV ni llamar a esta cifra tamano final de todo el8087.

La ruta mas ajustada ya no es FPREM: en48 MHz va de tracker:command_modrm[3]
a arithmetic:dominant_raw_exponent[8]; en50 MHz, command_modrm[6] a
arithmetic:b_significand[31]. La siguiente limitacion es control/seleccion y
su distribucion, no una regla numerica por corregir. Los margenes pueden variar
al integrar un consumidor; no se agregan falsos/multiciclos para ocultar rutas.
Los avisos completos se conservan, incluida la sugerencia M9K heredada que
Quartus adapta a M10K y la ausencia de asignaciones I/O fisicas en este probe.

## Objetivos externos8/10 MHz

48 y50 MHz son relojes internos de servicio, **no la frecuencia del8087 historico**.
Las relaciones de flancos ensayadas equivalen nominalmente a:

| Servicio | Perfil8 MHz | Perfil10 MHz |
| --- | --- | --- |
| 48 MHz | 6 pasos/periodo,2/4 | 24 pasos/5 periodos, cinco fases |
| 50 MHz | 25 pasos/4 periodos | 5 pasos/periodo,2/3 |

Se conservan los perfiles48 y se anade50 como opcion de integracion; el runner de
medida mantiene su default48 para reproducir las tandas anteriores. La placa
MiSTer tiene entradas50 en el QSF consultado en lectura; no se conecta ni programa
hardware en esta fase. El patron50/8 es (2,4),(2,4),(2,4),(2,5); se ensayan sus
cuatro fases iniciales, ambos anchos8086/8088 y READY libre/variable.

Los bancos sinteticos comprueban el espaciado de enables y el orden publico del
bus; la escala de tiempo del simulador no mide MHz electricos ni sustituye PLL/CDC.
Retorno1 CLK despues deT4, cabecera completa antes de payload y acuses posteriores
se mantienen. Los calendarios originales por instruccion/datos, WAIT/TEST,
flanco nativo FNINIT, placa e integracion de cada PC siguen sin cualificar.

## Pruebas y limites de evidencia

- Kernel33064 vectores y10309 secuencias integradas:1075033 checks.
- Comparacion simultanea de RTL anterior/nuevo sobre33064 vectores:659795 checks,
  todos los bits de respuesta iguales y delta exacto+2 pasos habilitados. El viejo
  kernel se toma de b08592f y solo se renombra el modulo para coinstanciarlo.
  Es equivalencia sobre este corpus del proyecto, **no formal exhaustiva ni silicio**.
- 11 perfiles literales independientes,66 solicitudes/3872 checks; pausa en las
  dos etapas,22 cancelaciones/22 recuperaciones y cinco mutantes rechazados.
  Incluye q2/historia CC, D previa, D+U, tiny/U, NaN, empty, infinito y -0.
- Parcial7232 kernel/4928 contextos,8 mutantes; normales96 cadenas/3880 instrucciones.
- Canonico D13968 kernel/13968 contextos,8 mutantes;252 cadenas/11544 instrucciones,
  tres mutantes de continuacion/historia. NaN/C2 conserva18432+8064 casos y8 mutantes.
- Pines:6144 escenarios/18432 comandos en64 configuraciones acumuladas de los
  dos corpus (parcial y D). A48 son12 por corpus; a50 son20 por corpus, incluidas
  las cuatro fases50/8. Los controles previos fallan por respuesta funcional.
- Lint estricto69 configuraciones; dos fits/STA MiSTer segun tabla, ambos PASS interno.

Los fixtures numericos y sus ciclos antiguos no se reescriben. remainder_tb recibe
PREPARATION_EDGES=2 explicitamente para el kernel nuevo; default0 retiene el
contrato de un kernel historico. Los negativos de referencia anterior se ejecutan
por contexto o con el contador correspondiente, sin convertir una diferencia de
latencia en una supuesta deteccion de error numerico. El watchdog de servicio140
permite la cota previa mas los dos pasos nuevos y no sustituye el esperado exacto.

Cada recibo fija el snapshot real. Los bancos48 y50 fase0 preceden las extensiones
posteriores del selector de reloj/fase del runner; la fuente RTL, bench derivado,
fixtures y perfiles ejecutados se conservan por hash. Las diferencias del runner
se explicitan, no se atribuye retrospectivamente la ultima version a esos recibos.
La prueba comparativa tuvo un primer fallo de compilacion por el nombre reservado
before en su instancia auxiliar; se conserva el log y se usa baseline_dut. No fue
un fallo de resultados RTL ni se debilito una expectativa para superar el banco.

La salida queda en <builds>/palim8087-remainder-prep-20261117/build. La campana
DOS30FB409E9289F8D1/43743/98 permanece sin cambios ni nueva ejecucion fisica. Los
recibos remainder-preparation fijan resultados/fuentes y las limitaciones de esta
fase.
