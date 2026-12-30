# Ocupacion inicial en SiDi clasica

La [medida actual con bus digital](current-resources.md) es20580 LE/dos M9K;
las cifras siguientes conservan exclusivamente su alcance historico.

Referencia historica: las cifras siguientes pertenecen a sus instantaneas
registradas; no miden el conjunto actual de bus/transporte. No hay una nueva
sintesis en la fase de colisiones FNINIT/WAIT. Ver [estado global](global-status.md).

## Decision vigente e instantaneas de compactacion

SiDi queda descartada como destino y se preve una FPGA mayor, aun por
concretar. E22 se conserva solo como referencia reproducible; no es un limite
que autorice recortar precision, excepciones o instrucciones. La prioridad
vigente vuelve a completar el 8087. Ninguna cifra incluye CPU ni core de PC.

FSCALE sustituye 67 desplazamientos condicionales por siete etapas con sticky;
FRNDINT y FPREM sustituyen contadores encadenados por seleccion binaria de
ceros iniciales. Son transformaciones exactas para los datos de 0/1, sin
cambiar estados ni latencias de esas rutas. Los atajos de etiquetas FSCALE
y la salida de overflow FXTRACT/FPTAN son cambios funcionales separados.

| Instantanea | LE de sintesis | LE tras fit | Resultado |
| --- | ---: | ---: | --- |
| Base `7d6fa46` | 22688 | No completo | Excede E22 |
| FSCALE y FRNDINT compactos | 17262 | No ejecutado | Medida intermedia |
| Ademas FPREM compacto, detector de cero original | 16373 | 16258 | Cabe; slow setup -19.090 ns a 48 MHz |
| Instantanea con detector de cero de dos bits equivalente | 16430 | No repetido | Solo sintesis; no timing nuevo |

La reduccion de sintesis frente a la base es de 6258 LE, aproximadamente 27.6 %.
Aquella instantanea retiene3192 registros y1664 bits de memoria, sin DSP.
No se confunden instancias de RAM inferidas por map con M9K fisicas del fitter.
El fit intermedio requiere dos M9K; slow hold +0.434 ns, fast setup +3.247 ns
y fast hold +0.179 ns. Su resultado global es negativo por setup, no por area.
No acredita la cadencia original ni la implementacion completa en otra FPGA.
Las instantaneas y sus hashes permanecen diferenciadas en la evidencia; no se
atribuye el fit intermedio a unos bytes de RTL posteriores.

Los datos que siguen corresponden a la etapa historica anterior.

Medicion del 2026-10-29. Se usa el Cyclone IV E
EP4CE22F17C8 de las pruebas E22 previas. La [documentacion del disenador](https://github.com/ManuFerHi/SiDi-FPGA/wiki)
distingue SiDi clasica EP4CE22F17 de SiDi128 Cyclone 10 LP. Estas cifras son
para la primera; no se ha medido SiDi128 ni una maquina completa.

Quartus Prime Lite 21.1.0 Build 842, puertos de datos virtuales, reloj de
servicio solicitado de 48 MHz, sin assembler ni programador. Solo se comprueban
trayectos internos del reloj de servicio, no presupuestos de entrada/salida.

| Bloque aislado | LE de sintesis | LE tras fit | Registros | M9K requeridas | Resultado |
| --- | ---: | ---: | ---: | ---: | --- |
| Nucleo integrado `7d6fa46` | 22688 | No hay fit completo | 3192 | 2 | No cabe en 22320 LE |
| Tangente Q128 experimental `7d6fa46` | 10959 | 10968 | 1625 | 0 | Cabe aislada; falla setup a 48 MHz |
| Normalizacion serie de coordenadas | 598 | 598 | 208 | 0 | Fit y timing interno a 48 MHz correctos |

El nucleo incluye control, registros, contexto, cargas, aritmetica y las
instrucciones actualmente integradas. No incluye CPU, perifericos, adaptador
de bus ni calculo numerico FPTAN. 22688 LE son aproximadamente el 101.65%.
El fitter informa ademas 22916 nodos combinacionales frente a 22320 y termina
con errores 170011/171000. Las dos M9K son un requisito del intento de fit,
no prueba de una colocacion terminada. No hay resultado temporal del nucleo.

El prototipo Q128 no es la implementacion numerica original ni representa
el coste definitivo de FPTAN. Sus holguras internas son: slow setup -23.484 ns,
slow hold +0.434 ns, fast setup +1.308 ns y fast hold +0.178 ns.
No deben sumarse las areas aisladas como si fueran una composicion medida.

El nuevo empaquetador serie obtiene slow setup +1.818 ns, slow hold +0.455 ns,
fast setup +12.534 ns y fast hold +0.187 ns. Aun no esta conectado a FPTAN.
Estos datos tampoco acreditan tiempos originales del 8087 ni una placa.

Como orientacion para trabajo posterior, la jerarquia de sintesis atribuye
5346 funciones combinacionales a FSCALE, 3681 a aritmetica, 3498 a FPREM y
2470 a FRNDINT. Son funciones combinacionales jerarquicas, no LE de bloques
independientemente ajustados. La arquitectura actual conserva varias rutas;
habra que compartir calculo y conversion sin eliminar funciones historicas.

Se retienen las advertencias de RAM, puertos constantes, I/O sin presupuesto,
clk sin pin explicito, LogicLock y truncado del periodo. Las salidas
`passed=false` del nucleo y del prototipo son resultados negativos esperados
de las medidas, no se ocultan ni se transforman en aprobaciones.
Los recibos identifican fuentes, herramientas, restricciones, informes y
recetas de timing. El HDL del nucleo medido no se ha modificado en esta fase.
Quartus anadio `LAST_QUARTUS_VERSION` a los QSF que llegaron a timing. Se
retiene ese archivo y un derivado sin esa anotacion, cuyo hash coincide con
la entrada registrada antes del fit. La herramienta ahora guarda la entrada
original antes de ejecutar Quartus y distingue su hash del archivo final.

La cifra de 895 LE y una M9K sigue siendo solo el control/cargas historico.
Los recursos de una candidata completa y el encaje junto a cada PC siguen
pendientes. No se han cambiado cores de maquinas ni se ha generado bitstream.
