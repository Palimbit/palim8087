# Perfil numerico FPTAN en RTL experimental

La [extension de ceros con signo](fptan-signed-zero.md) agrega -0 al perfil
experimental, conservando signo de Y y sin P nueva. Los contratos y recibos
anteriores mantienen su alcance historico; el contraste nativo sigue pendiente.

La [extension tiny y correccion visual del dominio](fptan-tiny-normals.md)
amplia el perfil hasta el menor normal positivo y confirma +0 como extremo
documentado. Las cifras/recibos anteriores conservan su alcance historico.

La [integracion posterior opt-in](fptan-instruction-experimental.md) conserva
la cobertura ordinaria y agrega el dominio numerico experimental y P. Los
recibos y contratos anteriores mantienen su alcance historico.

`rtl/experimental/palim8087_fptan_software_profile.sv` traslada el perfil
numerico ya contrastado con E8087 1.3. **Los 5954 pares X/Y registrados
coinciden exactamente con la simulacion RTL.** No es una cualificacion del
8087 fisico ni habilita FPTAN en el secuenciador de instrucciones.

## Contrato y alcance

Entrada: temporal de 80 bits. Admite ambos ceros y normales positivos de exponente
no sesgado -16382..-1 (extension posterior enlazada arriba), hasta `3FFEC90FDAA22168C234`. Devuelve X/Y temporales,
decisiones de reduccion, rechazo de dominio y contador de pasos de servicio.
Rechaza normales negativos, denormales, unnormals, especiales y entradas
fuera del rango probado. No calcula flags, excepciones o efectos de pila.
El CW no es una entrada de este bloque numerico: los controles de excepcion
y su integracion siguen fuera. Los registros E8087 incluyen los PC/RC ya
estudiados y permiten comprobar sus pares, no independencia universal.

Interfaz propia request/response: captura solo con ready/valid, una operacion
en curso, salida retenida hasta consumo, pausas por step_enable e INIT
prioritario que cancela tambien el producto serial hijo. Una respuesta
pendiente puede consumirse mientras el calculo esta pausado. Una peticion
nueva puede sustituir una salida consumida en ese mismo flanco habilitado.

## Implementacion

Reduccion serial de 67 bits con comparacion inclusiva y constantes generadas
desde los intervalos matematicos mas los offsets globales documentados en
[el candidato software](e8087-software-candidate.md). La herramienta verifica
los dieciseis literales contra esa generacion, no contra palabras de ROM.
La copia del residuo es literal, sin imponer un bit principal ni RNE64.

Se reutiliza el producto propio unsigned 64x64->128. De su cociente entero
se forma X=C-Q-1, C=3*2^62. Y se prepara como 12*s en campos de 68 bits.
Para las entradas pequenas se aplica el mismo contrato de escala que el
modelo software; para exponentes menores que -63 se devuelve X=1,Y=entrada.
Esto describe el perfil experimental y sus dominios, no un umbral fisico
demostrado para todo el 8087.

Cada giro usa X e Y anteriores simultaneamente, alineaciones truncadas,
copia X de 64 bits sin decremento adicional y campos Y con ajuste de
exponente al desbordar. La copia final normaliza Y y descarta sus tres bits
bajos, sin redondeo IEEE adicional. No se modifican el reductor matematico
anterior ni los otros perfiles experimentales; esta seleccion es explicita.

## Evidencia y pruebas

El fixture toma X/Y **directamente de las observaciones E8087 guardadas**,
no de los resultados recalculados por el modelo. Este se usa adicionalmente
para comprobar coherencia, decisiones y el contrato de latencia. Recibos de
entrada: e8087-numerics, e8087-reconstruction-comparison,
e8087-constant-isolation y e8087-software-candidate.

Resultado del recibo `evidence/fptan-software-profile-rtl.json`:

- 5954 observaciones software y 67 vectores propios de rechazo de dominio:
  6021 vectores en total.
- 548463 comprobaciones RTL, incluyendo captura ante cambios posteriores de
  entrada, peticiones solapadas, pausas, retencion, consumo pausado e INIT
  en los 70 puntos 0..69 de una operacion larga, con recuperacion posterior.
- Ocho fallos deliberados detectados: coeficiente atan(1/2), comparacion
  estricta, falta de prestamo inicial, decremento inverso adicional, uso de
  X actualizado al producir Y, bit bajo forzado en la alineacion, entrada
  viva del producto e incremento incorrecto en la copia final Y.
- Verilator -Wall estricto, compilacion Icarus y simulacion pasan. El bloque
  tambien forma parte del registro global: pasan sus 37 configuraciones.

El codigo, banco y herramientas son GPL-3.0-or-later originales. Reutilizan el producto
y la estructura de pruebas del proyecto; no codigo, ROM, pruebas o
microprogramas Intel. Los objetos E8087 no se vuelven a ejecutar en esta
fase: se consumen sus recibos numericos con SHA fijado. El contraste sigue
siendo contra software de fabricante, separado de capturas nativas.

## Pasos de servicio y reproduccion

Desde la captura, excluyendola, los atajos y rechazos responden con cero
pasos adicionales; los caminos pequenos con producto usan 37..38, y el
maximo observado de la reconstruccion es 69. Son flancos **habilitados del
bloque experimental**, no ciclos o tiempos originales del 8087. No se ha
medido ocupacion, frecuencia o comportamiento de bus en esta fase.

```text
python tools/check_fptan_software_profile_rtl.py --iverilog-bin <iverilog-bin> --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --output build/fptan-rtl-repeat
python tools/check_lint.py --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --output build/fptan-all-lint-repeat
```

Las salidas deben ser nuevas. Se conserva snapshot de fuentes, hashes LF,
fixture, ejecutables y registros de cada prueba. La primera compilacion
detecta el identificador reservado `small`; se cambia a `small_path` y se
repite toda la tanda, que pasa. No se suman comprobaciones del intento fallido.

## Siguiente paso

Completar los dominios restantes y las excepciones de FPTAN, efectos de pila,
estado/CC y su enlace con el secuenciador. Despues se necesita el contraste
fisico y temporal original. Las otras instrucciones, casos especiales y la
interfaz propia del coprocesador siguen en [la lista vigente de
pendientes](candidate-readiness.md). P87ALL no cambia.
