# Campaña DOS acumulada para el PCS 86

Actualización FPREM 2026-12-14. El [plan con dividendo desnormal y divisor normal](../evidence/fprem-denormal-normal-physical-plan-20261214.json) reserva 85 recetas nuevas y reutiliza 58. Quedan 6.098 por consolidar. La colección DOS vigente conserva su identificador.

Actualización FPREM 2026-12-14. El [plan de dividendos diminutos y D con infinito](../evidence/fprem-finite-tiny-physical-plan-20261214.json) reserva 140 recetas, incluidas las 46 diferencias de U del runtime 1.1. Quedan 6.013 por consolidar. La colección DOS vigente conserva su identificador.

Actualización FPREM 2026-12-14. El [plan de pseudoceros e infinito](../evidence/fprem-raw-tiny-physical-plan-20261214.json) añade 60 recetas, ocho de ellas de diagnóstico. Quedan 5.873 por consolidar. La colección DOS vigente conserva su identificador.

Actualización FSCALE con U enmascarada 2026-12-14. El [plan de redondeo gradual](../evidence/fscale-masked-normal-physical-plan-20261214.json) añade 94 recetas, incluidas las cuatro diferencias del runtime 1.1. Quedan 5.813 por consolidar. La colección DOS vigente conserva su identificador.

Actualización FSCALE con operandos normales 2026-12-14. El [plan de salida extrema normal](../evidence/fscale-normal-extreme-physical-plan-20261214.json) añade 104 recetas. Quedan 5.719 por consolidar. La colección DOS vigente conserva su identificador.

Actualización de la palabra extrema de FSCALE 2026-12-14. El [plan de exponente](../evidence/fscale-exponent-word-physical-plan-20261214.json) añade 116 recetas y reutiliza 16 que ya estaban reservadas. Quedan 5.615 recetas por consolidar. La colección DOS vigente conserva su identificador.

Actualización FSCALE de rango 2026-12-14. El [plan de salida de rango](../evidence/fscale-denormal-range-physical-plan-20261214.json) añade 208 recetas, incluidas 16 de diagnóstico con U sin máscara. Quedan 5.499 recetas para consolidar. La colección DOS vigente conserva su identificador.

Actualización FSCALE/FPREM 2026-12-14. El [plan con contextos crudos](../evidence/fscale-denormal-finite-physical-plan-20261214.json) añade 188 recetas para consolidar. El saldo pendiente pasa a 5.291. El identificador de la colección DOS vigente se conserva.

Actualización FBSTP 2026-12-13. El [plan de semienteros](../evidence/fbstp-midpoint-exact-physical-plan-20261213.json) añade 126 recetas para consolidar, incluidas las transiciones de fase con resto no nulo. El saldo pendiente es de 5.103 recetas. El paquete vigente se describe abajo.

Actualización F2XM1 2026-12-13. El [plan de subdesbordamiento](../evidence/f2xm1-endpoint-physical-plan-20261213.json) reserva 120 recetas con ambos valores iniciales de C1. El saldo pendiente de consolidar es de 4.977 recetas. El paquete vigente se describe abajo.

Actualización 2026-12-13. El [plan de logaritmos y FPTAN](../evidence/transcendental-boundaries-physical-plan-20261213.json) reserva otras 485 recetas y localiza 58 de FPTAN ya incluidas. El saldo pendiente de consolidar es de 4.857 recetas. Las sondas especiales de los logaritmos requieren FRSTOR para conservar los bytes, TOP y las etiquetas. El paquete vigente se describe abajo.

Actualización 2026-12-07: [256 recetas PC64 d14](../evidence/fpatan-d14-physical-plan-20261207.json) reservadas junto con las 192 del giro d15 (448 en total), incluidos 64 testigos de primera normalización. Se incorporarán al próximo paquete acumulativo, no al ZIP vigente.

Actualización 2026-12-06: se han reservado [192 recetas de primera rotación
PC64](../evidence/fpatan-first-rotation-physical-plan-20261206.json) que no
existen en el paquete actual, con empates, cortes de los productos y estado
sembrado. Se incorporarán al próximo paquete acumulado antes de probar el
PCS 86. El ZIP vigente permanece intacto.

Actualización 2026-12-04: la nueva división reducida de FPATAN se
puede contrastar con **168 recetas ya incluidas**, TBI00 (88), ATU00
(32) y APC00 (48). Coinciden todas con E8087 1.3, 128 PM=1 y 40 PM=0.
No se necesita generar otro paquete ni repetir la preparación del PCS86.
[Alcance de FPATAN](fpatan-reduced-short.md). Además se identifican
72 recetas del [perfil PC24 34–63](fpatan-pc24-middle.md), total 240
recetas para ambas guardas, sin cambiar el paquete P87ALL. La nueva
frontera 33 añade 24 casos ya presentes: 264 en total, sin regenerar.

Paquete vigente **7C727934DB7EA379**, 49.897 filas en 125 módulos.
Añade 456 sondas APC de FPATAN alrededor de las diferencias 30, 31 y
64, 96 LPC de FYL2XP1 junto a las cotas de las tres precisiones y
384 LNP de FYL2X en los puntos de redondeo cercanos a potencias de dos.
Se conservan los 48.961 registros anteriores y P87BCD.

Extraer `P87DOS.zip` o reunir los cinco archivos de transporte en la
misma carpeta. Ejecutar `P87ALL` una vez desde DOS y guardar la carpeta
`RUNxxxx` entera. El paquete está en
`<builds>/palim8087-pcs86-precision-20261119/build/PCS86-20261119-7C727934DB7EA379`.
Reservar 16 MB libres. Pasaron dos ensamblados idénticos, la recogida
simulada de los 125 módulos y las 936 recetas nuevas en E8087. Queda
la ejecución en el equipo original. De las 384 recetas LNP que ya
contiene este ZIP, 344 distinguen el resultado de E8087 1.1 y 1.3.
La prueba física de esas recetas resolverá la discrepancia del modelo.
[Recibo y hashes](../evidence/pcs86-transcendental-precision-dos-20261119.json) ·
[Comparación de revisiones](../evidence/fyl2x-ties-and-general-probes-20261119.json).

## Entrega anterior de fronteras de FPATAN y logaritmos

Paquete **10D98692693A1D8E**, 48.961 filas en 122 módulos.
Añade 48 sondas ATG de FPATAN para empates y extremos de subdesbordamiento,
240 LOR de desbordamiento de FYL2X y 192 LTU de FYL2XP1 para resultados
diminutos con ambos operandos distintos de cero. Se conservan los 48.481
registros anteriores y P87BCD.

Extraer `P87DOS.zip` o reunir los cinco ZIP de transporte en la misma
carpeta. Cuando esté disponible el PCS 86, ejecutar `P87ALL` desde DOS
y conservar la carpeta `RUNxxxx` entera. Reservar 16 MB libres. El ZIP
está en
`<builds>/palim8087-pcs86-range-20261119/build/PCS86-20261119-10D98692693A1D8E`.

Se verifican dos ZIP idénticos, los 122 módulos en el colector simulado
y las 480 recetas nuevas en E8087. Queda pendiente la captura física.
[Recibo y hashes](../evidence/pcs86-transcendental-range-dos-20261119.json).

## Entrega anterior de F2XM1 PC24 y PC53

Paquete **FFD738B419D954D2**, 48.481 filas en 119 módulos.
F2W00 añade 108 observaciones de PC24 y PC53. Incluye palabras
admitidas por la cota más estrecha, ambos C1 al más cercano y
vecinos de un bit, con las excepciones enmascaradas. Se conservan
las 48.373 recetas previas y P87BCD. Pasaron los 119 módulos en
recogida sintética y las 108 recetas nuevas en E8087, con dos ZIP
idénticos. [Recibo y hashes](../evidence/pcs86-f2xm1-common-bound-dos-20261118.json).

Extraer `P87DOS.zip` o reunir los cinco ZIP de transporte en la
misma carpeta. Cuando esté disponible el PCS 86, ejecutar `P87ALL`
una sola vez desde DOS y conservar la carpeta `RUNxxxx` entera.
El ZIP y su manifiesto están en
`<builds>/palim8087-f2xm1-common-bound-20261118/build/PCS86-20261118-FFD738B419D954D2`.
Reservar 16 MB libres. [Análisis de resultados](numeric-campaign-analysis.md).

## Entrega anterior de la cota estrecha de PC64

Paquete **18D2CF180F888AD8**, 48.373 filas en 118 módulos.
F2V00 añade 72 observaciones de PC64, con las palabras que separan
las dos cotas, sus vecinos de un bit y ambos valores de entrada
de C1. Se conservan las 48.301 recetas previas y P87BCD. Se verificó
el ZIP reproducible, los 118 módulos en recogida sintética y las
72 recetas nuevas en E8087.
[Recibo y hashes](../evidence/pcs86-f2xm1-narrow-dos-20261118.json).


## Entrega anterior de C1 en PC64

Paquete **35943819529EFFDD**, 48.301 filas en 117 módulos.
F2S00 añade 34 lecturas de C1 a precisión completa, con los cuatro
modos de redondeo y ambos valores de entrada de C1. Cada receta
captura el estado antes y después de F2XM1. Se conservaron las
48.267 recetas anteriores y P87BCD. Se verificaron dos ZIP idénticos,
los 117 módulos en recogida sintética y las 34 recetas nuevas en E8087.
[Recibo y hashes](../evidence/pcs86-f2xm1-c1-dos-20261118.json).


## Entrega anterior de FYL2XP1 con argumento cero

Paquete **CEA7EF10DF07EF15**, 48.267 filas en 116 módulos.
Conserva las 47.883 observaciones previas y el binario P87BCD.
LGX00 añade 384 combinaciones de FYL2XP1 con X igual a ±0,
Y normal o ±0, tres precisiones, cuatro modos de redondeo y
ambas máscaras P. La ejecución sintética pasó los 116 módulos
y ocho controles de integridad. Las recetas ensambladas de
LGX00 se reprodujeron con E8087 y se verificó la identidad de
dos archivos ZIP. [Recibo y hashes](../evidence/pcs86-fyl2xp1-zero-dos-20261118.json).


## Entrega anterior de exactitud y tiempo de F2XM1

Paquete **D357FDE2433B3151**, 47.883 filas en 115 módulos.
Conserva las 46.847 filas anteriores, sus identificadores y P87BCD.

| Módulo | Filas | Qué registra |
| --- | ---: | --- |
| F2E00–01 | 576 | F2XM1 y FDIV con FLDL2E y dos divisores literales, donde la exactitud del cociente puede cambiar P. |
| F2R00 | 60 | Redondeo hacia arriba. Compara C1 en F2XM1, FDIV directo y la división seguida de FSCALE con dos precisiones iniciales. |
| F2T00 | 400 | Dos muestras de PIT alrededor de F2XM1, FDIV y NOP, con todas las excepciones enmascaradas. Cubre cero, subdesbordamiento, el cambio de ruta y argumentos de 1/4 y 1/2. |

El ZIP se reproduce byte por byte. La recogida sintética pasó los 115
módulos y ocho pruebas de integridad. Se ensayaron 828 recetas
numéricas en E8087. F2T conserva las muestras brutas de PIT, WAIT
y la sobrecarga del recolector. La conversión a ciclos del 8087
depende de la cadencia y el modo del PIT medidos en el equipo.
[Recibo y hashes](../evidence/pcs86-f2xm1-exact-and-timing-dos-20261118.json).

El ZIP, los cinco ZIP de transporte y el manifiesto están en
`<builds>/palim8087-f2xm1-exact-20261118/build/PCS86-20261118-D357FDE2433B3151`.
Extraer `P87DOS.zip`, o reunir los cinco ZIP de transporte en una
misma carpeta. Cuando esté disponible el PCS 86, ejecutar
`P87ALL` una vez desde DOS y conservar la carpeta `RUNxxxx`
completa. Reservar 16 MB libres.
[Análisis de resultados](numeric-campaign-analysis.md).

## Entrega anterior de divisores y comparación

Paquete **0D1D58B4CC9F1870**, 46.847 filas en 111 módulos.
Conserva las 46.655 filas anteriores, sus identificadores y el binario
P87BCD. Los dos paneles nuevos sirven para contrastar el redondeo
original del 8087 con una sola ejecución.

| Módulo | Filas | Qué registra |
| --- | ---: | --- |
| F2D00 | 160 | F2XM1 frente a FDIV directo y FDIV a 24, 53 o 64 bits seguido de FSCALE. Captura el cociente intermedio y prueba FLDL2E y los dos divisores literales. |
| F2Q00 | 32 | FCOM, FCOMP, FCOMPP y FTST después de F2XM1. Guarda el estado antes de limpiar U/P y después de comparar con ambas máscaras D. |

Dos compilaciones reproducen el mismo ZIP. La recogida sintética pasa
111 módulos y ocho pruebas de integridad. Las 192 recetas nuevas se han
ensayado por separado con E8087. [Recibo de la entrega](../evidence/pcs86-f2xm1-divisor-dos-20261118.json).

El ZIP completo y los cinco ZIP de transporte están en
`<builds>/palim8087-f2xm1-dos-controls-20261118/build/PCS86-20261118-0D1D58B4CC9F1870`.
Manifiesto de análisis en
`<builds>/palim8087-f2xm1-dos-controls-20261118/build/dos-build/manifest.json`.
Cuando esté disponible el PCS 86, ejecutar `P87ALL` una vez desde DOS
y conservar entera la carpeta `RUNxxxx`. Reservar 16 MB libres.
[Análisis de resultados](numeric-campaign-analysis.md).

## Entrega anterior de redondeo al más cercano

Paquete **17E956B68845DB77**, 46.655 filas en 109 módulos.
Conserva las 46.367 filas anteriores, sus identificadores y el binario
P87BCD. F2N00 añade 216 mediciones alrededor de empates, del corte y del
mínimo normal en PC24/PC53. F2P00 añade 72 secuencias que fuerzan C1 a
cero o uno y guardan el estado tras F2XM1, FXAM y FCOM. La recogida
sintética pasó los 109 módulos y ocho pruebas de integridad. El ZIP
se reprodujo byte a byte. [Recibo de la entrega](../evidence/pcs86-nearest-dos-campaign.json).

La entrega y el manifiesto se encuentran en
`<builds>/palim8087-f2xm1-nearest-20261118/build/PCS86-20261118-17E956B68845DB77`
y `<builds>/palim8087-f2xm1-nearest-20261118/build/dos-build/manifest.json`.
Ejecutar `P87ALL` una vez desde DOS y guardar entera la carpeta `RUNxxxx`.
Se puede usar el ZIP completo o reunir los cinco ZIP de transporte.
Reservar 16 MB libres. [Análisis](numeric-campaign-analysis.md).

## Entrega anterior de FPATAN y logaritmos

El paquete **83F993351D6AF4A7** reunió 46.367 filas en 107 módulos.
Mantiene los 45.539 registros anteriores, sus identificadores y el
binario separado P87BCD. Añade 324 sondas ATU00 de FPATAN para el
límite de división y ambos estados de la máscara U, junto con 504
sondas LGN00 de ambos logaritmos con multiplicadores distintos de cero.
Dos compilaciones producen el mismo ZIP y la recogida sintética
completa pasa ocho pruebas de integridad.
[Recibo de la entrega vigente](../evidence/pcs86-limits-dos-campaign.json).

La entrega está en
<builds>/palim8087-f2xm1-20261118/build/PCS86-20261118-83F993351D6AF4A7.
El manifiesto de análisis está en
<builds>/palim8087-f2xm1-20261118/build/pcs86-limits-suite-final/manifest.json.
Se usa P87DOS.zip completo o se reúnen los cinco ZIP DISCO en la
misma carpeta P87DOS. Ejecutar P87ALL una sola vez desde DOS y
guardar la carpeta RUNxxxx. Reservar 16 MB libres.
[Análisis de los resultados recogidos](numeric-campaign-analysis.md).

## Entrega anterior de fronteras

El paquete **C7596EC9BCBE4051** reunió 45.539 filas en 105 módulos.
Conserva los 44.819 registros, los identificadores de caso y el binario
P87BCD de BCCBD0C18ED4506B. Se reprodujo byte a byte en dos compilaciones.
La recogida sintética pasó las 45.539 filas y ocho pruebas de integridad.
[Recibo de la entrega C7596EC9BCBE4051](../evidence/pcs86-boundaries-dos-campaign.json).

| Módulo nuevo | Filas | Qué mide |
| --- | ---: | --- |
| BCH00 | 96 | Testigos de semienteros FBSTP con exponentes 52–59, ambos signos y sus vecinos |
| F2U00 | 336 | Entrada normal de exponente mínimo en F2XM1, ambas máscaras U/P y la frontera de salida normal |
| LGZ00 | 288 | Ambos logaritmos con +0 y −0 como multiplicador, potencias de dos y frontera de FYL2XP1 |

El paquete C7596EC9BCBE4051 se conserva en
`<builds>/palim8087-f2xm1-20261118/build/PCS86-20261118-C7596EC9BCBE4051`.
El manifiesto de análisis está en
`<builds>/palim8087-f2xm1-20261118/build/pcs86-boundaries-suite/manifest.json`.
Se conserva un único procedimiento de ejecución. Usar el ZIP completo o
reunir los cinco ZIP de transporte en la carpeta P87DOS. Ejecutar
`P87ALL` desde DOS y guardar la carpeta `RUNxxxx`. Reservar 16 MB.

## Entrega anterior

El paquete **BCCBD0C18ED4506B**, 44.819 filas en 102 módulos, conserva
las 43.743 observaciones, los identificadores de caso y los datos de entrada
de la entrega 30FB409E9289F8D1. Dos compilaciones con NASM reprodujeron
el ZIP byte a byte. La recogida sintética pasó sus 44.819 filas y ocho
pruebas de integridad. [Recibo y hashes](../evidence/pcs86-transcendental-dos-campaign.json).

| Módulo | Filas añadidas | Qué mide |
| --- | ---: | --- |
| F2C00 | 311 | Vecinos de factores y frontera diminuta de F2XM1, PC24/53/64 y los cuatro RC |
| TBI00–TBI01 | 573 | FPATAN con cocientes diminutos, proximidad al cambio de ruta y P sin máscara, más FYL2X con potencias de dos y multiplicadores exactos |
| BCF00 | 192 | Umbrales fraccionarios FBSTP para ambos signos, los cuatro RC y el límite de 18 dígitos |

La igualdad exacta del factor 8 de F2XM1 está cubierta con los doce
controles PC/RC en el conjunto acumulado. Las sondas conservan la palabra
original, TOP, tags, banderas y los bytes de memoria. El paquete no incorpora
un resultado esperado para los casos nuevos.

Extraer `P87DOS.zip` o reunir los cinco ZIP de transporte en la misma
carpeta `P87DOS`. Cuando esté disponible el PCS 86, ejecutar una sola vez
`P87ALL` desde DOS y guardar entera la carpeta `RUNxxxx`. Reservar 16 MB
libres para la recogida. Conservar los datos parciales si se interrumpe.
El montaje y la recogida conservan el procedimiento anterior.
[Instrucciones de la campaña](diagnostic-suite.md).

La entrega anterior queda archivada en
`<builds>/palim8087-f2xm1-20261118/build/PCS86-20261118-BCCBD0C18ED4506B`.
El manifiesto de análisis está en
`<builds>/palim8087-f2xm1-20261118/build/pcs86-transcendentals-suite-final/manifest.json`.
La validación de recogida es sintética. Quedan los resultados, la revisión
y la frecuencia del 8087 instalado. La campaña no requiere desmontar el equipo.

## Cobertura adicional verificada sin cambiar los medios — 2026-12-04

Para [FPATAN PC64 d=33](fpatan-pc64-gap33.md), la entrega actual
7C727934DB7EA379 incluye 16 recetas del nuevo dominio en TBI00/ATU00
(8+8). Sus resultados previstos coinciden con E8087. Sumadas a las
264 recetas PC24/53 de los perfiles anteriores, son 280 entradas
reutilizables; quedan las observaciones del 8087 físico. No se genera
un paquete nuevo ni se altera la imagen de diagnóstico.

## PC24 24–32 y PC64 normalizado 33 — 2026-12-04

La [ampliación sub33](fpatan-sub33.md) dispone ya de 100 recetas en
P87ALL 7C727934DB7EA379 (96 APC00 y 4 TRN00) contrastadas con E8087;
380 entradas entre las ampliaciones recientes. No hay que modificar
los ZIP. Se conserva el ensayo físico único pendiente.

## PC64 tabla de frontera normalizada 32 — 2026-12-06

[La nueva tabla](fpatan-pc64-table.md) cubre otras 24 recetas en
APC00 de P87ALL 7C727934DB7EA379, 12 por máscara de precisión.
404 recetas acumuladas de estas ampliaciones de FPATAN, sin
modificar los ZIP ni exigir otra ejecución separada en DOS.

## PC64 d=31 comparador compartido — 2026-12-06

[El barrido d31](fpatan-pc64-gap31.md) cubre 12 recetas existentes
(4 TRN00, 8 APC00); 416 de las regiones de estas ampliaciones
recientes, sin modificar P87ALL 7C727934DB7EA379.

## PC64 productor común — 2026-12-06

[El nuevo productor](fpatan-pc64-general-rtl.md) cuenta con 56
recetas existentes (24 TBI00, 32 APC00); 472 acumuladas en las
ampliaciones recientes. Se conservan los nuevos testigos de
cola cruda para la batería final, sin alterar los ZIP actuales.

## PC64 vectoring general — 2026-12-07

El [plan d0–13](../evidence/fpatan-vectoring-physical-plan-20261207.json)
reserva 336 nuevas recetas (24 por diferencia de exponentes) y reconoce
28 entradas del dominio en P87ALL 7C727934DB7EA379. Entre las nuevas
recetas se incluyen las dos coordenadas, las fronteras de selección,
reconstrucción, RC y semillas PM/IEM/C1. Sumadas a las 448 de d14/d15,
son **784 recetas pendientes de consolidar**. Las predicciones de
software no son respuestas de un 8087 real. El ZIP previo se conserva;
no se requiere una nueva sesión de DOS por separado.

## FPATAN PC24/53 vectoring — 2026-12-08

El [plan reducido](../evidence/fpatan-reduced-vectoring-physical-plan-20261208.json)
reserva 384 recetas nuevas (12 por precisión y diferencia de exponentes),
con 24 entradas del dominio ya identificadas en P87ALL. Se incluyen los
controles de préstamo PC24 y de anchura PC53, selección de giros y
PM/IEM/C1. Son **1.168 recetas nuevas acumuladas** pendientes de consolidar.
Se conserva el paquete 7C727934DB7EA379 sin modificación y la recogida
única en el PCS 86 cuando esté disponible.

## FPATAN sin giros e igualdad — 2026-12-08

El [plan sin giros](../evidence/fpatan-no-rotation-physical-plan-20261208.json)
reserva 296 recetas nuevas y reconoce 232 ya presentes en P87ALL. Incluye
216 de las bandas d15 B<A y d16–23 PC24/53, 48 de X=Y y 32 testigos de
reemplazo de las tablas PC53. Son **1.464 recetas nuevas acumuladas**
pendientes de consolidar, sin alterar el ZIP ni exigir pruebas DOS
separadas en el PCS 86.

## FPATAN subdesbordamiento PC24/53 — 2026-12-08

El [plan U reducido](../evidence/fpatan-reduced-underflow-physical-plan-20261208.json)
reserva 256 recetas nuevas y reconoce 168 ya previstas. Incluye rejillas PC,
UM/PM/IEM, empates, cero y promoción a pseudodesnormal. Son **1.720 recetas
nuevas acumuladas** pendientes de consolidar en P87ALL; no se altera el
paquete existente ni se pide otra recogida aislada.

## FPATAN Y=±0 — 2026-12-08

El [plan cero Y](../evidence/fpatan-zero-y-physical-plan-20261208.json)
reserva 336 recetas adicionales de frontera de exponente, signo y
PM/IEM/C1, sin coincidencia exacta en el paquete o los planes previos.
Son **2.056 recetas nuevas acumuladas** pendientes de consolidar en
P87ALL. Se sigue con una única recogida del PCS 86; paquete intacto.

## Cierre FPATAN — 2026-12-09

El [plan](../evidence/fpatan-completion-physical-plan-20261209.json)
reserva 606 recetas de signo, C1, formatos crudos y extremos, de las
cuales 64 son sólo diagnóstico de entradas indefinidas por Intel.
Son **2.662 recetas adicionales acumuladas** pendientes de consolidar
en P87ALL. Se exige FRSTOR con etiquetas en los casos crudos; no se
modifica el paquete entregado ni se pide otra prueba DOS independiente.

## FYL2XP1 diminuto con producto normal — 2026-12-12

El [plan FYL2XP1](../evidence/log-tiny-normal-physical-plan-20261212.json)
reserva 168 recetas con las fronteras de exponentes, los cuatro RC,
las tres precisiones y cruces PM/IEM. Son **2.830 recetas adicionales
acumuladas** pendientes de consolidar en P87ALL para una sola
recogida en el PCS 86.

## FYL2XP1 y subdesbordamiento — 2026-12-12

El [plan de frontera](../evidence/log-tiny-boundary-physical-plan-20261212.json)
añade 192 casos de escala y 62 de promoción alrededor del menor normal.
Las 254 recetas nuevas elevan a **3.084** el total pendiente de consolidar
en P87ALL para una recogida única. Se comprobó la reproducción por SHA-256
tanto de este plan como del anterior de 168 recetas.

## FYL2X y FYL2XP1 cerca de la unidad — 2026-12-12

El [plan de desplazamientos](../evidence/log-offset-physical-plan-20261212.json)
añade 177 recetas FYL2X y 191 FYL2XP1. Cuatro reproducen las entradas
antes rechazadas, incluidos los dos valores de PM en PC53. La comparación
con el paquete DOS y los planes pendientes incluye el opcode, la pila
y la palabra de control. El total pendiente de consolidar en P87ALL
asciende a **3.452**. El paquete existente permanece intacto.

## Reducción por factores — 2026-12-12

El [plan de factores](../evidence/log-factor-physical-plan-20261212.json)
añade 247 recetas (74 FYL2X y 173 FYL2XP1). Incluye los dos testigos
originales PC64 en los cuatro redondeos, 42 casos sensibles al acarreo,
seis a la primera resta, 71 de subdesbordamiento, 72 de límites y 48
del interior. Quedan **3.699** recetas pendientes de consolidar en la
prueba conjunta. Se conservó P87ALL y se reprodujo el plan anterior.

## Límites de FYL2X y FYL2XP1 — 2026-12-13

El plan añade 220 recetas para el exponente −2, incluidos los valores
admitidos junto a los límites y pruebas de subdesbordamiento. El conjunto
pendiente de consolidar en DOS llega a **3.919** recetas.
[Plan de captura](../evidence/log-edge-physical-plan-20261212.json).

## Normalización de FYL2X — 2026-12-13

Se añadieron 220 recetas de FYL2X con la transición de √2, las fronteras
de los exponentes y el bit pegajoso de la suma del exponente entero.
Quedan **4.139** recetas pendientes de consolidar en la prueba conjunta.
[Plan de captura](../evidence/fyl2x-normalization-physical-plan-20261213.json).

## Desbordamiento de FYL2X — 2026-12-13

Se reservan 233 recetas de desbordamiento con ambos signos, las tres
precisiones y las máscaras OM, PM e IEM. Incluyen el ajuste de exponente,
infinitos, máximos finitos y vecinos que redondean a un normal. El total
pendiente de consolidar en DOS es **4.372**.
[Plan de captura](../evidence/fyl2x-overflow-physical-plan-20261213.json).
