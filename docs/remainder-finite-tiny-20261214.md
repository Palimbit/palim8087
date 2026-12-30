# FPREM con dividendo diminuto y divisor normal

Fecha 2026-12-14. Se distingue el exponente codificado del dividendo
del exponente que tendría después de normalizarse. El divisor es
normal finito y el dividendo admisible tiene exponente finito distinto
de cero, J=0 y etiqueta válida.

| Condición | Palabra devuelta | Excepciones |
| --- | --- | --- |
| Exponente codificado de ST(0) menor que el de ST(1) | Copia completa de ST(0), tanto si podría normalizarse como si quedaría por debajo del mínimo normal | Ninguna |
| Exponentes codificados iguales o mayores para ST(0), resto diminuto, U sin máscara | Significando normalizado y exponente ajustado en +24576, etiqueta válida | U |
| Exponentes codificados iguales o mayores para ST(0), resto diminuto, U enmascarada | Exponente cero y significando redondeado una vez en PC24/53/64 y RC, con el signo original | U en cercano o truncado. P cuando se descartan bits |

En la salida gradual, cero tiene etiqueta cero y cualquier significando
no nulo conserva etiqueta especial, incluido J=1 tras el redondeo. La
salida U sin máscara escribe el resultado normalizado exacto,
independientemente de PC y RC. Con P sin máscara, se publica el
resultado antes de comunicar la excepción. C2 se fija a cero y los
otros códigos quedan con valor bruto cero, con cualificación
conservadora de C2. ST(1) y TOP se conservan.

Con un dividendo desnormal canónico y divisor infinito, D enmascarada
promueve el exponente codificado de cero a uno y conserva signo y
significando, con etiqueta válida, D sola y C2=0. D sin máscara se
retira como excepción previa sin escribir ST(0). El RTL conserva su
política de códigos de condición en D previa. En los casos observados
E8087 devuelve C1 y C2 brutos a cero al guardar el contexto después de
D sin máscara. Queda pendiente comprobar ese detalle en el silicio.
Exponente cero con J=1 y PC reservado en el camino gradual se mantienen
fuera de cobertura.

Intel S-69 describe el desnormal convertido en no normalizado de
trabajo, S-70 describe la normalización del resto, S-73 el resultado
con infinito y S-81 los formatos de respuesta U. Las salidas rápidas y
la regla exacta de PC, RC, U/P se contrastan con E8087 1.3. [Suplemento numérico de Intel, índice del archivo](https://mark-ogden.uk/files/intel/publications/).

La normalización y el desplazamiento gradual reutilizan el
desplazador capturado. El camino gradual usa el redondeador común.
La publicación numérica, los flags y los códigos esperan los cinco
acuses de escritura y las pruebas detienen la operación en distintos
puntos con INIT. El caso D previo tiene cero escrituras.

## Evidencia

- Coinciden 7.077 contextos con E8087 1.3, incluidos
  4.621 de las rutas añadidas. Las 417
  repeticiones del runtime 1.1 tienen 46 diferencias, todas en U sin máscara.
  En ellas la palabra ajustada y la etiqueta coinciden. El RTL sigue 1.3.
- Pasan 14.189 contextos del secuenciador con
  3.161.790 comprobaciones. Se detectan
  12 variantes con defectos, incluidas las dos
  versiones previas, el borrado de P y la retirada anticipada. Pasan la
  regresión histórica, la reducción parcial, D con divisor finito,
  sus 252 cadenas completas, las pruebas
  de preparación y 74 perfiles de lint.
- Pasan 3.496 escenarios de pines, 242.968
  ciclos de bus y ocho perfiles 8086/8088 a 8/10 MHz externos y
  48/50 MHz internos. Los ciclos elegibles mantienen cadencia de cuatro
  relojes y RQ/GT un reloj después de T4. [Ajuste aislado en MiSTer](current-resources.md).
- Se reservan 140 recetas DOS nuevas. Incluyen los casos en que
  difieren las revisiones de software y esperan consolidación en la colección.

## Reproducción

Los generadores de la revisión `2b650be` reproducen este recibo histórico.

1. Ejecutar `tools/probe_fprem_raw_tiny.py --output <directorio>`.
2. Ejecutar `tools/check_fprem_raw_tiny.py` con `--capture` y la ruta de Icarus.
3. Ejecutar `tools/check_remainder.py`, `tools/check_remainder_preparation.py`,
   `tools/check_remainder_partial.py` y `tools/check_remainder_denormal.py`.
4. Reservar observaciones con `tools/plan_fprem_raw_tiny_physical.py`.
   [Plan DOS](../evidence/fprem-finite-tiny-physical-plan-20261214.json).

Quedan la confirmación en el PCS 86, los tiempos nativos, las
códigos de cociente de 64^N+1 y 64^N+2. El caso de [D con divisor normal](remainder-denormal-normal-20261214.md)
se amplía en la fase siguiente. Pendiente el refit del PC1512.
[Recibo con hashes y configuración](../evidence/fprem-finite-tiny-20261214.json).
