# Ocupación del 8087 aislado, 2026-12-17

## FPTAN en la unidad serie

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 13.599 | 6.880 | 2 | +1,941 / +0,250 | +12,172 / +0,119 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Son 1.489 ALM menos que la fase anterior. FPTAN pasa a la unidad serie
compartida, que crece de 1.010 a 1.213 ALM.
[Resultados de FPTAN](fptan-serial-20261217.md).

## F2XM1 según el chip original

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 15.088 | 7.564 | 2 | +2,340 / +0,258 | +12,531 / +0,120 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Son 2.493 ALM menos que la fase anterior. F2XM1 pasa a la unidad serie de
los logaritmos, que crece de 635 a 1.010 ALM.
[Resultados de F2XM1](f2xm1-physical-20261217.md).

## Logaritmos según el chip original

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.581 | 9.020 | 2 | +1,858 / +0,259 | +12,419 / +0,121 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Son 2.952 ALM menos que la fase anterior. Un módulo serie de 635 ALM
sustituye a los dos productores antiguos.
[Resultados de los logaritmos](log-physical-20261216.md).

## FPATAN según el chip original

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 20.533 | 10.512 | 2 | +2,234 / +0,255 | +12,314 / +0,120 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Son 668 ALM menos que la fase anterior, sin las cinco opciones retiradas.
[Resultados de FPATAN](fpatan-physical-20261216.md).

## FPREM con dividendo desnormal y divisor normal

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: |
| 48 MHz | 21.201 | 10.532 | 2 | +1,844 / +0,246 | +12,372 / +0,118 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Variación frente a la fase anterior con el mismo perfil de opciones -61 ALM.
[Resultados de FPREM](remainder-denormal-normal-20261214.md).

## FPREM con dividendo diminuto y divisor normal

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: |
| 48 MHz | 21.262 | 10.532 | 2 | +0,622 / +0,252 | +11,543 / +0,121 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Variación frente a la fase anterior con el mismo perfil de opciones -11 ALM.
[Resultados de FPREM](remainder-finite-tiny-20261214.md).

## FPREM con pseudoceros y divisor infinito

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.273 | 10.527 | 2 | +1,460 / +0,224 | +12,103 / +0,074 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Variación frente a la fase anterior con el mismo perfil de opciones +19 ALM.
[Resultados de FPREM](remainder-raw-tiny-20261214.md).

## FSCALE con U enmascarada y operandos normales

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.254 | 10.527 | 2 | +1,874 / +0,253 | +12,259 / +0,110 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Variación frente a la fase anterior con el mismo perfil de opciones +41 ALM.
[Resultados de FSCALE](scale-masked-normal-20261214.md).

## FSCALE con palabra extrema y operandos normales

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.213 | 10.527 | 2 | +1,105 / +0,243 | +11,859 / +0,114 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Variación frente a la fase anterior con el mismo perfil de opciones -67 ALM.
[Resultados de FSCALE](scale-normal-extreme-20261214.md).

## FSCALE con palabra extrema de exponente

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.280 | 10.527 | 2 | +1,451 / +0,248 | +11,958 / +0,118 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7, ajuste aislado
con puertos virtuales. Variación frente a la fase anterior
con el mismo perfil de opciones +45 ALM.
[Resultados de FSCALE](scale-exponent-word-20261214.md).

## FSCALE con desnormal y salida de rango

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.235 | 10.527 | 2 | +1,485 / +0,256 | +11,955 / +0,119 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7, ajuste aislado
con puertos virtuales. Variación frente a la fase de exponente en rango
con el mismo perfil de opciones +59 ALM.
[Resultados de FSCALE](scale-denormal-range-20261214.md).

## FSCALE con desnormal y factor finito

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.176 | 10.527 | 2 | +1,068 / +0,252 | +11,789 / +0,120 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
Variación de ALM frente a la fase de FBSTP con el mismo perfil completo
de opciones: +22. Los 8 y 10 MHz externos se ejercitan en simulación.
[Resultados de FSCALE](scale-denormal-finite-20261214.md).

## FBSTP con cociente exacto

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.154 | 10.527 | 2 | +1,628 / +0,248 | +12,090 / +0,119 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7 y puertos virtuales.
El coprocesador aislado ocupa 33 ALM más con el mismo perfil que la fase
anterior. [Resultados de FBSTP](fbstp-midpoint-exact-20261213.md).

## Frontera de subdesbordamiento de F2XM1

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.121 | 10.527 | 2 | +1,579 / +0,253 | +12,175 / +0,118 |

Ajuste aislado del 8087 con Quartus Prime Lite 21.1.0 Build 842,
5CSEBA6U23I7 y puertos virtuales. Se mide un ALM más con el mismo
perfil de opciones de la fase anterior. Los 8 y 10 MHz externos se
ejercitan en la simulación de pines.
[Frontera de F2XM1 y validación](f2xm1-endpoint-20261213.md).

## Desbordamiento general de FYL2X

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.120 | 10.527 | 2 | +1,513 / +0,240 | +11,958 / +0,115 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7, puertos virtuales.
Este ajuste usa 143 ALM menos que el anterior. Se midió el 8087 aislado
y se conserva el refit del PC1512 completo como trabajo pendiente.
[Desbordamiento y pruebas](fyl2x-overflow.md).

## Normalización de FYL2X

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 21.263 | 10.523 | 2 | +1,875 / +0,252 | +12,340 / +0,120 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7, puertos virtuales.
Los valores corresponden al ajuste aislado del 8087. Las ocho
configuraciones de pines ejercitan 8 y 10 MHz externos.
[Normalización y pruebas](fyl2x-normalization.md).

## FYL2X y FYL2XP1 hasta el exponente −2

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 20.508 | 10.469 | 2 | +0,430 / +0,254 | +11,687 / +0,120 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7, puertos virtuales.
Este ajuste añade 96 ALM y el margen de setup slow baja 0,093 ns.
La ruta más ajustada va de `operand_a[70]` a `power_magnitude[5]`
en el productor para potencias de dos. Se mantiene el aviso 169085
de ubicación del pin de reloj del ensayo. [Informe](log-factor-edge.md).

## FYL2X y FYL2XP1 con reducción por factores

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 20.412 | 10.469 | 2 | +0,523 / +0,255 | +11,511 / +0,118 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7, puertos virtuales.
La diferencia de este ajuste frente al anterior es de +547 ALM.
El margen de setup slow baja de +1,620 ns a +0,523 ns. La ruta más
ajustada va de `command_opcode[0]` a `state.ARITH_WAIT`. Quartus avisa
de la ubicación pendiente del único pin físico del ensayo aislado
(169085). Se conservan los objetivos externos de 8 y 10 MHz en pines
simulados.
El ajuste del PC1512 completo queda pendiente. [Informe](log-factor-reduction.md).

## FYL2X y FYL2XP1 con subdesbordamiento en desplazamientos pequeños

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.865 | 10.374 | 2 | +1,620 / +0,251 | +12,279 / +0,120 |

Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7, puertos virtuales.
Este ajuste usa 35 ALM menos que el anterior y conserva registros y
memorias. El margen slow de setup baja 0,302 ns. Las cifras corresponden
al 8087 con interfaz digital. El PC1512 completo requiere un ajuste
propio. [Informe](log-offset-boundary.md).

## FYL2XP1 diminuto con subdesbordamiento

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.900 | 10.374 | 2 | +1,922 / +0,257 | +12,237 / +0,119 |

La nueva retirada de U y C1 añade 132 ALM y 8 registros respecto al
perfil anterior. Quartus Prime Lite 21.1.0 Build 842, 5CSEBA6U23I7,
puertos virtuales del 8087 aislado. Los 8/10 MHz externos se han
ejercitado en pines simulados. [Informe](fyl2xp1-tiny-boundary.md).

## FYL2XP1 diminuto con dos operandos y producto normales

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.768 | 10.366 | 2 | +1,931 / +0,256 | +12,101 / +0,119 |

El ajuste aislado del 8087 y su interfaz digital en 5CSEBA6U23I7
coloca 15 ALM menos que el anterior con FPATAN. El total de registros
y M10K coincide. El fit usa puertos virtuales y mide el reloj de
servicio. Los 8/10 MHz externos se ejercitan en RTL.
[Alcance de FYL2XP1](fyl2xp1-tiny-normal.md).

## FPATAN: cierre del dominio original y extensiones

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.783 | 10.366 | 2 | +0,954 / +0,255 | +11,654 / +0,118 |

-25 ALM y +2 registros frente al ajuste anterior. Componente 8087
aislado, sin CPU ni placa completa. [Informe](fpatan-completion.md).

## FPATAN Y=±0

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.808 | 10.364 | 2 | +1,979 / +0,257 | +12,301 / +0,120 |

-39 ALM y +0 registros respecto a 19.847/10.364 de la fase previa.
Ajuste aislado del 8087 y su interfaz, sin CPU ni placa. [Informe](fpatan-zero-y.md).

## FPATAN subdesbordamiento PC24/53

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.847 | 10.364 | 2 | +1,740 / +0,254 | +12,159 / +0,119 |

+416 ALM y +16 registros frente a 19.431/10.348 de la fase previa. El
productor común conserva desactivadas las antiguas tablas PC53. Ajuste
aislado del 8087 y su interfaz, sin CPU ni placa. [Informe](fpatan-reduced-underflow.md).

## FPATAN sin giros e igualdad

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.431 | 10.348 | 2 | +1,473 / +0,245 | +12,007 / +0,118 |

−154 ALM y dos registros más frente al perfil anterior, conservando
los dos M10K. Las tablas PC53 quedan apagadas al activar el productor
común. Ajuste aislado, no incluye CPU ni placa. [Informe](fpatan-no-rotation.md).

## FPATAN PC24/53 vectoring común

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.585 | 10.346 | 2 | +1,568 / +0,252 | +12,260 / +0,119 |

+215 ALM y tres registros frente al perfil PC64. Comparador, divisor,
producto y acumulador de giros compartidos. 8087 aislado, no incluye
CPU ni placa; R3 intacto. [Informe](fpatan-reduced-vectoring.md).

## FPATAN PC64 vectoring general

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.370 | 10.343 | 2 | +1,790 / +0,250 | +12,292 / +0,112 |

+46 ALM y −164 registros frente a d14, con el controlador común en lugar
de las rutas rápidas d14/d15 y de las tablas d31/d32. Ajuste aislado del
8087 y su interfaz, no incluye CPU ni placa. R3 intacto.
[Informe](fpatan-pc64-vectoring.md).

## FPATAN PC64 d14, uno/dos giros

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.324 | 10.507 | 2 | +2,081 / +0,255 | +12,370 / +0,118 |

+214 ALM frente a 19.110 de d15. 8087 aislado, sin CPU ni core de placa.
[Informe](fpatan-pc64-d14.md).

## FPATAN PC64 primera rotación

Perfil sin tablas d31/d32 más el productor compartido para d15 B>=A.

| Servicio | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.110 | 10.502 | 2 | +1,685 / +0,254 | +12,013 / +0,118 |

+722 ALM respecto al perfil anterior de 18.388. No incluye 8086 ni el core
de placa: falta el fit completo. R3 no se modifica.
[Regresiones y recibo](fpatan-pc64-first-rotation.md).

## FPATAN PC64 productor común

8087 aislado en Cyclone V 5CSEBA6U23I7, con las opciones anteriores
y el productor serial para la frontera normalizada 16–32.

| Servicio / perfil | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz combinado | 18.642 | 10.277 | 4 | +1,328 / +0,253 | +11,939 / +0,120 |
| 48 MHz sin tablas d31/d32 | 18.388 | 10.271 | 2 | +1,402 / +0,246 | +12,028 / +0,116 |

La variante sin tablas ahorra 254 ALM y dos M10K respecto a la
combinada y añade 579 ALM frente a d31. Ambos ajustes cumplen
48 MHz internos. El calendario original queda pendiente.
No incluye CPU ni placa y no es el refit final.
[Recibo](../evidence/fpatan-pc64-general-20261206.json).

## FPATAN PC64 d=31 comparador compartido

8087 aislado con las opciones experimentales anteriores y el barrido
de 36 cortes (ROM de 64x64), Cyclone V 5CSEBA6U23I7.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.809 | 9.664 | 4 | +1,236 / +0,259 | +12,015 / +0,121 |

+78 ALM, +6 registros y 2 M10K frente al perfil anterior; el
comparador se comparte y la ROM aloja las constantes. +447 ALM respecto
a R3 aislado. Sin CPU, placa ni refit final.
[Recibo](../evidence/fpatan-pc64-gap31-20261206.json).

## FPATAN PC64 tabla normalizada 32

8087 aislado con las opciones experimentales anteriores más la tabla
PC64 de cola cruda, Cyclone V 5CSEBA6U23I7.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.731 | 9.658 | 2 | +1,187 / +0,253 | +11,931 / +0,120 |

+203 ALM frente a sub33 y +369 frente a R3 aislado. CPU y placa
excluidas; el ajuste no califica los tiempos originales ni sustituye
el refit final. [Recibo](../evidence/fpatan-pc64-table-20261206.json).

## FPATAN PC24 24–32 y PC64 normalizado 33

8087 aislado con las nuevas guardas y opciones anteriores,
dispositivo 5CSEBA6U23I7.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.528 | 9.658 | 2 | +1,864 / +0,254 | +12,396 / +0,120 |

+23 ALM frente al ajuste anterior, +166 frente a R3 aislado. Sin CPU,
placa, refit final ni calificación de la cadencia del original.
[Recibo](../evidence/fpatan-sub33-20261204.json).

## FPATAN PC64 frontera 33

8087 aislado con todas las ampliaciones experimentales validadas,
incluida la corrección GRS PC64 d=33; dispositivo 5CSEBA6U23I7.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.505 | 9.658 | 2 | +2,130 / +0,252 | +12,284 / +0,119 |

+45 ALM frente al ajuste previo PC24 d=33 y +143 frente al R3
aislado; no incluye CPU ni placa. El servicio interno cumple a
48 MHz, no mide la cadencia del 8087 original ni sustituye
el refit final. [Recibo](../evidence/fpatan-pc64-gap33-20261204.json).

## FPATAN PC24 frontera 33

Mismo 8087 aislado, ambas opciones reducidas, guarda PC24 d=33–63,
servicio48 MHz.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.460 | 9.658 | 2 | +1,613 / +0,252 | +12,247 / +0,120 |

+1 ALM respecto del ajuste d=34–63. No incluye CPU ni placa, no es
el refit final. [Recibo](../evidence/fpatan-pc24-gap33-20261204.json).

## FPATAN PC24 medio + división corta reducida

Ajuste aislado del 8087 con ambas nuevas opciones y C1, Cyclone V
5CSEBA6U23I7, pines virtuales, servicio48 MHz.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.459 | 9.658 | 2 | +1,808 / +0,257 | +12,226 / +0,120 |

Respecto a R3 17.362: +97 ALM; respecto a la primera ampliación 17.480:
−21 ALM de este ajuste. No se interpreta como reducción universal de
recursos. CPU y core completo no incluidos, R3 físico no cambia y
refit final pendiente. [Recibo](../evidence/fpatan-pc24-middle-20261204.json).

## Perfil experimental de FPATAN reducido corto

Misma configuración completa de pines virtuales Cyclone V con C1 y la
nueva división de FPATAN PC24/53, 48 MHz de servicio interno.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.480 | 9.658 | 2 | +1,281 / +0,251 | +11,962 / +0,121 |

Son 118 ALM más que el perfil R3 aislado (17.362). No incluye CPU,
placa ni temporización original. R3 físico se mantiene sin modificar;
no es el refit final. [Recibo](../evidence/fpatan-reduced-short-20261204.json).

## Perfil experimental de retirada C1

Medición del 8087 **solo**, con los pines virtuales y el perfil
experimental completo de MiSTer. 48 MHz de servicio interno.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.362 | 9.658 | 2 | +1,563 / +0,251 | +12,101 / +0,120 |

El cambio añade 53 ALM respecto al 8087 R2 aislado (17.309). No se incluyen la CPU ni los
periféricos del PC. El nuevo C1 se comprueba en pines 8086/8088 a 8/10 MHz externos. La
prueba física R3B del PC1512 confirma los 30 testigos C1 sin diferencias nuevas. Queda un
ajuste final, pendiente del cierre del diseño.
[Recibo](../evidence/round-c1-retirement-20261203.json).


## Correcciones de la captura P87NEXT

Cyclone V 5CSEBA6U23I7, puertos virtuales, opciones experimentales
completas. La nueva ruta acotada de suma/resta desnormal y FPATAN
diádico pasa el ajuste de 48 MHz de servicio.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.309 | 9.650 | 2 | +1,240 / +0,257 | +11,963 / +0,120 |

El perfil previo a 48 MHz era de 17.200 ALM. La nueva revisión conserva
la comprobación en pines de 8 y 10 MHz externos con combinaciones de
48/50 MHz de servicio; solo se ha ajustado físicamente el servicio a
48 MHz en esta fase. La cifra anterior mide solo el 8087. El posterior ajuste del PC1512
completo pasó y se entregó R2; el calendario del 8087 original sigue
sin medirse.
[Recibo](../evidence/mister-p87next-fixes-20261203.json).


## Perfil experimental con P desenmascarada en los logaritmos

El 8087 aislado emplea puertos virtuales en Cyclone V 5CSEBA6U23I7
y las opciones experimentales, incluida la máscara de precisión 13
para los dos logaritmos.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.200 | 9.645 | 2 | +1,336 / +0,246 | +12,163 / +0,118 |
| 50 MHz | 17.221 | 9.645 | 2 | +1,001 / +0,257 | +11,378 / +0,109 |

El ajuste mide el reloj de servicio interno. Los 8 y 10 MHz externos
son los objetivos de la simulación 8086/8088. Queda la cualificación
en placa.
[Resultados y huellas](../evidence/log-precision-exception-20261201.json).

## Medición anterior con los logaritmos PC24, PC53 y PC64

8087 aislado en Cyclone V 5CSEBA6U23I7, con puertos virtuales
y las opciones experimentales, incluida
`EXPERIMENTAL_LOG_PRECISIONS=13`.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.244 | 9.645 | 2 | +1,214 / +0,254 | +12,207 / +0,119 |
| 50 MHz | 17.254 | 9.645 | 2 | +1,193 / +0,251 | +11,544 / +0,119 |

La simulación de pines cubre 8086 y 8088 a 8 y 10 MHz externos.
Queda la cualificación en placa.
[Resultados y huellas](../evidence/log-extended-precision-20261119.json).

## Medición anterior con los logaritmos PC53

8087 aislado en Cyclone V 5CSEBA6U23I7, con puertos
virtuales y las opciones experimentales previas más
`EXPERIMENTAL_LOG_PC53`.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 17.126 | 9.658 | 2 | +1,135 / +0,239 | +11,863 / +0,109 |
| 50 MHz | 17.129 | 9.658 | 2 | +1,564 / +0,255 | +11,727 / +0,119 |

Los perfiles de pines pasan las combinaciones 8086/8088
a 8 y 10 MHz nominales. Queda la cualificación en placa.
[Resultados y huellas](../evidence/log-pc53-aligned-rtl-20261119.json).

## Medición anterior de FPATAN PC53

Incluye FPATAN PC53 de escala fija con corrección de 24 a 30, FYL2XP1 con cotas por precisión
y FYL2X PC53 cerca de potencias de dos con redondeo en fronteras exactas. Ajuste del 8087 aislado en
Cyclone V 5CSEBA6U23I7 con puertos virtuales.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 15.192 | 8.559 | 2 | +1,783 / +0,255 | +12,245 / +0,116 |
| 50 MHz | 15.254 | 8.559 | 2 | +1,040 / +0,250 | +11,276 / +0,118 |

En simulación pasan ambos buses con objetivos externos de 8 y
10 MHz. La cualificación de placa y calendario del chip sigue abierta.
[Regresiones y ajuste](../evidence/fpatan-bands-log-sign-20261119.json).

## Medición anterior de las fronteras de rango

Se habilitan las opciones experimentales numéricas, incluidas las
fronteras nuevas de FPATAN, FYL2X y FYL2XP1, y F2XM1 general en las
tres precisiones. Medición del bloque de pines del 8087 aislado en
Cyclone V 5CSEBA6U23I7 con puertos virtuales.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | --- |
| 48 MHz | 14.934 | 8.555 | 2 | +1,208 / +0,253 | +11,846 / +0,120 |
| 50 MHz | 14.973 | 8.555 | 2 | +0,521 / +0,250 | +11,157 / +0,118 |

La misma revisión pasa ensayos con 8 y 10 MHz externos nominales.
Quedan la prueba en placa y la frecuencia y tiempos del chip original.
[Recibo](../evidence/fyl2xp1-masked-near-zero-20261119.json).

## Medidas anteriores del perfil ordinario y experimental

Cyclone V 5CSEBA6U23I7 del MiSTer/DE10-Nano. La revisión con
los cuatro modos de F2XM1 en PC24, PC53 y PC64, la guarda de
cocientes exactos, la cota común de las tres precisiones, FYL2XP1 con argumento
cero y FPATAN de cociente diminuto exacto en PC24/PC53 pasa el ajuste experimental.

| Perfil | Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Ordinario | 48 MHz | 9.357 | 5.442 | 2 | +2,442 / +0,263 | +12,610 / +0,125 |
| Ordinario | 50 MHz | 9.334 | 5.442 | 2 | +1,116 / +0,247 | +11,523 / +0,117 |
| Experimental | 48 MHz | 14.820 | 8.551 | 2 | +2,156 / +0,253 | +12,369 / +0,119 |
| Experimental | 50 MHz | 14.839 | 8.551 | 2 | +1,622 / +0,253 | +11,685 / +0,119 |

La configuración ordinaria activa por defecto la aritmética del
perfil base, la pila, el contexto y la interfaz de bus. La configuración
experimental habilita además F2XM1 general PC24/PC64, FPTAN,
FPATAN acotado, FYL2X para potencias de dos, los logaritmos con
multiplicador cero, FYL2XP1 con argumento cero y FBSTP fraccionario. Son opciones de compilación
del proyecto. El 8087 físico incluye esas instrucciones en su repertorio.
Todas las cifras
corresponden al 8087 aislado con interfaz digital y puertos
virtuales. Los 8 y 10 MHz se ejercitan como objetivos externos
en simulación. Quedan por medir la placa, la frecuencia del chip
del PCS 86 y el calendario original de ejecución.

[Mediciones de ambos perfiles](../evidence/f2xm1-common-bound-20261118.json) ·
[Mediciones de la fase FPATAN](../evidence/fpatan-reduced-exact-20261118.json) ·
[Mediciones de la fase FYL2XP1](../evidence/fyl2xp1-zero-argument-20261118.json) ·
[Mediciones anteriores de F2XM1](../evidence/f2xm1-full-masked-20261118.json).

## Opción experimental de F2XM1 general PC53

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 14.826 | 8.552 | 2 | +1,017 / +0,244 | +11,809 / +0,114 |
| 50 MHz | 14.900 | 8.552 | 2 | +1,336 / +0,251 | +11,762 / +0,109 |

Ajuste del 8087 aislado con las otras opciones experimentales de la tabla
anterior. El adaptador de pines se simuló con objetivos externos de 8
y 10 MHz. Queda pendiente la prueba en placa.
[Recibo de PC53](../evidence/f2xm1-general-pc53-rtl-20261118.json).

## Referencia ordinaria anterior de FRNDINT

MiSTer/DE10-Nano, Cyclone V 5CSEBA6U23I7. Medida tras separar el registro de respuesta de FRNDINT de la ruta de cancelación. [Configuración, resultados y pruebas](frndint-response-timing.md).

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | --- | --- |
| 48 MHz | 9336 | 5442 | 2 | +2,324 / +0,246 | +12,432 / +0,117 |
| 50 MHz | 9345 | 5442 | 2 | +1,999 / +0,247 | +11,684 / +0,117 |

Ambos ajustes usan puertos virtuales y pasan setup y hold en los dos modelos del banco. Los perfiles externos de 8 y 10 MHz se han contrastado en simulación. Quedan pendientes la temporización original por instrucción, la integración y la placa.

## Configuración experimental con F2XM1 general

Con los productores general PC3 y diminuto activos, el 8087 aislado ocupa
11919 ALM a 48 MHz y 11905 ALM a 50 MHz. Conserva dos M10K en ambos ajustes.
Los márgenes Slow de setup son +1,822 y +0,237 ns, respectivamente. La tabla
principal corresponde a la configuración ordinaria. [Medidas de ambas frecuencias](f2xm1-general-pc3.md).

## F2XM1, FPTAN y FYL2X bajo opción experimental

8087 aislado para MiSTer con F2XM1 general PC3, FPTAN y FYL2X para
potencias de dos habilitados a la vez. Quartus Prime Lite 21.1 usa puertos
virtuales y no incluye la CPU ni los periféricos del PC.

| Configuración | Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Coprocesador | 48 MHz | 13915 | 8163 | 2 | +1,982 / +0,249 | +12,440 / +0,119 |
| Coprocesador | 50 MHz | 13912 | 8163 | 2 | +1,779 / +0,253 | +11,552 / +0,120 |
| Productor FYL2X aislado | 50 MHz | 481 | 549 | 0 | +7,117 / +0,266 | +14,348 / +0,128 |

Se comprobaron Slow 1100 mV a 100 °C y Fast 1100 mV a −40 °C. Los objetivos
externos de 8 y 10 MHz se ensayaron en simulación digital. Quedan la placa,
las señales físicas y la cadencia por instrucción del chip original.
[48 MHz](../evidence/mister-transcendentals-fit-48.json) ·
[50 MHz](../evidence/mister-transcendentals-fit-50.json) ·
[FYL2X aislado](../evidence/mister-fyl2x-power-two-fit-50.json) ·
[pruebas de pines](fyl2x-power-two.md).

Al añadir PC24 general y la decisión inclusiva experimental, las mismas
opciones ocupan 13.917 ALM a 48 MHz y 13.944 ALM a 50 MHz, con 8.169 registros
y dos M10K. El margen Slow de setup es +1,062 y +2,189 ns respectivamente.
Los márgenes Slow/Fast de hold también pasan. [48 MHz](../evidence/mister-pc24-fit-48.json) ·
[50 MHz](../evidence/mister-pc24-fit-50.json) · [F2XM1 PC24](f2xm1-general-pc24.md).

Con FPATAN diminuto y las otras opciones numéricas experimentales activas,
el 8087 aislado ocupa 14.104 ALM a 48 MHz y 14.051 ALM a 50 MHz.
Son 8.170 registros y dos M10K en ambos ajustes. El setup Slow deja +1,507
y +1,525 ns. Pasan también los modelos Fast y ambos hold.
[48 MHz](../evidence/mister-fpatan-tiny-fit-48.json) ·
[50 MHz](../evidence/mister-fpatan-tiny-fit-50.json) · [FPATAN](fpatan-tiny.md).

Con el caso de multiplicador cero de los dos logaritmos también activo,
el ajuste del 8087 aislado ocupa 14.177 ALM a 48 MHz y 14.153 ALM a
50 MHz. Ambos usan 8.171 registros y dos M10K.

| Servicio interno | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | --- | --- |
| 48 MHz | +1,909 / +0,258 | +12,432 / +0,120 |
| 50 MHz | +1,017 / +0,254 | +11,437 / +0,119 |

[48 MHz](../evidence/mister-log-zero-fit-48.json) ·
[50 MHz](../evidence/mister-log-zero-fit-50.json) ·
[Logaritmos con multiplicador cero](log-zero-multiplier.md).

## Configuración conjunta con FBSTP fraccionario

El ajuste de la revisión experimental de [FBSTP](fbstp-fractional.md)
también incluye las opciones de F2XM1, FPTAN, FYL2X y FPATAN anteriores.

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | --- | --- |
| 48 MHz | 14.408 | 8.540 | 2 | +1,584 / +0,246 | +12,211 / +0,120 |
| 50 MHz | 14.424 | 8.540 | 2 | +1,235 / +0,253 | +11,379 / +0,119 |

El banco incluye el 8087 aislado, con puertos virtuales. Los relojes
externos de 8/10 MHz se simulan en los ensayos de pines. Quedan por
medir el chip y la placa.

[48 MHz](../evidence/mister-fbstp-fractional-fit-48.json) ·
[50 MHz](../evidence/mister-fbstp-fractional-fit-50.json).

## F2XM1 de exponente mínimo y FBSTP con la protección ampliada

| Configuración del 8087 aislado | Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| FBSTP con protección de semienteros 52–59 | 48 MHz | 14.443 | 8.540 | 2 | +2,053 / +0,247 | +12,402 / +0,119 |
| FBSTP con protección de semienteros 52–59 | 50 MHz | 14.408 | 8.540 | 2 | +2,067 / +0,253 | +12,000 / +0,119 |
| También F2XM1 de exponente mínimo | 48 MHz | 14.570 | 8.542 | 2 | +1,264 / +0,235 | +12,116 / +0,112 |
| También F2XM1 de exponente mínimo | 50 MHz | 14.552 | 8.542 | 2 | +1,262 / +0,255 | +11,562 / +0,119 |

Se incluyen las demás opciones numéricas experimentales y el bus digital
del coprocesador. Son ajustes internos de MiSTer con puertos virtuales.
[FBSTP 48 MHz](../evidence/mister-fbstp-wide-fit-48.json) ·
[FBSTP 50 MHz](../evidence/mister-fbstp-wide-fit-50.json) ·
[F2XM1 48 MHz](../evidence/mister-f2xm1-minimum-fit-48.json) ·
[F2XM1 50 MHz](../evidence/mister-f2xm1-minimum-fit-50.json).

## Referencia anterior del 18 de noviembre de 2026

MiSTer/DE10-Nano, Cyclone V 5CSEBA6U23I7. Se ha medido la habilitación local de los registros aritméticos. [Configuración, resultados y pruebas](decoder-control-timing.md).

| Servicio interno | ALM | Registros | M10K | Slow setup / hold (ns) | Fast setup / hold (ns) |
| --- | ---: | ---: | ---: | --- | --- |
| 48 MHz | 9325 | 5441 | 2 | +2,777 / +0,258 | +12,522 / +0,120 |
| 50 MHz | 9326 | 5441 | 2 | +1,744 / +0,259 | +11,633 / +0,120 |

Ambos ajustes usan puertos virtuales y pasan setup y hold en los dos modelos del banco. Los perfiles externos de 8 y 10 MHz se han contrastado en simulación. Quedan pendientes la temporización original por instrucción, la integración y la placa.

# Historial MiSTer del 17 de noviembre de 2026

Destino: **MiSTer/DE10-Nano, Cyclone V5CSEBA6U23I7**. Tras registrar la
[preparacion FPREM](remainder-preparation.md), la misma fuente mide:

| Servicio interno | ALM | Registros | M10K | Slow setup/hold ns | Fast setup/hold ns |
| --- | ---: | ---: | ---: | --- | --- |
| 48 MHz | 9391 | 5440 | 2 | +2.014 / +0.258 | +12.439 / +0.122 |
| 50 MHz | 9420 | 5440 | 2 | +1.173 / +0.253 | +11.501 / +0.118 |

Los dos analisis internos pasan. Objetivos externos8/10 MHz probados con perfiles
sinteticos de flancos; reloj original, calendarios por instruccion, I/O y placa
siguen sin cualificar. Quartus Lite21.1.0 Build842, puertos virtuales,1664 bits
logicos; no bitstream ni CPU anfitriona/perifericos. Trascendentales generales
pendientes desactivadas: **no es el tamano final del8087 completo**.

La etapa anterior de [operandos aritmeticos](operand-preparation.md) dio9394 ALM/
5180 registros y setup+0.493 ns a48 MHz. No sumar registros a ALM ni convertir
estos recursos a LE/M9K del Cyclone IV. La historia siguiente se conserva.

# Historico Cyclone IV,2026-11-06

La ultima instantanea ajusta **20580 LE,4823 registros y dos M9K** en
EP4CE55F23C8, Quartus Prime Lite21.1.0 Build842, con puertos virtuales.
Los registros forman parte del uso de LE; no se suman otra vez.
Memoria logica1664 bits; cero multiplicadores9-bit y cero PLL.
Incluye el8087 implementado, seguimiento de cola CPU, arbitraje/memoria y pines
digitales. No incluye la CPU anfitriona, perifericos ni un core de PC.
FPTAN/F2XM1 generales desactivados y las restantes trascendentales no estan
incluidos como si ya estuvieran terminados. Por tanto no es el tamano final.

| Instantanea | LE de sintesis | LE tras fit | Registros | M9K | Slow setup ns a48 MHz |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base0a72e44 | 21331 | 21223 | 4716 | 2 | -17.225 |
| FSCALE registrado | 21269 | 21142 | 4803 | 2 | -13.456 |
| Ademas restauracion aritmetica | 20934 | 20812 | 4823 | 2 | -11.146 |
| Detector equilibrado intermedio | 20650 | 20552 | 4823 | 2 | -10.331 |
| Final, cero explicito | 20712 | 20580 | 4823 | 2 | -9.636 |

Todos los analisis, fits y extracciones STA terminaron sin error de ejecucion.
Todos estos objetivos48 MHz fallan setup en slow1200mV85C: los resultados
passed=false se conservan. En la ultima instantanea: slow hold+0.428 ns, fast
setup+7.490 ns y fast hold+0.175 ns. No se promete48 MHz,10 MHz de CPU,
relojes8087 originales, presupuestos I/O ni funcionamiento en placa. La FPGA es
una referencia de medida, no el destino final.

Se reducen643 LE frente a la base con el mismo alcance de interfaz, y la peor
holgura mejora7.589 ns. La antigua cifra16430 LE media otra composicion sin
bus integrado y no es una comparacion directa.895 LE/una M9K era control/cargas.
No se suman areas aisladas para estimar una composicion que no se ha medido.

Fuentes/recetas/avisos/informes de cada instantanea estan fijados por SHA en la
evidencia y conservados fuera del repositorio. El runner no invoca assembler ni
programador; no se genero bitstream. Se mantienen aparte fuenteQSF de entrada y
anotaciones que Quartus agrega. Las medidas intermedias no se atribuyen a los
bytes finales. El RTL final y sus pruebas son reproducibles con
tools/measure_current_resources.py y las regresiones registradas.
