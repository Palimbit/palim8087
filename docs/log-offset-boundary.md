# FYL2X y FYL2XP1 con producto en el límite inferior

Con la opción experimental `EXPERIMENTAL_LOG_TINY_FULL` y la máscara
de precisiones `1101`, el multiplicador Y puede ser normal de cualquier
signo y exponente. La opción permanece desactivada por defecto.

| Operación | Desplazamiento | Exponente de su magnitud en esta ampliación |
| --- | --- | --- |
| FYL2XP1 | X | −78 a −16 |
| FYL2X con 0 < X < 1 | X − 1 | −64 a −16 |
| FYL2X con X > 1 | X − 1 | −63 a −16 |

La separación entre números representables es menor por debajo de uno.
El [tramo previo de FYL2XP1](fyl2xp1-tiny-boundary.md) llega hasta
−16382. Se mantiene la exclusión de la precisión reservada. La guarda
anterior exigía que el exponente del desplazamiento más el exponente
sesgado de Y sumasen al menos dos. Esta condición excluía incluso
productos que se normalizan al final. Al habilitar la opción se admite
el intervalo inferior y se reutiliza el redondeo del producto con UM,
PM, IEM y C1 del tramo previo. La modificación se limita a la admisión
en el productor. El secuenciador conserva el momento de la escritura,
la actualización de TOP y el acuse.

## Evidencia observada

- E8087 1.3 coincide en 1.938 referencias anteriores y 2.680 nuevas,
  con 886 entradas al manejador en el lote nuevo. El plan fijó antes
  de la captura las palabras, etiquetas, estado definido (3A3Fh) y
  eventos. Se probaron todos los exponentes representables de la tabla
  para ambos signos del desplazamiento, PC24/53/64 y cuatro redondeos.
  Los significandos y combinaciones de máscaras son una muestra.
- Los enlaces de E8087 usan bases 75F00h y 75C00h, con separaciones
  de 240 y 192 respectivamente. Se verificaron ambas huellas y se
  cruzaron 16 casos por operación y sentido. Las 64 repeticiones
  conservaron resultado, estado, etiqueta, eventos y control.
- El secuenciador pasa 4.618 entradas distintas con publicación de C1
  y las mismas 4.618 sin ella. Son 2.835.390 comprobaciones por perfil.
  Cuatro controles negativos confirman la exclusión con la opción apagada.
  108 cancelaciones FNINIT en 24 contextos comprueban pausas y reintentos
  sin acuse, interrupción ni cambio de TOP prematuros.
- Pasan 29.346 históricos (29.320 admitidos y 26 rechazos previstos),
  64 controles con productor desactivado, las regresiones anteriores de
  8.160 y 2.592 casos por C1, 960 por estado de la opción y 73 perfiles
  de Verilator. Cuatro antiguos rechazos FYL2XP1 con exponente −16
  se contrastaron directamente con E8087.
- En pines se ejecutaron 326 escenarios FYL2X y 340 FYL2XP1 por
  combinación de 8086/8088, 8/10 MHz externos y 48/50 MHz internos.
  Las 5.328 ejecuciones cubrieron 370.296 ciclos. Las ráfagas sin
  espera mantuvieron cuatro relojes y RQ/GT volvió en T4+1 en cada caso.
- [Ajuste aislado](current-resources.md) con puertos virtuales a 48 MHz
  internos, 19.865 ALM, 10.374 registros, dos M10K y +1,620 ns de setup.
  Los 50 MHz se usaron en simulación.

## Reproducción y límites

Usar `tools/probe_log_offset_holdout.py` para la captura y
`tools/check_log_offset_boundary.py` con `--previous` apuntando a
`offset-scout/result.json` de la fase anterior. Para las cancelaciones
usar `tools/check_log_tiny_cancel.py --offset` sobre el lote nuevo.
En `tools/check_round_c1_pins.py` seleccionar `--log-tiny-full` y ejecutar
una vez por cada valor de `--log-operation` (fyl2x y fyl2xp1).
Las rutas y huellas están en el [recibo](../evidence/log-offset-boundary-20261212.json).
El [plan físico](../evidence/log-offset-physical-plan-20261212.json)
se reproduce con `tools/plan_log_tiny_normal_physical.py --offset`.

La [ampliación posterior](log-factor-reduction.md) revisa los bits descartados en la
[reducción por factores](transcendental-boundaries-20261119.md#pseudodivisión-para-desplazamientos-mayores)
desde −15. La coincidencia con el software y la simulación del protocolo
dejan pendientes la medición del chip original y el ajuste completo
del PC1512. Esta revisión carece de prueba en placa.
