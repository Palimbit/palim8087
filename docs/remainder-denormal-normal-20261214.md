# FPREM con dividendo desnormal y divisor normal

Fecha 2026-12-14. Se cubre ST(0) desnormal canónico, con exponente
codificado cero, J=0, significando no nulo y etiqueta especial.
ST(1) debe ser normal finito y tener etiqueta válida. El cociente
matemático es cero. El divisor conserva el mismo efecto con ambos signos.

| Condición | Qué se publica |
| --- | --- |
| D sin máscara | D previa. ST(0) y su etiqueta se conservan, con cero escrituras de resultado |
| D enmascarada y exponente codificado del divisor entre 2 y 32766 | Signo y significando originales con exponente 1 y etiqueta válida. D sola |
| D enmascarada, exponente del divisor 1 y U sin máscara | Significando normalizado y exponente ajustado en +24576, etiqueta válida, D+U |
| D y U enmascaradas, exponente del divisor 1 | Exponente cero y redondeo en PC24/53/64. D siempre, U en cercano o truncado y P si se descartan bits |

En el camino gradual se conserva el signo de cero y la etiqueta cero.
Un significando no nulo recibe etiqueta especial, incluido J=1 tras el
redondeo. Si la entrada D está enmascarada, los cuatro CC brutos se
escriben a cero y se cualifica C2. En la excepción D previa se mantiene
la política de conservación del RTL. Los códigos de condición brutos
observados en E8087 tras D previa siguen reservados para el chip.
El caso de PC reservado en la ruta gradual sigue fuera de cobertura.

La conversión al exponente de trabajo 1 y el retorno por comparación
de exponentes concuerdan con la rutina de operandos especiales y el
flujo de FPREM del listado analizado. El camino de normalización llama
al mismo ajuste de rango que FSCALE. La regla de PC/RC y los flags
concretos se verifican por separado con E8087. Se consultó la ventana
FPREM del listado fijado por SHA-256 en RAM. [Análisis de SPECIAL_VAL y J16](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html) · [Listado de investigación usado para el control de flujo](https://github.com/a-mcego/granite/tree/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc).

La descripción general de Intel en S-70 habla de normalización y el
manual ASM86 caracteriza el resto como exacto. El flujo anterior
distingue la salida rápida y la llamada posterior al ajuste de rango
para este par especial. Los valores de palabra, etiqueta, U y P se
tratan como observaciones de software respaldadas por ese flujo.
[Suplemento numérico de Intel, índice del archivo](https://mark-ogden.uk/files/intel/publications/) · [Manual de referencia ASM86 de Intel, 121703-003](https://studylib.net/doc/27818999/121703-003-asm86-language-reference-manual-nov83).

El secuenciador conserva TOP y ST(1). El resultado, la etiqueta,
los flags y cualquier excepción posterior U/P esperan los cinco
acuses de escritura. Se comprueba cancelación por INIT durante
lectura, espera numérica y escritura parcial. Las cadenas de C2
usan la misma regla si una reducción deja un dividendo desnormal.

## Evidencia

- Coinciden 10.359 contextos con E8087 1.3, incluidos
  3.224 nuevos y los 58 de la revisión de noviembre.
  Las 665 repeticiones del runtime 1.1
  tienen 6 diferencias de D con divisor normal, todas en U
  sin máscara. La palabra ajustada y la etiqueta coinciden. El RTL sigue 1.3.
- Pasan 20.763 contextos del secuenciador y
  4.450.927 comprobaciones. Se detectan
  16 variantes con defectos. Se verifican
  13.968 casos de unidad D,
  13.968 contextos D y
  252 cadenas completas. La comparación
  de modelos conserva 42.100 respuestas y
  limita los cambios a D enmascarada con divisor normal y J=0.
- Pasan 5.064 escenarios de pines y 351.944
  ciclos en ocho perfiles 8086/8088 a 8/10 MHz externos y 48/50 MHz internos.
  La cadencia elegible se mantiene en cuatro relojes y RQ/GT un reloj
  después de T4. También pasan 12 perfiles D
  con READY libre o variable. [Ajuste aislado en MiSTer](current-resources.md).
- Se reservan 85 recetas DOS nuevas y se reutilizan
  58. Incluyen las diferencias entre
  revisiones y quedan pendientes de la captura física. Se comprueba
  la lectura del entorno antes de FNCLEX y del resultado guardado después,
  incluida la captura de P sin máscara.

## Reproducción

1. Ejecutar `tools/probe_fprem_raw_tiny.py --output <directorio>`.
2. Ejecutar `tools/check_fprem_raw_tiny.py` con `--capture` y la ruta de Icarus.
3. Ejecutar `tools/check_remainder_denormal.py`,
   `tools/check_remainder_denormal_loop.py` y `tools/audit_remainder_denormal_delta.py`,
   además de las regresiones de preparación, reducción parcial y resto general.
4. Reservar observaciones con `tools/plan_fprem_raw_tiny_physical.py`.
   [Plan DOS](../evidence/fprem-denormal-normal-physical-plan-20261214.json).

Quedan la comprobación en el PCS 86, los tiempos nativos, los cocientes
excluidos `64^N+1` y `64^N+2` y las parejas especiales fuera de las
guardas. [Recibo con hashes y configuración](../evidence/fprem-denormal-normal-20261214.json).
