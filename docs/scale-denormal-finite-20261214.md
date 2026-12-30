# FSCALE con desnormal canónico y factor finito

Fecha 2026-12-14. Cambio en la ruta ordinaria de FSCALE del secuenciador, con
la prioridad anterior de las etiquetas cero y el mismo protocolo de retiro.

| Entrada restaurada | Máscara D | Efecto admitido |
| --- | --- | --- |
| ST(0) desnormal canónico con etiqueta especial, ST(1) normal con etiqueta válida, 1 ≤ trunc(ST(1)) ≤ 32765 | Enmascarada | ST(0) conserva signo y los 64 bits del significando, recibe exponente sesgado trunc(ST(1)) + 1 y etiqueta válida. Se señala D. |
| ST(0) desnormal canónico con etiqueta especial, ST(1) normal con etiqueta válida, −32768 ≤ ST(1) < 32768 y magnitud ≥ 1 | Sin máscara | D previa. Conserva los ocho registros, etiquetas y TOP. |
| ST(0) normal con etiqueta válida, ST(1) desnormal canónico con etiqueta especial | Sin máscara | D previa, antes del cálculo del factor. Conserva registros, etiquetas y TOP. |

La fracción del resultado mantiene J=0. Con exponente distinto de cero, esto
produce un formato no normalizado con etiqueta válida. El factor se trunca
hacia cero y se conserva íntegro en su registro de origen, incluidos los bits
fraccionarios. PC y RC carecen de efecto en este escalado exacto. Los CC de
FSCALE mantienen la cualificación indefinida del secuenciador. La publicación
de la palabra y de los metadatos usa los acuses de RAM existentes.

Intel describe en S-69 la conversión de D enmascarada a una representación
interna equivalente y en S-34 el dominio de escala. El flujo publicado por
Shirriff asigna etiqueta válida y exponente de trabajo 1 antes de sumar el
factor. Los pasos de almacenamiento dentro del rango conservan la fracción.
[Suplemento numérico de Intel, índice del archivo](https://mark-ogden.uk/files/intel/publications/) ·
[Análisis del chip original, FSCALE](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html).

## Evidencia

Reproducción en este orden, con la referencia enlazada E8087 1.3 y
`verification` en la ruta de módulos Python. Los tres comandos aceptan
`--output` en almacenamiento de compilación. El primero congela los
estímulos y genera el `result.json` que reciben los otros dos en
`--capture`.

1. `tools/probe_scale_denormal_finite.py`.
2. `tools/check_scale_denormal_finite.py`, con `--iverilog-bin`.
3. `tools/plan_scale_denormal_finite_physical.py`.

- 1.308 observaciones E8087 1.3, con contexto previo comprobado por
  FRSTOR/FNSAVE y datos de los ocho registros capturados tras la instrucción.
  Las 576 escrituras D enmascaradas y las 624 respuestas D sin máscara
  coinciden en palabra de 80 bits, etiqueta y excepciones. Otras 48
  observaciones de FSCALE y 60 de FPREM quedan para diagnóstico.
- El secuenciador supera 2.752 contextos y 500.178 comprobaciones. Se prueban
  ambas configuraciones de IEM, la retención del factor y las otras seis
  palabras, pausas, respuesta retenida y cancelación de escritura y
  excepción previa. Fallan los tres controles negativos previstos.
- Ocho perfiles de pines cubren 576 escenarios, 40.032 ciclos y 576 cesiones
  (todas de FRSTOR), a 8/10 MHz externos y 48/50 MHz internos, en 8086/8088.
  Conservan cuatro relojes entre ciclos consecutivos elegibles y devolución
  RQ/GT un reloj después de T4. READY variable y admisión de la cabecera se
  comprueban en las ondas. FSCALE es registro a registro.
- El [plan de captura DOS](../evidence/fscale-denormal-finite-physical-plan-20261214.json)
  reserva 188 recetas para consolidar, incluidas 60 de FPREM. La comparación
  de E8087 mantiene el carácter de evidencia de software. Los casos con D
  sin máscara requieren un arnés que controle la interrupción numérica.

La [revisión posterior de la salida de rango](scale-denormal-range-20261214.md)
cubre el resultado gradual y los ajustes acotados del exponente para O/U.
Quedan D en ST(1) con máscara, etiquetas incoherentes y casos no
normalizados generales. FPREM muestra diferencias del formato de
retorno y de C2 con pseudoceros y no normalizados diminutos. En particular,
E8087 devuelve literalmente 16 de las 20 entradas con divisor infinito y
normaliza o transforma los demás casos observados. Se conservó su muestra
con UM e imágenes crudas para contrastarla con un 8087.

[Recibo con hashes y configuración](../evidence/fscale-denormal-finite-20261214.json).
