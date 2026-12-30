# F2XM1: captura de vecinos y transferencia antes del desplazamiento

Fecha 2026-11-18. E8087 1.3, palabra de control 03FF, precisión completa y redondeo al más próximo. El contraste es software. El algoritmo y los calendarios del 8087 físico siguen por confirmar.

Se reprodujeron los 440 argumentos archivados, incluidos los 21 desacuerdos, y se midieron 554 vecinos nuevos. Los 21 desacuerdos se repitieron con otro mapa de segmentos. En los 994 puntos, E8087 devuelve el vecino inferior matemático o el valor matemático redondeado al más próximo. No hubo descensos en las 52 ventanas de 17 entradas consecutivas.

En 28 de 31 ventanas centradas en umbrales del reductor, el único cambio de al menos 100 instrucciones de invitado aparece en el mismo par de entradas que el cambio de factores del modelo. El umbral de 100 se eligió para describir esta captura. Los otros tres cambios de recorrido quedan sin identificar con ese indicador. El contador sólo mide la ejecución del software entre dos marcadores y no observa la microarquitectura del 8087 ni su latencia.

## Hipótesis durante la reconstrucción

Se ensaya la división inicial del N/D previo y se modela por separado la transferencia que alimenta cada desplazamiento. Con el cociente inicial y y los factores recorridos en orden inverso:

```text
t = floor67(1 + y)
y = odd67(y + t / 2^i)
```

Se compara el cociente inicial truncado a 66 bits con el redondeado al más próximo a 67 bits. `odd67` guarda la existencia de una cola en el último bit retenido. Es una operación del modelo y no se identifica con el comportamiento físico del sticky. Se mantiene el reductor y el productor de N/D del perfil corto. Las entradas sin factores conservan la predicción anterior. Las dos implementaciones de comprobación, Q192 y Fraction, se contrastaron en 38.192 verificaciones.

| Conjunto PC3/RC0 | Perfil anterior | Cociente floor66 | Cociente nearest67 |
| --- | ---: | ---: | ---: |
| 440 originales | 419 | 428 | 429 |
| 554 vecinos nuevos | 522 | 545 | 544 |
| 965 argumentos independientes | 899 | 930 | 936 |

Con nearest67 se reproducen 12 de las 21 discrepancias originales y se introducen dos discrepancias nuevas en los 440. Quedan 11 desacuerdos en el conjunto original. En la muestra independiente corrige 44 discrepancias y introduce siete. La muestra se seleccionó por exponente mediante semilla fija, excluyendo los argumentos de los recibos anteriores y los de las ventanas. Sus respuestas no se usaron para elegir estas dos hipótesis.

El resultado acota una pérdida de precisión plausible en la transferencia previa al desplazamiento. Los desacuerdos en los tres grupos impiden adoptar este perfil como implementación. Sigue pendiente confirmar qué campos y qué redondeo aplica el coprocesador físico. No se ha modificado el RTL ni el comportamiento de la ISA.

## Reproducción

`tools/probe_f2xm1_neighborhood.py` usa la pareja privada ya escaneada y el banco entero guardado de E8087. `tools/check_f2xm1_neighborhood.py` comprueba los perfiles y la captura alternativa. Los recibos brutos, la receta de la muestra independiente y los barridos se conservan en `<builds>/palim8087-f2xm1-20261118/build`. El recibo `evidence/f2xm1-neighborhood-analysis.json` fija los hashes de observaciones, plan, perfiles, fuentes y resultados por caso.
