# F2XM1: enlace experimental de ST(0) y precision

La [ampliacion posterior de precisiones](f2xm1-precision-domain.md) agrega
otro perfil opt-in, manteniendo intacto el PC3 anterior. Los recibos y el
alcance de la fase descrita a continuacion se conservan como historicos.


El productor tiny se enlaza al laboratorio normalizado de instrucciones con
`EXPERIMENTAL_F2XM1=1`. Su valor por defecto es **0**, independiente de
`EXPERIMENTAL_FPTAN`. El wrapper `palim8087_numeric_transcendental_slice`
activa ambos. No es una interfaz fisica CPU/8087 ni una candidata completa.

## Fuentes y alcance

La sustitucion de ST(0) y el dominio original proceden del manual Intel de
julio de 1980, S-37/PDF51; la tabla de S-58/PDF72 indica U/P y operandos
no comprobados. La regla generica de precision posterior al resultado es
S-19/PDF33, ya consultada visualmente en la fase FPTAN. Registro estable
`intel-numerics-supplement-1980-visual` en `sources.json`; no se adquieren
nuevas fuentes ni se copian algoritmos/ROM. El productor conserva intacto
el [intervalo software anterior](f2xm1-tiny-envelope.md).

Se admiten exclusivamente PC3, ambos ceros con etiqueta cero y normales
positivos canonicos con exponente sesgado 2..16318 (-16381..-65), siempre
que ambos extremos del intervalo produzcan la misma palabra. Todos los
resultados admitidos son cero o normales. RC0..3 se captura al aceptar
la instruccion. El resto del dominio, PC y los especiales siguen pendientes.

Para cada respuesta admitida, se leen cinco palabras de ST(0), se calcula
el dato y se escriben cinco palabras en el mismo registro fisico. TOP no
cambia y la pila puede estar llena. La etiqueta sigue siendo cero o normal.
P se publica despues de completar las cinco escrituras: cero no agrega P;
no cero agrega P, incluso PM0, conservando el resultado y devolviendo el
codigo de excepcion del laboratorio. P anterior sigue acumulada. El control
existente gestiona pendiente, IEM, WAIT y FNCLEX; esto no cualifica IRQ fisica.

Ambiguedad, dominio o PC no cubiertos devuelven el diagnostico unsupported
sin escribir datos, TOP, etiquetas ni excepciones nuevas. Las fuentes vacias
o especiales no se admiten. **Estos diagnosticos no son excepciones nativas
del 8087**. Los intentos numericos admitidos siguen el contrato NEU existente
de IP/opcode y conocimiento de CC; no se promete conservar todo el contexto
en un intento rechazado. DP se conserva para esta operacion de registro.

## Contraste y pruebas

`evidence/f2xm1-retirement-observations.json` registra 256 observaciones
nuevas de E8087/E8087.LIB1.3: ocho argumentos, cuatro RC, PM/IEM y pila
llena/parcial. Pasan 1299 comprobaciones y 48 retornos del manejador guest
propio con IRET. Las palabras admitidas coinciden con el intervalo congelado.
Se captura despues del retorno: **no se observa el estado de entrada a la
excepcion, el orden interno de escrituras, IR/IRQ o los tiempos del chip**.

El banco de instrucciones usa esas palabras registradas directamente,
rotadas por los ocho TOP, y agrega los rechazos del perfil. Verifica todos
los registros fisicos, etiquetas, TOP, IP/DP, flags, pausas, respuesta retenida,
RC capturado pese a FLDCW durante la lectura, P sin mascara, FNCLEX y
recuperacion de rechazo sin FNINIT. FNINIT cancela computo y escritura parcial;
una secuencia FPTAN/F2XM1/FPTAN comprueba ambos hijos sin reinicializarlos.
Los recibos finales contienen los recuentos y hashes exactos:

- `evidence/f2xm1-instruction-rtl.json`: 3112 vectores (2048 admitidos,
  920 ambiguos y144 rechazos de dominio/PC),727101 comprobaciones y ocho
  fallos deliberados detectados, incluido P anterior a la escritura completa.
- `evidence/f2xm1-instruction-lint.json`: 40 casos estrictos.
- `evidence/fptan-after-f2xm1.json`: regresion opt-in FPTAN y configuracion
  ordinaria, 6144 vectores, 1427865 comprobaciones y siete fallos detectados.

No hay medida nueva de ocupacion o frecuencia. Los ciclos internos de
servicio siguen siendo instrumentacion del laboratorio, no latencia 8087.

## Pruebas preparadas para el PCS86

Suite **7B069AB8057CB146**, 61 modulos, 14397 observaciones. Agrega ocho
sondas F2XM1 con PC3, PM0, IEM1 y RC0..3, para 2^-128 y -0. Conserva los
13317 casos genericos anteriores y el binario BCD de 1072 observaciones.
EXC00 crece de64 a72 casos; la ocupacion FAT12 sigue728064 bytes, dentro
de720KB de datos. Se conserva cada entrega anterior sin sobrescribirla.

El recolector pasa con toda la FPU interceptada: son pruebas sinteticas, no
resultados numericos del PCS86. La version completa es
palim8087-pruebas-PCS86-20261031-F2XM1-INSTRUCTION y no debe mezclarse con otras.
Recibo `evidence/dos-campaign-f2xm1-instruction.json`.

Quedan resolver ambiguos y extender F2XM1 al dominio/PC restantes, U y
otras entradas originales; completar las otras instrucciones y cualificar
interfaz, contexto, tiempos y chip fisico. El enlace no reduce esos pendientes.
