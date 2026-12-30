# FSCALE con subdesbordamiento enmascarado y entrada normal

Fecha 2026-12-14. Esta ruta recibe dos operandos finitos normales con
etiquetas válidas, U enmascarada y PC24, PC53 o PC64. Se trunca el
factor de ST(1) hacia cero y se calcula el exponente de trabajo. Al
quedar por debajo de 1, se desplaza el significando y se redondea una
sola vez según PC y RC. El signo se conserva.

| Salida del redondeo | Exponente y etiqueta |
| --- | --- |
| Significando cero | Exponente cero y etiqueta cero |
| Significando distinto de cero, incluido J=1 | Exponente cero y etiqueta especial |

Con redondeo al más cercano o truncado se señala U. Los modos dirigidos
pueden dar únicamente P o quedar exactos. P indica pérdida de bits.
Cuando P está sin máscara, el resultado se retira antes de comunicar
la excepción. Los cinco acuses de RAM preceden a la publicación de
la etiqueta, los flags y la respuesta al host. TOP y los demás
registros permanecen intactos.

En PC64, un desplazamiento de 64 distingue el empate exacto del
significando mayor que el punto medio. El primero da cero en cercano
par y el segundo da la unidad mínima. Desde 65 bits, el resultado
queda bajo ese punto medio. El modo dirigido que aumenta magnitud
puede devolver una unidad de la precisión elegida. También se ensaya
el desplazamiento máximo 32.768.

Con `EXPERIMENTAL_ROUND_C1` activo, se publica en la retirada el
incremento de magnitud del redondeo. La cualificación conservadora
de C1 permanece indefinida. El perfil ordinario conserva el bit
crudo anterior. Los bancos comprueban ambos perfiles y la
cancelación por INIT durante una escritura parcial.

Intel documenta el subdesbordamiento gradual y la etiqueta especial en
S-68. El análisis del 8087 muestra la conservación de GRS, el ajuste
a PC y la escritura de un exponente cero para cualquier significando
no nulo. También identifica la actualización de C1 al decidir el
incremento. Los límites de redondeo y las combinaciones de flags se
contrastan en E8087 1.3. [Suplemento numérico de Intel, índice del archivo](https://mark-ogden.uk/files/intel/publications/) ·
[Análisis del ajuste FSCALE](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html).

## Evidencia de software

Coinciden 6.048 observaciones E8087 1.3 en palabra, etiqueta, U/P y C1
crudo. Coinciden de nuevo los 192 controles de la fase anterior con
la regla actual, incluidas las 66 discrepancias localizadas de U
enmascarada. También coinciden 2.510 observaciones exploratorias.

El runtime 1.1 con la interfaz 1.3 repite 196 contextos. Hay tres
diferencias únicamente en P y una en el resultado y C1 de un empate
PC53. En este último, 1.3 entrega 80000010000000000000h y C1=0, y 1.1
entrega 80000010000000000800h y C1=1. La implementación sigue la
regla de 1.3 en las rutas contrastadas. Las cuatro diferencias se
incluyen en la próxima sesión con el chip original.

## Regresiones RTL y pines

- 53.952 contextos del secuenciador con C1
  desactivado y 14.848 con C1 activo. Pasan
  94.239 casos primitivos, 12.320
  secuencias históricas y 74 perfiles de lint.
- Se detectan 20 variantes con errores
  en el perfil ordinario, y otras dos con C1 activo. Incluyen el borrado
  de la guarda del desplazamiento 64, la promoción indebida a exponente 1
  y la publicación anticipada de C1.
- 4.144 escenarios de pines con C1 desactivado y
  1.920 con C1 activo. En ambos perfiles se usan 8086/8088
  a 8/10 MHz externos y 48/50 MHz internos. Los 421.448
  ciclos preservan cuatro relojes de cadencia elegible y RQ/GT un reloj
  después de T4. [Ocupación aislada en MiSTer](current-resources.md).

## Reproducción

1. Ejecutar `tools/probe_scale_masked_normal.py --output <directorio>`.
2. Repetir `tools/probe_scale_normal_extreme.py` para la matriz de U/O
   sin máscara con la referencia actualizada.
3. Ejecutar `tools/check_scale_denormal_finite.py` con las capturas
   previas y `--masked-capture`. Repetir la captura finita y la
   nueva matriz con `--round-c1` para el perfil que publica C1.
4. Ejecutar `tools/check_scale.py`, `tools/check_lint.py` y reservar
   los casos con `tools/plan_scale_masked_normal_physical.py`.
   [Plan DOS](../evidence/fscale-masked-normal-physical-plan-20261214.json).

Quedan la captura original, los tiempos nativos, PC reservado y las
parejas especiales fuera de las guardas documentadas.

[Recibo con hashes y configuración](../evidence/fscale-masked-normal-20261214.json).
