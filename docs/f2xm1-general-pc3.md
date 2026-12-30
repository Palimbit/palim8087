# F2XM1 general en precisión completa

El [perfil PC24 opcional](f2xm1-general-pc24.md) amplía esta reconstrucción y registra la anomalía PC53 de E8087. La igualdad de la constante del factor 8 ya se contrasta en los tres PC y los cuatro RC.

2026-11-18. El perfil reproduce las 21 discrepancias de reconstrucción contra E8087 1.3. Se puede habilitar en el coprocesador con `EXPERIMENTAL_F2XM1_GENERAL=1`. El parámetro vale cero por defecto mientras falta el contraste con el Intel 8087 físico.

## Evidencia numérica

Se compararon pares de argumentos cuya diferencia es exactamente un logaritmo del reductor. Comparten el residuo y la segunda entrada agrega un único factor. Entre 900 pares nuevos, las celdas de redondeo excluyen la reconstrucción con un paso exacto en 63 casos y la transferencia truncada en 21. Son exclusiones condicionadas a compartir el estado previo y a que conserve una celda de redondeo exterior. No se deduce el cálculo interno del chip de ese ensayo.

La instrumentación posterior observó escrituras en temporales de datos del software E8087. Se reprodujeron 21 testigos con dos mapas de memoria. En 986 casos con factores según el modelo anterior, se reconoció el valor normalizado anterior al empaquetado, usando una vecindad matemática independiente para localizarlo. Sumar media unidad y truncar reproduce las 986 palabras publicadas. Empatar al par difiere en 68. El perfil nuevo reproduce la magnitud anterior al empaquetado hasta los dos bits adicionales retenidos. El tercer bit observado está a cero en 515 casos y añade 1/8 de la unidad final en 471. El bit literal predicho coincide en 969 casos. Se mantiene pendiente el transporte exacto de ese bit.

Un banco de 20 argumentos aislados por factor identifica correcciones sistemáticas de una unidad normalizada de 67 bits en los índices 8, 10 y 14 respecto al logaritmo propio redondeado hacia arriba. Las restas observadas de los índices 2 a 15 encajan con la tabla de trabajo así obtenida. El banco no identificó una resta de factor 16. La publicación de las mediciones del dado describe catorce logaritmos para los índices 2 a 15. Sustenta ese intervalo de búsqueda y no permite verificar los bits bajos de la tabla a partir de sus valores decimales. [Medición de la ROM de constantes del 8087](https://www.righto.com/2020/05/extracting-rom-constants-from-8087-math.html)

Se usa el residuo exacto y el denominador del producto corto previo. La preparación divide una vez y conserva 66 bits hacia abajo. Por cada factor `i`, en orden inverso, se calcula `y ← floor66(y + floor67(1+y)/2^i)`. La salida suma media unidad de 64 bits de significando y trunca. Las tres correcciones descritas pertenecen a las constantes de reducción calculadas. No se emplean parches por argumento. El modelo usa Fraction exacta como referencia del RTL.

| Contraste | Resultados iguales |
| --- | ---: |
| Argumentos archivados en PC3/RC0 | 2.322 de 2.322 |
| Vecinos nuevos de los testigos y umbrales en PC3/RC0 | 554 de 554 |
| Muestra estratificada independiente en PC3/RC0 | 965 de 965 |
| Segunda muestra congelada, 1.242 argumentos por cuatro RC | 4.968 de 4.968 |

## RTL y cadencia

El productor experimental admite positivos normales de exponente sesgado 16320 a 16382, incluido 0,5, y ceros con signo. La opción del coprocesador encamina PC3 de ese dominio al productor general. Los operandos diminutos se atienden con el productor experimental de precisión existente. El secuenciador reemplaza sólo ST(0), conserva TOP y el puntero de datos, y publica P tras las cinco escrituras. Se probaron las combinaciones de máscara e IEM en el secuenciador. La envolvente de entrada y los caminos de precisión reducida conservan sus rechazos de diagnóstico.

El banco del productor pasa 5.600 vectores, 5.077 de ellos argumentos distintos capturados en E8087 con PC3/RC0, y 12 puntos de cancelación. El secuenciador pasa 11.136 vectores, 1.504 del conjunto general, y detecta ocho fallos deliberados. El reductor anterior pasa 2.816 vectores y siete fallos deliberados. Las pruebas por pines cubren 896 ejecuciones de F2XM1 entre 8086 y 8088, perfiles nominales de 8 y 10 MHz externos, READY variable y fase inicial 0. La cabecera completa de FRSTOR se valida antes del área de registros. Se observan 62.272 ciclos de transferencia, con 896 devoluciones del bus un reloj después del fin de T4.

| Configuración | Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Productor aislado | 48 MHz | 1867 | 773 | 0 | +5,502 / +0,266 | +13,624 / +0,123 |
| Productor aislado | 50 MHz | 1870 | 773 | 0 | +5,554 / +0,270 | +13,440 / +0,124 |
| 8087 con opción activa | 48 MHz | 11919 | 6903 | 2 | +1,822 / +0,251 | +12,315 / +0,119 |
| 8087 con opción activa | 50 MHz | 11905 | 6903 | 2 | +0,237 / +0,258 | +11,205 / +0,120 |

Quartus Prime Lite 21.1.0 Build 842, Cyclone V 5CSEBA6U23I7 de MiSTer, puertos virtuales. Se probaron Slow 1100 mV a 100 °C y Fast 1100 mV a −40 °C. El ajuste del 8087 excluye la CPU anfitriona y sus periféricos. Los relojes externos de las simulaciones representan cadencias digitales. El manual de 1980 da 310 a 630 relojes originales para F2XM1. Esta implementación cuenta pasos internos de servicio y todavía no aplica ese calendario. [Manual Intel Numerics Supplement de julio de 1980, S-37 y S-58](https://www.pcjs.org/documents/manuals/intel/8087/)

Quedan por contrastar con el chip los controles finales, las constantes efectivas, el dominio general con PC0/PC2, los casos de subdesbordamiento y los tiempos por operando. La campaña DOS 30FB409E9289F8D1 ya incluye los 21 argumentos originales. El repositorio guarda los recibos y resultados numéricos de comparación, sin objetos Intel ni código enlazado. Las observaciones brutas, recetas y herramientas privadas de inspección de datos se conservan en `<builds>/palim8087-f2xm1-20261118/build`.
