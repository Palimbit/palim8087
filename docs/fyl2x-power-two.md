# FYL2X con X potencia de dos

Se admite por opción experimental `EXPERIMENTAL_FYL2X_POWER_TWO=1`, desde el
secuenciador hasta el adaptador de pines. La configuración ordinaria sigue
con valor cero. El dominio ensayado es X normal, positiva y potencia de dos,
Y normal de ambos signos, con resultado normal, cero para X=1 y desbordamiento.
Se aceptan PC24, PC53 y PC64 y las cuatro direcciones RC. El contrato
documentado `ST(1) × log₂(ST(0))`, con sustitución de ST(1) y pop, procede
del apéndice de instrucciones del [Intel 8086 Family User’s Manual Numerics Supplement](https://www.pcjs.org/documents/manuals/intel/8087/).

Para X=2^e, el RTL usa el producto entero exacto del significando de Y y
`|e|`, normaliza y emplea el redondeador de la aritmética con sticky fijado a
uno. Este último detalle y P aun en productos exactos reproducen los datos
de E8087 1.3. En X=1 y Y normal el resultado de este perfil es cero con el
signo de Y y P. Durante una excepción de precisión sin máscara se escriben
los datos, se publica el pop y se entrega P en la fase de metadatos del
pop. IEM sólo controla la salida física digital de interrupción modelada.
Los casos fuera del dominio de la opción conservan el rechazo diagnóstico.

- 936 observaciones previas y 184 independientes en E8087, con los tres PC
  y los cuatro RC. 1505 vectores de unidad, 55.577 comprobaciones.
  [Recibo de unidad](../evidence/fyl2x-power-two.json).
- 1152 vectores de secuenciador, 50.679 comprobaciones con la opción activa,
  más 48 vectores y 1848 comprobaciones con valor cero. Se verifica respuesta,
  punteros, payload y pop, P posterior, IEM, FLDCW durante la lectura y
  FNINIT. [Recibo de secuenciador](../evidence/fyl2x-power-two-sequencer.json).
- Pruebas desde ESC y FRSTOR para FYL2X y FPTAN, con ambos modos de bus.
  Se comprueban 672 escenarios, 3.060.918 aserciones y 46.704 ciclos físicos
  simulados. Cada concesión devuelve el bus un reloj externo tras T4.
  FRSTOR conserva la barrera de cabecera y los acuses.
  [Recibo de pines](../evidence/transcendental-pins.json).

El mismo banco de referencia cuantificó las diferencias frente al redondeo
matemático nearest/even en entradas definidas PC64/RC0. FYL2X general difiere
en 15/296, FPATAN en 19/294 y FYL2XP1 en 40/332. Estos casos mantienen
separadas la exactitud matemática y la reproducción de E8087.
[Resumen de la campaña binaria](../evidence/binary-transcendentals-summary.json).

La [opción de multiplicador cero](log-zero-multiplier.md) añade X normal general para ese caso.

## Desbordamiento

El exponente se compara después del redondeo, incluido el acarreo.
Con O sin máscara, se resta 24.576 del exponente sesgado y se entregan O/P
después de escribir los cinco limbs y retirar ST(0). Con O enmascarada,
RC0 y RC3 entregan infinito con O/P. RC1 y RC2 seleccionan infinito o el
máximo finito de 64 bits según signo, con P. Esta matriz reproduce 4.128
ejecuciones de E8087, entre ellas 244 desbordamientos causados por el
redondeo. El perfil conserva la respuesta propia del secuenciador y la
máscara original de la instrucción capturada al comenzar.

Pasan 5.280 vectores del secuenciador y 48 controles con la opción apagada.
Un vector de desbordamiento falla al restaurar los módulos de la revisión
anterior. Se recorren 3.888 escenarios de pines con FRSTOR seguido de ESC,
270.216 ciclos de transferencia y retorno RQ/GT un reloj después de T4.
Se observan cuatro relojes entre ciclos sin espera y se conserva la
validación previa de cabecera. [Captura y regresiones](../evidence/fyl2x-power-two-overflow-20261119.json).

La fase siguiente añade desbordamiento con X general bajo O enmascarada cuando la magnitud se decide por una cota. [Fronteras de FPATAN y FYL2X](transcendental-boundaries-20261119.md).

Quedan los demás casos de FYL2X general para Y distinto de cero, entradas especiales,
contraste con un 8087 físico y tiempos originales. Los datos de
E8087 son referencia software. Las pruebas digitales cubren objetivos de
8 y 10 MHz externos en modelos de reloj de servicio de 48 y 50 MHz.

## FYL2X en PC53 cerca de una potencia de dos

La opción admite también las ocho palabras normales adyacentes a
cada lado de una potencia `2^k` cuando `32 ≤ |k| ≤ 16383`,
Y es normal y la palabra redondeada queda decidida con un margen de
64 unidades del significando completo. En esa entrada
`|log₂(X) − k| < 2^-59`. La contribución relativa del residuo
es menor que `2^-64`. Se reutiliza el producto exacto de Y por k.

La primera guarda deja un intervalo de ±64 unidades alrededor del punto medio de
PC53 para RC0 y alrededor de cada frontera para RC1, RC2 y RC3.
Las 2.446 palabras admitidas coinciden con E8087 y con una comprobación
independiente de intervalos. En los 498 rechazos se registran 32
diferencias entre aproximar por k y la palabra observada. Una prueba
exploratoria de otros 504 productos en fronteras exactas con k impar
coincide con el redondeo del logaritmo matemático. La primera revisión conservaba el rechazo también en las fronteras exactas.

Pasan 10.136 vectores de secuenciador y 5.952 recorridos conjuntos
de pines con 413.664 ciclos de transferencia. Se comprueban la opción
inactiva, O sin máscara fuera de rango, PC24, el exponente inferior
y la novena palabra fuera de la vecindad. Las cinco escrituras preceden
al pop y a P.
[Recibo, ajuste y casos de frontera](../evidence/fyl2x-near-power-pc53-20261119.json).

### Fronteras exactas en PC53

Cuando el producto por k cae exactamente en el punto medio en RC0
o en la rejilla de PC53 para RC1/2/3, el signo del residuo decide
el vecino. El residuo tiene magnitud estrictamente menor que una
unidad de significando a 64 bits. Se conserva el redondeador
común para una magnitud que aumenta. Si disminuye, se elige el
límite inferior del punto medio, la palabra de la rejilla o su
predecesora, según signo y RC. Al cruzar por debajo de una potencia
de dos se usa el significando máximo PC53 del exponente anterior.
Los casos ambiguos no exactos y el límite superior de rango
siguen sujetos a rechazo diagnóstico.

En las 824 ejecuciones nuevas de E8087 1.3 coinciden palabra, P,
TOP y etiqueta con el oráculo de intervalos. Incluyen 48 cambios
de exponente. La revisión 1.1, enlazada con la interfaz 1.3, da
otra palabra en 512 casos y coincide en 823 con el redondeo
matemático a 64 bits, pese a PC53 en la palabra de control.
FNSAVE y FSTP coinciden entre sí en 116 casos repetidos
con otro enlazado, incluidos 64 en los que difieren las revisiones.
La opción experimental sigue la rama 1.3, coherente con el resultado
analítico PC53. El PCS 86 físico queda como árbitro de la diferencia.

Pasan 10.976 vectores activos y 48 con la opción
inactiva, además de 6.176 recorridos de pines con 429.232 ciclos.
El caso de control falla al restaurar el módulo anterior. Las
cinco escrituras preceden al pop y a P. El bus sin espera conserva
cuatro relojes por ciclo y RQ/GT devuelve la concesión un reloj
después de T4 en cada recorrido. Quedan las rutas generales,
el contraste en silicio y el tiempo nativo de ejecución.
[Resultados y huellas](../evidence/fyl2x-ties-and-general-probes-20261119.json).
