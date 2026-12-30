# Estado global del 8087, 2026-12-14

## FSCALE y FPREM

**[FPREM contrastado con el chip](fprem-physical-20261217.md), 2026-12-17:**
las 9.577 filas de la primera captura coinciden en palabra, etiqueta,
banderas, TOP, C1 y C0/C2/C3. El chip no tiene la errata de los cocientes
64^N+1/2, redondea el dividendo diminuto (issue #2), da D con divisor
desnormal y no arrastra la historia de C3/C1 de la tabla 4b. Las
descripciones siguientes que citan E8087 para FPREM quedan sustituidas.

**[FPATAN dentro de la unidad de logaritmos](fpatan-log-merge-20261218.md),
2026-12-18:** FPATAN usa el sumador de 70 bits y los registros A, B y Q de
`palim8087_logarithm`, más un registro M; `palim8087_fpatan_serial`
desaparece. Igual bit a bit en 240.000 casos de FPATAN y 400.000 de
FYL2X, FYL2XP1, F2XM1 y FPTAN. Las dos unidades, 1.907 → 1.448 ALM; diseño
en 9.059 ALM. La respuesta más larga de FPATAN pasa de 529 a 874 ciclos.

**[FPATAN con entradas del sumador por puertas](fpatan-gated-20261218.md),
2026-12-18:** el sumador de FPATAN toma A, A desplazado o X a la izquierda y
M, D o Q con máscara a la derecha; igual bit a bit a la versión anterior en
240.000 casos. FPATAN 975 → 749 ALM; diseño en 9.496 ALM.

**[Un solo redondeador para todo el secuenciador](round-shared-20261218.md),
2026-12-18:** aritmética, resto, FSCALE/FRNDINT, raíz cuadrada y conversión
de almacenamiento comparten un `palim8087_round`; en simulación se comprueba
que nunca coinciden dos. Mismos resultados y mismas filas del chip;
diseño 10.388 → 9.752 ALM.

**[Aritmética con registros compartidos y desplazamientos serie](arithmetic-serial-20261218.md),
2026-12-18:** tres registros de trabajo para sumar, multiplicar y dividir, y
normalización y restauración de un bit por ciclo en lugar de tres
desplazadores de 64 bits. Mismas respuestas que la versión anterior en
252.740 vectores y mismas filas del chip en todas las comprobaciones;
respuesta más larga de 183 ciclos útiles. Aritmética: 2.015 → 1.493 ALM;
diseño en 10.388 ALM.

**[FSCALE y FRNDINT como el chip, en una unidad serie](scale-round-physical-20261217.md),
2026-12-17:** coinciden las 8.255 filas físicas (7.867 FSCALE y 388 FRNDINT;
antes 3.549/7.374 y 355/388). El chip clasifica por etiqueta, da D antes que
I aunque el otro registro esté vacío, da I con cualquier NaN y lo devuelve
sin silenciar, calcula el exponente en 16 bits y escribe C1. Las
descripciones siguientes de FSCALE que citan E8087 quedan sustituidas.
round_integer + scale: 1.153 → 464 ALM; diseño en 10.875 ALM.

[FSCALE con desnormal canónico](scale-denormal-finite-20261214.md) cubre el
escalado exacto con D enmascarada y la excepción D previa en las parejas
finitas acotadas. Pasan 1.200 contrastes de software, 2.752 contextos del
secuenciador y 576 escenarios de pines. La [salida de rango con D enmascarada](scale-denormal-range-20261214.md)
añade U gradual en PC24/53/64, O enmascarada y los ajustes acotados de
exponente con O/U sin máscara. Coinciden 7.168 observaciones E8087 1.3.
La [palabra extrema de exponente](scale-exponent-word-20261214.md) cubre los
8.192 factores enteros restantes con U sin máscara y ST(0) desnormal
canónico. Con [operandos normales](scale-normal-extreme-20261214.md),
se admiten las dos salidas extremas de U/O sin máscara. Pasan 2.224
observaciones E8087 1.3 y 16.383 comprobaciones específicas de exponente
ajustado. La [salida U enmascarada con entrada normal](scale-masked-normal-20261214.md)
ya redondea en PC24/53/64 y cierra las 66 diferencias anteriores frente a
E8087 1.3. Quedan los formatos fuera de las guardas y el contraste físico. [FPREM con pseudoceros y divisor infinito](remainder-raw-tiny-20261214.md)
cubre la copia cruda con infinito y la frontera 63/64 del pseudocero con
divisor normal. La [extensión de FPREM](remainder-finite-tiny-20261214.md)
cubre la selección por exponente codificado, el subdesbordamiento de
no normalizados diminutos en PC24/53/64 y D canónica con infinito.
El [dividendo desnormal con divisor normal](remainder-denormal-normal-20261214.md)
ya distingue el retorno de D del ajuste de rango con exponente de divisor 1.
Quedan el contraste en el chip y los códigos de cociente excluidos.

## Validación física de integración y correcciones

El candidato PC1512 sobre MiSTer anterior a esta fase produjo las 308 filas
de P87NEXT sin timeouts ni fallos de recuperación. 302 coincidieron
directamente con E8087 en los campos numéricos comparados, cuatro constantes
coincidieron con el perfil histórico seleccionado y dos discrepancias
quedaron fuera del dominio del RTL. Las 173 comprobaciones racionales
independientes pasaron. Esta observación cualifica esa configuración
concreta, no la totalidad de la ISA ni el calendario del chip.

El [RTL corregido](mister-p87next-fixes.md) admite ambas incidencias
en simulación: FADD/FSUB con un desnormal temporal canónico pequeño y
FPATAN PC64 de cociente diádico, escalas 26–33. Se conservan la
admisión de FRSTOR, los acuses y la retirada atómica. Las 30 diferencias
de códigos de condición de la captura corresponden solo a C1.
El nuevo ajuste completo del PC1512/MiSTer con el componente bce8b90
pasa sus cuatro esquinas. La segunda captura física R2 completa las
308 filas: 304 coincidencias E8087, cuatro constantes del perfil
seleccionado y cero diferencias en los campos numéricos comparados.
FPATAN y FADD tienen ya los estados esperados en la placa. Las otras
306 filas conservan sus campos, 175/175 controles racionales y las
30 diferencias C1 son idénticas. El PCS 86 original sigue pendiente.

La nueva [retirada C1 experimental](round-c1-retirement.md) incorpora
el incremento de redondeo normal, FRNDINT, FIST/FISTP y los dos logaritmos
ya admitidos. En 139 recetas del ensayo físico reproducidas por RTL,
se cubren las 30 discrepancias C1 sin proyectar nuevas en las 308 filas.
La tercera prueba R3B ya confirma los 30 testigos en MiSTer; falta
el contraste original y los dominios fuera de la guarda.

El candidato integrado R3 local (PC1512 `3dcf256`, recibo `3d252bd`) activa C1 y el
perfil compacto de ejecución del 8086 `96245f2`. Supera los ensayos anteriores con
idénticos resultados y ciclos, además la nueva ROM C1 (R2 falla en 8008h, R3 pasa
8087h). El ajuste completo MiSTer, a 8 MHz CPU y 48 MHz de servicio, pasa sus cuatro
esquinas con margen mínimo +0,007 ns setup/+0,015 ns hold, muy estrecho. El CPU usa
362 ALM colocadas menos; el conjunto ocupa 38.475 ALM (+218 frente R2). No es una
nueva medición del 8087 aislado ni el refit final. El RBF y P87NEXT-R3 se instalaron
en la MiSTer el 4 de diciembre, comprobados por hash. La primera recogida del disco
R3 contiene 308 filas completas con 304 coincidencias E8087, cuatro del perfil y
175/175 comprobaciones racionales. Todos los campos crudos salvo PIT son idénticos a
R2, incluidas las 30 diferencias C1. Los nombres genéricos CORENAME/RBFNAME no
prueban qué RBF estaba cargado. Se conserva la recogida como no concluyente para R3.
Tras indicar que se seleccione el RBF R3 y montar R3B, la segunda recogida física
trae 308/308 filas completas, 304 coincidencias directas E8087, cuatro del perfil
histórico, 175/175 controles racionales y **cero diferencias CC**. En las 30 filas
objetivo cambia únicamente C1 (0200h) en FNSTSW, FNSTENV y FNSAVE. Los otros 278
casos y los demás campos permanecen idénticos a R2 salvo PIT. Se detecta la primera
recogida mediante el control negativo y la repetición del comparador es idéntica. La
huella distingue R3 en MiSTer, no equivale a lectura independiente del FPGA ni
cualifica el chip original. [Recibo físico
R3B](../evidence/mister-r3b-physical-20261204.json).

La reconstrucción de [F2XM1 PC64](f2xm1-general-pc3.md) resuelve los 21
desacuerdos con E8087 y [PC24](f2xm1-general-pc24.md) también se ha
probado en pines. [F2XM1 de exponente mínimo](f2xm1-minimum-exponent.md)
admite el resultado normal, U sin máscara con exponente ajustado y
el resultado enmascarado en los cuatro modos de PC24, PC53 y
PC64. Una misma guarda considera los dos divisores candidatos.
PC24 y PC53 admiten promoción acotada con RC0/RC2. C1 se publica
solo si el sentido del último ajuste coincide. Cuatro significandos
con cociente potencialmente exacto quedan en diagnóstico.
PC53 general está integrado bajo una opción experimental que reproduce las capturas de E8087 en el secuenciador y en pines. Su contraste físico sigue pendiente. La campaña
única del [PCS 86](pcs86-transcendental-campaign.md) tiene 49.897 filas en
125 módulos, incluidas 400 muestras de PIT, y queda por ejecutar en el equipo original.

El perfil experimental de [FBSTP fraccionario](fbstp-fractional.md)
pasa la conversión, el secuenciador y la interfaz 8086/8088. Se conservan
los acuses de memoria y la retirada después de T4. Quedan los residuos de semienteros que aún discrepan y el contraste físico. Las cifras vigentes de
[MiSTer para el 8087 aislado](current-resources.md) se publican por
configuración. Las mediciones Cyclone IV más abajo son históricas.

La aritmética y el bus del coprocesador están integrados y cubiertos en
simulación. Falta cerrar la fidelidad de la ISA y validar el conjunto con un 8087
original. El PC1512 en MiSTer ya tiene dos capturas de 308 casos,
incluida la revisión corregida. Las diferencias entre revisiones de
E8087 se mantienen como casos de prueba. En las rutas todavía no
calificadas, el perfil conserva el rechazo diagnóstico. El productor
de logaritmos PC24, PC53 y PC64 cubre desplazamientos hasta
el exponente −16 y admite P desenmascarada. Pasa
29.346 vectores de secuenciador y 5.336 escenarios de pines
en 8086 y 8088 a 8 y 10 MHz externos. El ajuste del 8087 aislado
pasa a 48 y 50 MHz de servicio interno en MiSTer.
[Recibo vigente](../evidence/log-precision-exception-20261201.json).
La fase anterior de FPATAN verificó 38.510 vectores de secuenciador
y 7.424 escenarios de pines. [Recibo de FPATAN](../evidence/fpatan-bands-log-sign-20261119.json).

## Qué queda para una candidata fiel

| Bloque | Resultado verificado | Pendiente |
| --- | --- | --- |
| F2XM1 | **[Contrastado con el chip](f2xm1-physical-20261217.md): 9.913 de 9.913 casos iguales en palabra, etiqueta, banderas, TOP y C1. El chip ignora PC y RC entre 2^-63 y 1/2; las rutas PC24/PC53 descritas a continuación seguían a E8087 y se han retirado.** 21/21 discrepancias PC64 resueltas contra E8087. PC24 general, exponente mínimo y U enmascarada con los cuatro RC de PC24/PC53/PC64 dentro de las guardas. PC64 admite palabras impares al más cercano y publica C1 en los cuatro modos cuando el incremento queda determinado. La [cota superior del subdesbordamiento](f2xm1-endpoint-20261213.md) añade 170 casos admitidos y 41 decisiones de C1. | C1 ambiguo, fronteras que distinguen los divisores candidatos y precisión de la ruta corta normal. Confirmar palabras, banderas y cadencia en el chip. |
| FPATAN y FPTAN | **[FPATAN con un solo sumador](fpatan-serial-20261217.md): mismas palabras que el módulo anterior en 80.000 casos aleatorios, en las filas del chip y en 50.519 vectores históricos; 1.627 → 984 ALM, diseño en 12.416 ALM.** **[FPTAN en la unidad serie](fptan-serial-20261217.md): 1.534/1.534 filas del chip en el secuenciador; 13.599 ALM.** **[Segunda captura](pcs86-capture2-20261217.md): FPTAN coincide con E8087 en 1.356 de 1.356 filas del chip (PC24/53/64, cuatro RC, U con y sin máscara). FYL2X 1.327/1.416 y FYL2XP1 653/720; lo abierto está en la issue #4.** **[FPATAN contrastado con el chip](fpatan-physical-20261216.md): 1.909 casos con 0<\|Y\|<=\|X\| iguales en palabra, etiqueta, banderas, TOP y C1. Las rutas PC24/53 descritas a continuación seguían a E8087 y se han retirado.** FPATAN PC64 de cociente diminuto, con U sin máscara y U enmascarada con empate hacia arriba, exponente cero al alcanzar el límite normal y cero con P. FPATAN PC24/53 admite ahora cocientes normales exactos e inexactos [d≥64](fpatan-reduced-short.md), con C1/PM bajo opción. [PC24 d=33–63](fpatan-pc24-gap33.md) añade el préstamo de la celda en d=33 y cierra las 12 discrepancias archivadas. [PC64 d=33](fpatan-pc64-gap33.md) admite la rama general B>=A con corrección GRS observada en E8087 y conserva B<A. [PC24 d=24–32 y PC64 normalizado d=33](fpatan-sub33.md) amplía ambas rutas, incluida la renormalización del préstamo de celda. [Tabla PC64 de exponente normalizado −32](fpatan-pc64-table.md) integra d=32 B>=A y d=31 B<A conservando la cola cruda de la división. [PC64 d=31 B>=A](fpatan-pc64-gap31.md) integra 36 cortes mediante ROM y comparador compartido, sin multiplicar comparadores. [Productor serial PC64 normalizado 16–32](fpatan-pc64-general-rtl.md) integra d16–30 y d15 B<A, con ambos productos corregidos y opción de sustituir las tablas d31/d32. [Primera rotación CORDIC PC64](fpatan-pc64-first-rotation.md) admite d15 B>=A, reutiliza cuadrado, productos y división serial, y completa la frontera bruta d15. [Uno/dos giros PC64 d14](fpatan-pc64-d14.md) admite ambos órdenes y corrige el redondeo de X antes de su primera normalización; el [controlador común de vectoring PC64](fpatan-pc64-vectoring.md) integra d0–15, con 2.869 máscaras de giro distintas observadas en las regresiones de unidad. 9.074 vectores con y sin C1 y 23.307 de unidad pasan; las opciones d14 y d15 pueden sustituirse por el controlador común. [PC24 y PC53](fpatan-reduced-vectoring.md) integran ahora el residuo de las rotaciones con 6.800 casos por C1 y 3.632 escenarios de pines. El [productor sin giros](fpatan-no-rotation.md) completa PC24 d15 B<A y d16–23, PC53 d15 B<A y d16–63 y X=Y en las tres precisiones; 18.711 registros de unidad, 4.726 nuevos por C1 y 13.985 de reemplazo de tablas. [PC53 de escala fija](fpatan-pc53-fixed.md) cubre 24–63 bajo opción, incluidas las antiguas bandas de 24/25, con corrección hasta 30 contrastada en E8087 1.3. [U PC24/53](fpatan-reduced-underflow.md) integrada: 13.808 casos por unidad y secuenciador con/sin C1, 2.656 escenarios de pines. [FPATAN Y=±0](fpatan-zero-y.md) integrado para X normal positivo en las tres precisiones, 3.024 casos incluidos PM/IEM/C1. [Cierre FPATAN](fpatan-completion.md): dominio normal documentado 0<Y<X en tres PC y cuatro RC, extensión de signo, C1 precarry PC64 U, X negativo con Y=±0, exponentes reservados con J y orden de magnitud e igualdad no normalizada; 3.856+3.504 casos en ambos perfiles C1. FPTAN positivo normal y ambos ceros llegan a pines. Se contrastan otras 1.698 observaciones de frontera con E8087 y el secuenciador. [Logaritmos y fronteras de FPTAN](transcendental-boundaries-20261213.md). | FPATAN: calendario y contraste original, dominios que Intel declara indefinidos (Y>X, X=0, vacíos, pares crudos no iguales sin J) sólo diagnóstico. FPTAN: prioridades de pila pendientes, formatos fuera de dominio, tiempos y contraste original. Se mantienen las antiguas opciones PC53 para contraste; el perfil común permite omitirlas. |
| FYL2X y FYL2XP1 | **[Contrastados con el chip](log-physical-20261216.md): 1.718 de 1.727 casos admitidos iguales en palabra, etiqueta, banderas, TOP y C1. Los productores descritos a continuación seguían a E8087 y se han sustituido.** FYL2X para potencias de dos, incluido desbordamiento enmascarado y sin máscara, más el caso enmascarado de X general y la vecindad de potencias de dos en PC53, con fronteras exactas contrastadas con E8087 1.3 y diferencias con la revisión 1.1, y ambos logaritmos con multiplicador cero. FYL2XP1 admite X cero con Y normal y cotas de U enmascarada por precisión y RC con dos operandos normales, probado en pines. El productor experimental PC24/PC53/PC64 resuelve las fronteras negativas, conserva los diádicos y distingue el sticky final de E8087 1.3. Está integrado hasta pines para desplazamientos normales de exponente −78 a −16 y productos normales con P enmascarada o desenmascarada. WAIT, INT y FNCLEX se han ejercitado en pines. [FYL2XP1 con subdesbordamiento](fyl2xp1-tiny-boundary.md) cubre X normal de exponente −16382 a −79 con Y normal en toda su escala, UM, PM, IEM y C1. [Ambas operaciones con U](log-offset-boundary.md) admiten además Y normal en toda su escala para los desplazamientos representables de −78 a −16. La [reducción por factores](log-factor-reduction.md) amplía ambos logaritmos hasta −3. El [tramo −2](log-factor-edge.md) completa el intervalo de X normal documentado de FYL2XP1 con Y normal y amplía FYL2X hasta las proximidades de √2 y √2/2. La [normalización de FYL2X](fyl2x-normalization.md) admite X normal positivo en toda su escala y Y normal hasta la cota anterior al desbordamiento. El [desbordamiento de FYL2X](fyl2x-overflow.md) completa la escala de Y normal bajo opción con 1.584 casos E8087 por perfil C1. | Captura física, tiempos nativos y caracterización diagnóstica de los formatos que Intel excluye. |
| FBSTP | **[Como el chip y en serie](fbstp-serial-20261217.md): ignora RC, suma 1/2 y conserva el cociente truncado; 119 de 126 filas físicas (antes 48), 36.320 vectores de unidad; 1.371 → 793 ALM, diseño en 11.832 ALM. Siete filas de exponentes 55–56 sin explicar.** Conversión entera, ruta fraccionaria experimental y [semienteros de cociente exacto](fbstp-midpoint-exact-20261213.md) en los exponentes 52–59. El pop espera el acuse de los diez bytes. | Resto no nulo en el primer 1/32 de las celdas. Hay fases no monótonas en E8087. Comparar sus palabras y la cadencia original. |
| Aritmética, contexto y control | **[FSCALE y FRNDINT como el chip](scale-round-physical-20261217.md): 8.255/8.255 filas físicas; factores de 2^16 o más sin medir y rechazados.** Operaciones básicas, transferencias 7/47 palabras, seguimiento de cola, cabecera de FRSTOR y retorno de RQ/GT cubiertos en simulación. | FPREM: tiempos del chip. FSCALE con factores sin medir, constantes, estados activos/restaurados y colisiones nativas. |
| C1 | Perfil opcional de redondeo de destino, 2.895 vectores de secuenciador con y sin opción, 960 escenarios de pines y 139 recetas R2 reproducidas. R3B confirma físicamente las 30 correcciones C1 sin ninguna otra diferencia en los 308 casos. La ruta gradual de FSCALE añade C1 bajo opción, contrastado con E8087 1.3 y en pines simulados. | Excepciones y opcodes fuera de la guarda, contraste PCS 86. |
| MiSTer y chip físico | Ajuste interno de los perfiles ordinario y experimental en Cyclone V. Pruebas digitales con 8086/8088 y 8/10 MHz externos nominales. P87CHECK PASS y P87NEXT R3B 308/308 en el PC1512/MiSTer. | Ampliación de cobertura física y comparación original; electricidad del chip, identificación de host, WAIT/TEST, frecuencia real del PCS 86 y calendario por instrucción. |

[Fronteras y modelos generales](transcendental-boundaries-20261119.md) · [Criterios de candidata](candidate-readiness.md) · [Ocupación y cierre temporal](current-resources.md) ·
[Paquete DOS y manifiesto](pcs86-transcendental-campaign.md).

En la revisión actual, la configuración ordinaria pasa 71 comprobaciones
de lint, 21.285 vectores aritméticos y 928 ensayos de restauración
FLDENV/FRSTOR con 8086 y 8088. El banco de restauración detecta cinco
defectos introducidos deliberadamente en READY, primera palabra,
IR, acuse y admisión de cabecera. [Regresiones vigentes y fases de reloj](../evidence/f2xm1-common-bound-20261118.json) ·
[Regresiones experimentales anteriores](../evidence/experimental-regressions-20261118.json).

## Historial de desarrollo

El 18 de noviembre se midió la habilitación local de la aritmética a 48 MHz con +2,777 ns y 9325 ALM y 50 MHz con +1,744 ns y 9326 ALM. Se conserva la cadencia del proyecto en las pruebas de los perfiles externos de 8 y 10 MHz. Los tiempos originales y la placa siguen pendientes. [Control del decodificador y medidas de MiSTer](decoder-control-timing.md).

Segunda fase2026-11-17: [preparacion FPREM](remainder-preparation.md), misma
fuente a48 MHz internos **9391 ALM/+2.014 ns** y a50 MHz **9420 ALM/+1.173 ns**;
5440 registros y dos M10K. Ambos modelos internos de setup/hold pasan. Perfiles
externos8/10 MHz sinteticos comprobados; falta calendario nativo, I/O/placa e ISA
restante. No se declara candidata fiel completa. La ruta ajustada pasa ahora por
control/seleccion desde command_modrm hacia registros del bloque aritmetico.


Primera fase2026-11-17: destino **MiSTer FPGA** (Cyclone V5CSEBA6U23I7).
[Preparacion registrada de operandos](operand-preparation.md): **9394 ALM,
5180 registros, dos M10K**, slow setup **+0.493 ns a48 MHz internos**;
los dos modelos internos medidos superan setup/hold. Objetivos externos8/10 MHz;
calendarios originales, interfaz electrica y placa siguen pendientes. No hay
ISA completa ni candidata fiel cualificada. Las cifras Cyclone IV siguientes
son historia del6 de noviembre, no medida del destino MiSTer.


El ajuste histórico del [8087 aislado](current-resources.md) en Cyclone IV
dio 20.580 LE, 4.823 registros y dos M9K, con setup de −9,636 ns a 48 MHz internos.
Ya esta preparado el [analizador de capturas DOS](numeric-campaign-analysis.md);
la campana43743/98 se conserva y no se ha ejecutado en hardware.

[Suma/resta exacta con dominante unnormal](unnormal-dominant-exact.md)
ya integrada para PC24/53/64, registro y memoria; inexactos/tiny/empates
conservan sus limites. Campana acumulada actual:43743 filas,98 modulos.

El [dividendo desnormal canonico de FPREM](remainder-denormal.md) ya completa
las cadenas parcial -> diminuto -> D+U:252 cadenas y11544 instrucciones.
La respuesta combina S69/S70/S81; contradicciones E8087 retenidas y contraste
fisico pendiente. Campana anterior F5A10CC33C49FBD0 conservada como historia.

El [perfil parcial63 de FPREM](remainder-partial.md) ya permite bucles completos
sobre resultados normales/cero:96 cadenas y3880 instrucciones enlazadas, ademas
de la validacion por pines. El paso y las fronteras originales siguen pendientes
de hardware; se conservan las diferencias del software Intel como evidencia.
La campana anterior F128711FF1673AC2 se conserva como evidencia historica.

La [combinacion desnormal/NaN de FSCALE](scale-denormal-nan.md) ya distingue
D previa, D enmascarada seguida de I y retorno del NaN exacto, sin adelantar
acuses. El orden D/I se infiere del analisis del chip; contraste fisico pendiente.
Las96 sondas D/NaN siguen incluidas en la campana acumulada.

Los [infinitos documentados de FSCALE](scale-infinity.md) ya cubren retorno con
signo, I previa/enmascarada y NaN/infinito, conservando ZERO/EMPTY y los acuses.

Los [NaN acotados de FSCALE y C2 de FPREM](nan-c2.md) ya distinguen
I previa de respuesta enmascarada: payload NaN intacto y C2 completo solo
en la fila original documentada. No cambia ningun acuse ni RTL del bus.

El [fallo EMPTY acotado de FSCALE](scale-empty.md) ya publica I e indefinido
con mascara, conservando ZERO primero, ST1 y TOP; SPECIAL/EMPTY permanece
pendiente. La campana DOS acumulada agrega1344 observaciones sin perder las anteriores.

La [copia exacta unnormal/cero a PC24/53](unnormal-exact-pc.md) ya conserva
la codificacion dominante cuando la cola PC es nula y el valor esta en rango
normal. Los casos inexactos y diminutos conservan su limite.

La [campana numerica desde pines](pin-numeric-special.md) comprueba960 casos
en ocho configuraciones continuas8086/8088, con primera palabra CPU conservada,
resultado80, flags y punteros finales. Es simulacion propia; no cierra los
casos aritmeticos todavia excluidos ni sustituye el contraste original.

Hay una base funcional amplia y una interfaz digital integrada y probada en
simulacion. **Todavia no hay una candidata fiel completa**. Presencia de RTL,
simulacion, referencia software, sintesis y cualificacion fisica son estados
distintos; no se suman como si cada instruccion o bloque pesara lo mismo.

| Bloque | Implementado/observado | Que falta |
| --- | --- | --- |
| Pila y control | Ocho registros80 bits, TOP/tags, CW/SW, mascaras y punteros persistentes; INIT/CLEX y control basico | Aliases, colisiones y estados especiales originales restantes |
| Cargas y guardados | Enteros16/32/64, reales32/64/80, BCD y constantes; transferencias y efectos tras acuses | Semienteros con exponentes 52–59 de FBSTP, constantes, excepciones y peculiaridades físicas |
| Aritmetica principal | Registro/memoria add/sub/mul/div y comparacion, FSQRT, FRNDINT, FXTRACT, dominios cubiertos FSCALE/FPREM | Dominancias/empates y multiplicacion/division finita unnormal, pseudo-ceros y D/Z pendientes, cualificacion original del perfil parcial, extremos sin mascara y cualificacion original |
| Entorno/contexto | FLDENV/FNSTENV/FRSTOR/FNSAVE,7/47 palabras, punteros, guardado seguido de INIT, pendientes incluso tras remascarar | FNSTENV pendiente, restauracion de estados activos/remascarados y restos de fidelidad por imagen |
| Trascendentales | [F2XM1 PC3](f2xm1-general-pc3.md) cierra las 21 discrepancias con E8087. [F2XM1 PC24](f2xm1-general-pc24.md) también llega a pines. FPTAN, [FPATAN dominio definido y extensiones](fpatan-completion.md) y [FYL2X para potencias de dos](fyl2x-power-two.md) llegan a pines bajo opción experimental, igual que [ambos logaritmos con multiplicador cero](log-zero-multiplier.md) | Confirmación física de F2XM1 PC53 general y FPATAN, casos FPATAN oficialmente indefinidos, FYL2X general y producto general de FYL2XP1 fuera de la cota diminuta, especiales y contraste físico |
| CPU y bus | Cola4/6 bytes, QS/ESC/ModRM, direccion observada y primera palabra reutilizada, pines, RQ/GT0/1 y transferencias alineadas/partidas | Reset/host automatico, colisiones nativas, CPU/chip independiente, electricidad y frecuencias |
| Temporizacion y recursos | Cadencias digitales medidas y sintesis historicas delimitadas | Ciclos originales por instruccion/dato, sintesis del conjunto actual, FPGA final y placa |

Ultimos avances de interfaz:

- La comparacion historica con empaquetado anterior explicito conserva143 intervalos entre palabras a4 CLK por ancho,
  incluida la frontera FRSTOR, y retorno normal1 CLK tras terminar T4.
- Los17 rechazos de cabecera por ancho ya retornan1 CLK tras T4, con
  validacion completa, acuses posteriores y retirada logica pausada.
- Adquisicion/reclamacion y reenvio RQGT1/2/1 se contrastan con pares
  sinteticos; la observacion CPU no pierde el primer ciclo de retorno.
- La [campana de colisiones](fninit-abort-investigation.md) y su seguimiento cubren160 casos de
  WAIT/FNINIT decodificados desde prefetch, RQGT, READY, memoria y IRQ pendiente.
  Corrige BUSY/B durante lectura de operandos antes de admitirlos en la NEU.
  FNINIT preserva la cola siguiente y no genera acuses de datos cancelados.

El [empaquetado impar8086](odd-burst-packing.md) ya usa byte inicial, palabras
alineadas y byte final:10 bytes escritos pasan de10 a6 ciclos. Se conserva
el byte entre palabras, los acuses tras T4 y la barrera completa de FRSTOR.
La [preparacion T4 impar](odd-t4-preparation.md) conserva los acuses y reduce
la cadencia normal a4 CLK:247 intervalos integrados, antes101 a5 y146 a6,
incluida la frontera FRSTOR.784 casos especificos,152 de colisiones y un banco
comparativo comun77 comandos/ancho pasan. La medicion es digital del proyecto;
no se cualifica como temporizacion nativa ni se extiende a pausas/READY.
Siguen pendientes conciliar FNDISI/BUSY y determinar el flanco nativo FNINIT.
La [revision de originales de julio1980/agosto1981 y AP-113](iem-busy-source-followup.md)
confirma que la contradiccion no se explica solo por el orden de publicaciones.
Se conserva la politica del manual;30 sondas DOS adicionales y una matriz de
captura distinguen SW.B del pin BUSY y consumo QS de aceptacion interna.
El [guardado completo tras remascarar](remasked-pending-save.md) ya escribe el
estado pendiente sin exigir flags vivos sin mascara. INIT sigue al ultimo
acuse y respeta retirada pausada; fallos parciales conservan IR y cuarentena.
La admision de restauracion y FNSTENV pendiente mantienen sus limites.
El [WAIT/cancelacion de contextos completos](context-wait-and-cancel.md) agrega
168 casos y corrige BUSY/B ausente durante contexto quieto, publicacion de
FRSTOR y efectos posteriores. Conserva la instantanea y todos los acuses;
el estado nuevo tras FNINIT sobrevive al drenaje antiguo.
El [WAIT/BUSY de CU de una palabra](cu-word-wait.md) agrega248 casos y cubre
FLDCW/FNSTCW/FNSTSW hasta completar captura, transporte y efecto, conservando
datos y acuses. FLDCW no relee la palabra CPU; IR sigue independiente de BUSY
de transporte. El solapamiento completo CU/NEU y fronteras nativas siguen abiertos.
La [cualificacion de FNSTENV](fnstenv-controls.md) cubre todos los pares
flags/mascaras con IR=0, ambos IEM, fallos por byte, controles posteriores y
192 casos de pines con INIT/WAIT. No necesita cambiar RTL ni acuses.
FNSTENV con IR pendiente mantiene su límite y dispone de 18 sondas físicas. E8087 conserva IR/B en 24 estados pendientes tras enmascarar;
la contradiccion documental sobre el WAIT posterior sigue sin resolver.
La [cualificacion de FLDENV/FRSTOR](restore-controls.md) agrega la matriz
completa de flags/mascaras/IEM admitidos, sustitucion de un IR previo,
publicacion tras datos/RAM y928 recorridos de pines. Conserva todo el RTL,
la validacion de cabecera y los acuses; estados activos/remascarados siguen
acotados. RST prepara42 observaciones originales adicionales.
La [matriz continua de fases de servicio](pin-service-ratios.md) conserva
4 relojes entre ciclos sin esperas en28 configuraciones; dos fronteras FRSTOR
de6/7 bajan a4 en fases cortas, sin adelantar acuses ni quitar el rechazo registrado.
Los [casos unnormal con infinito/cero](unnormal-special.md) ya estan enlazados:
respuestas especiales, I/Z previas y D de memoria sin nuevos acuses ni estados.
La campana UZS prepara1536 observaciones originales adicionales.
La [suma/resta exacta de unnormal y cero a PC64](unnormal-zero.md) amplia el RTL:
conserva codificacion no normalizada, signo y significando cuando el valor esta
en rango normal, sin excepciones inventadas. Incluye D de origen en memoria
segun su mascara. Unnormal dominante general, PC menores y diminutos siguen abiertos.

Todos esos resultados son del proyecto en simulacion. El flanco nativo de
aborto por FNINIT, reset/host, prioridades de colision, WAIT/TEST real y tiempos
electricos siguen pendientes; no se afirma que la interfaz fisica este cerrada.
La espera CPU no debe congelar el servicio8087. La entrada cpu_waiting sigue
siendo responsabilidad del adaptador CPU; ver un opcode9B no la sustituye.

La medida histórica en Cyclone IV del coprocesador con interfaz digital fue de 20.580 LE, 4.823 registros y dos M9K.
Aquella medida Cyclone IV no cumplia48 MHz. El destino actual es MiSTer;
la nueva medida Cyclone V se resume al principio de este documento. Ver current-resources.md para alcance y todas las instantaneas.

Orden de cierre: cualificar la interfaz y sus colisiones; completar ISA/casos
numericos; cerrar controles originales de trascendentales; contrastar tiempos,
ocupacion y placa. La campana DOS acumulativa P87ALL sigue preparada para el
hardware cuando sea posible. No se ha ejecutado en el PCS86 durante esta fase.

Cobertura detallada: [roadmap](roadmap.md), [bloqueos de candidata](candidate-readiness.md),
[aritmetica](arithmetic-and-stores.md), [interfaz](pin-bus.md). Los recibos fechados
conservan la historia sin convertir datos software en hechos del8087 fisico.
