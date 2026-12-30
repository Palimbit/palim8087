# FSCALE con desnormal y salida de rango

Fecha 2026-12-14. Continuación de la
[ruta para exponente interno en rango](scale-denormal-finite-20261214.md).
Se considera un desnormal canónico no nulo en ST(0) con etiqueta especial,
D enmascarada y un factor normal válido en ST(1). Sea n el factor truncado
hacia cero. El exponente de trabajo es n + 1.

| Salida | Resultado | Excepciones |
| --- | --- | --- |
| n negativo, U enmascarada, PC24/53/64 | Desplazar y redondear a la unidad de la precisión elegida. Exponente cero, con etiqueta especial para un desnormal y etiqueta cero para ±0. | D, U en cercano o truncado, P si se descartan bits no nulos. |
| n negativo, U sin máscara, −24.576 ≤ n ≤ −1 | Exponente de trabajo más 24.576. Etiqueta válida y significando íntegro. | D y U. |
| n = 32.766 o 32.767, O enmascarada | Infinito con signo en cercano, truncado o en el modo dirigido que aumenta magnitud. En el otro modo dirigido se conserva el significando con exponente 7FFEh y etiqueta válida. | D y P. También O en cercano o truncado. |
| n = 32.766 o 32.767, O sin máscara | Exponente de trabajo menos 24.576. Etiqueta válida y significando íntegro. | D y O. |

El bit J de las salidas no normalizadas conserva su cero. PC se captura al
aceptar la instrucción y el redondeo gradual usa un solo cálculo de GRS, con
la precisión capturada. La ruta de desnormal comparte la unidad de FSCALE.
El control de retiro publica únicamente ST(0). El resultado, las etiquetas,
las excepciones pendientes y la respuesta esperan los cinco acuses de RAM.
Los acuses de FRSTOR, la adquisición del bus y la devolución RQ/GT mantienen
su protocolo. La precedencia de D sin máscara se comprueba por separado. Los
CC se guardan en la captura cruda como diagnóstico, sin cualificar C1.

El análisis del 8087 describe el ajuste del exponente sin máscara, la
creación del desnormal y su redondeo a la precisión seleccionada. También
muestra que la salida dirigida de magnitud menor con O enmascarada conserva
el significando de un temporal con J=0. Los flags exactos por modo se
contrastan con E8087 1.3. [Análisis de FSCALE en el 8087](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html) ·
[Suplemento numérico de Intel, índice del archivo](https://mark-ogden.uk/files/intel/publications/).

## Evidencia

- 7.168 coincidencias con E8087 1.3 de palabra,
  etiqueta y flags. Se capturaron también 576
  controles dentro de rango u observaciones de diagnóstico. Otra exploración
  confirmó 19.872 palabras y flags dentro de la guarda.
- 18.240 contextos de secuenciador, con
  3.932.435 comprobaciones, y 8
  fallos deliberados detectados. INIT cancela dos salidas de rango nuevas y
  las rutas de la fase anterior. Pasan 12.320
  secuencias históricas, la regresión de FPREM y 74 perfiles de lint.
- 1.440 escenarios de pines en ocho perfiles
  8086/8088, a 8/10 MHz visibles y 48/50 MHz internos. Los
  100.080 ciclos mantienen la cadencia elegible
  de cuatro relojes y RQ/GT un reloj después de T4. FSCALE usa los registros
  y todas las cesiones se deben al FRSTOR inicial.
- El ajuste aislado conserva margen interno a 48 MHz en MiSTer.
  [Ocupación del componente](current-resources.md).

## Límite pendiente

La [revisión posterior de la palabra extrema](scale-exponent-word-20261214.md)
cubre n < −24.576 con U sin máscara para un desnormal canónico en ST(0).
La [revisión con entrada normal](scale-normal-extreme-20261214.md) cubre los
ajustes extremos de U y O en ese dominio. Quedan D enmascarada en ST(1),
los no normalizados generales, PC reservado en U gradual y la validación
del chip físico.

## Reproducción

Los programas escriben bajo el directorio de compilación. Se usa E8087
1.3 enlazado y verificado por el ejecutor del proyecto.

1. Ejecutar `tools/probe_scale_denormal_range.py --output <directorio>`.
2. Ejecutar `tools/check_scale_denormal_finite.py` con `--capture` de la
   fase finita, `--range-capture` de esta fase y `--iverilog-bin`.
3. Ejecutar `tools/check_scale.py` y `tools/check_lint.py`.
4. Reservar las recetas con `tools/plan_scale_denormal_range_physical.py`.
   [Plan DOS](../evidence/fscale-denormal-range-physical-plan-20261214.json).

[Recibo con hashes y configuración](../evidence/fscale-denormal-range-20261214.json).
