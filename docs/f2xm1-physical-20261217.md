# F2XM1 según el 8087 original, 2026-12-17

La [captura del PCS 86](pcs86-capture-20261216.md) contiene 9.913 casos de
F2XM1. El RTL deja los tres productores que seguían a E8087 1.3 y calcula
F2XM1 en la misma unidad serie que los logaritmos, `palim8087_logarithm`. El
[modelo entero](../verification/f2xm1_physical_reference.py) describe la
regla completa.

| Tramo | Comportamiento medido en el Intel D8087-2 |
| --- | --- |
| 2^-63 ≤ X ≤ 1/2 | La reconstrucción PC64 de E8087. PC y RC no cuentan: se suma media unidad de la palabra de 64 bits y se trunca. P activa y C1 a cero |
| 0 < X < 2^-63 | X dividido por log2(e) de 64 bits, `B8AA3B295C17F0BB`, con 67 bits y sticky. Redondea con PC y RC como FYL2X |
| Subdesbordamiento | Como FYL2X: U tras redondear, sin U en RC dirigido enmascarado, C1 frente a la palabra completa |
| ±0 | Se conserva el operando, sin banderas |

E8087 aplica en la ruta general rutas propias de PC24 y PC53, que el RTL
anterior copiaba. Incluyen una salida no normalizada en PC53. El chip no las
tiene: con PC24 y PC53 da la misma palabra que con PC64.

## Contraste del secuenciador con el chip

Cada caso exige palabra, etiqueta, banderas, TOP y C1.

| Grupo | Coinciden | E8087 1.3 |
| --- | ---: | ---: |
| 2^-63 ≤ X ≤ 1/2, PC64 | 4.077/4.077 | 4.077/4.077 |
| 2^-63 ≤ X ≤ 1/2, PC24 y PC53 | 3.688/3.688 | 40/3.688 |
| 0 < X < 2^-63 | 2.088/2.088 | 674/1.968 |
| ±0 | 60/60 | 60/60 |

La columna de E8087 compara palabra y banderas en las filas cargadas con FLD;
las 120 restauradas con FRSTOR, todas diminutas, ya daban 8 diferencias.
También pasan 140.000 vectores aleatorios contra el modelo, la mitad de
F2XM1, 10.000 con pausas y los escenarios de cancelación de los logaritmos en
el secuenciador. No se han repetido los escenarios de pines ni se ha probado
en placa. [Recibo](../evidence/f2xm1-physical-20261217.json).

## Circuito

F2XM1 reutiliza el sumador de 70 bits, los registros A, B y Q, la división,
el redondeo y el subdesbordamiento gradual de los logaritmos. La ruta
general reduce X con la tabla TERMS de los logaritmos, calcula el término
cuadrático con dos productos serie, divide y multiplica de vuelta por cada
1+2^-k. La ruta diminuta es una sola división. El caso más largo probado
tarda 370 pasos de servicio, unos 77 ciclos de un 8087 a 10 MHz. Intel documenta de 310 a 630 ciclos.

| Ajuste a 48 MHz | Antes | Ahora |
| --- | ---: | ---: |
| ALM del perfil completo | 17.581 | 15.088 |
| Registros | 9.020 | 7.564 |
| ALM de la unidad compartida | 635 | 1.010 |
| ALM de los tres productores de F2XM1 | unos 2.870 | 0 |

Holguras slow +2,340 / +0,258 ns y fast +12,531 / +0,120 ns.

    python tools/check_f2xm1_pcs86.py --texts TEXTOS --iverilog-bin BIN --output SALIDA
    python tools/check_logarithm.py --iverilog-bin BIN --output SALIDA [--exponential 1]

## Opciones retiradas

`EXPERIMENTAL_F2XM1` habilita ahora F2XM1 completo. Sustituye a
F2XM1_PRECISIONS, F2XM1_GENERAL, F2XM1_GENERAL_PC0 y F2XM1_GENERAL_PC53. En
`pin_slice` y sus envoltorios el nombre pasa de `EXPERIMENTAL_F2XM1_GENERAL`
a `EXPERIMENTAL_F2XM1`, y en `measure_current_resources.py` de
`--experimental-f2xm1-general` a `--experimental-f2xm1`. Los productores
antiguos quedan en `rtl/experimental` sin uso. Sus informes y comprobadores
describen E8087 y se reproducen con la revisión 082feb6.
