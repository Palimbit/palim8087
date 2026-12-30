# F2XM1: precisiones y limite del camino diminuto

Se agrega un perfil **experimental separado** con PC0/PC2/PC3 y un intervalo
mas de argumentos: normales positivos de exponente sesgado2..16319
(-16381..-64), ademas de ambos ceros. El camino anterior PC3 permanece
intacto. Esta ampliacion contrasta el software E8087; **no identifica los
controles originales del chip ni completa F2XM1 hasta 0,5**.

## Hipotesis congelada y captura independiente

Las96 respuestas diminutas PC0/PC2 anteriores sugieren que el recorte no es
un redondeo final a24/53 bits. Se retienen p+3 bits de la ventana fija del
producto sin normalizar, se acumula sticky y despues se normaliza/redondea
a64 bits. Para p24/p53, la ventana conserva27/56 bits; segun la posicion
del bit inicial, el resultado retiene distinta cantidad de bits adicionales.
RC hacia arriba puede agregar una unidad del bit64, sin regresar a la rejilla
de24/53 bits. Es una descripcion ajustada al software, no una arquitectura
fisica deducida de esas cifras.

Se mantienen los dos coeficientes del perfil anterior, ambos por debajo
del ln(2) matematico. No se reajustan con la nueva captura. La propuesta
tambien coincide con84 respuestas anteriores del exponente-64, incluidoPC3.
La funcion propia `f2xm1_tiny_precision_reference.py` y el plan con SHA se
congelan antes de ejecutar la nueva campana:

- 3432 capturas nuevas:3012 del perfil propuesto y420 del dominio restante.
- 3009 respuestas determinadas, todas iguales al software; tres ambiguas
  quedan entre los extremos y se rechazan. Ninguna queda fuera del intervalo.
- Entradas nuevas aleatorias y a ambos lados de umbrales de division entera,
  transicion de normalizacion y limite-64, cruzadas con los cuatro RC y PC0/2/3.
- El instrumento pasa26024 comprobaciones, incluidas20000 comparaciones de
  equivalencia con PC3 anterior. El recorte/jam de67 bits deja G/R/S suficientes
  para que el nuevo camino PC3 sea equivalente dentro del intervalo antiguo.

Recibos `evidence/f2xm1-precision-domain.json` y
`evidence/f2xm1-precision-profile-analysis.json`. El plan se reconstruye de
los campos de entrada/prediccion de las filas ordenadas; su SHA se conserva.
La referencia matematica usa enteros/Fraction y sigue separada del perfil.

## Productor y opcion de instruccion

El modulo propio `palim8087_f2xm1_tiny_precision_envelope` adapta el productor
anterior: un producto serial, ajuste de coeficiente, recorte/jam latched PC,
dos empaquetados y rechazo de ambiguedad. No se modifica el modulo antiguo.
Conserva36 pasos habilitados de servicio para producto, no clocks originales.

`palim8087_numeric_slice` exige **ambos** parametros:

```text
EXPERIMENTAL_F2XM1=1
EXPERIMENTAL_F2XM1_PRECISIONS=1
```

Todos son0 por defecto. El wrapper `palim8087_numeric_f2xm1_precision_slice`
activa explicitamente el perfil nuevo y el FPTAN experimental. El wrapper
anterior conserva PC3 y su intervalo anterior. El selector de elaboracion
instancia un solo productor F2XM1; no se modifica la interfaz fisica de un PC.

El secuenciador conserva el contrato anterior: una sustitucion de ST(0),
TOP invariable, etiquetas canonicas, P despues de las cinco escrituras y
resultado conservado con PM0. Los dominios/PC/etiquetas no cubiertos y los
ambiguos son diagnosticos del laboratorio, no nuevas excepciones del chip.
PC1 permanece fuera del perfil. DP se conserva; IP/opcode y conocimiento
de CC siguen el contrato NEU existente para intentos admitidos.

Otras512 capturas cruzan PC0/PC2, cuatro RC, PM/IEM y pila llena/parcial.
Pasan2580 comprobaciones y96 retornos IRET del manejador propio. Incluyen
el exponente-64 y el menor argumento admitido. Observan el estado despues
del retorno: no acreditan estado de entrada, orden interno de escrituras,
IR/IRQ, U sin mascara o tiempos nativos. Recibo
`evidence/f2xm1-precision-retirement.json`.

## Validacion RTL

El productor se compara directamente con3336 palabras software registradas:
3333 admitidas y tres ambiguas. Con1344 rechazos propios, pasa4680 vectores,
214733 comprobaciones y12 fallos deliberados, incluidos PC ignorado, sticky
perdido, posicion incorrecta del recorte y limite antiguo. Pausas, salida
retenida, entrada viva y37 puntos INIT/recuperacion siguen comprobados.

La matriz final de instruccion rota las capturas de excepcion por todos los
TOP, agrega una seleccion PC/RC de la campana nueva y los rechazos:
9648 vectores y2210614 comprobaciones. Se inspeccionan los ocho registros
fisicos, TOP, etiquetas, punteros, controles capturados, P sin mascara,
FNCLEX, cancelacion y alternancia FPTAN/F2XM1/FPTAN. Ocho fallos deliberados
se detectan antes de cerrar el recibo final.

La regresion del perfil anterior conserva sus datos y rechazos; los bancos
ordinarios pasan con las opciones desactivadas. FPTAN conserva6144 vectores,
1427865 comprobaciones y siete fallos detectados. Lint estricto42/42.
No se mide nueva ocupacion ni frecuencia. Recibos:

- `evidence/f2xm1-tiny-precision-rtl.json`.
- `evidence/f2xm1-expanded-instruction.json`.
- `evidence/f2xm1-original-profile-regression.json`.
- `evidence/fptan-after-f2xm1-precisions.json`.
- `evidence/f2xm1-precisions-lint.json`.

## Lo que impide extenderlo directamente hasta0,5

Los35 argumentos nuevos fuera del perfil, cruzados con tres PC y cuatro RC,
producen420 observaciones. En esos argumentos, los cuatro RC dan la misma
palabra para cada PC. PC2 produce116 palabras unnormal y24 normales; PC3
produce140 normales dentro de la cota matematica3*2^-64 del instrumento.
Son observaciones del emulador, no peculiaridades demostradas del8087.
No se extrapola independencia universal de RC ni se copia el recorte tiny
al resto del dominio. Tampoco se sustituye la respuesta original por RNE
matematico cuando ya existen discrepancias conocidas.

Se reconsulta en RAM el manual Intel fijado por SHA, S-17/S-18, mediante
extraccion de texto. Describe PC/RC genericamente; esta consulta no acredita
el recorte del software ni resuelve por instruccion su aplicacion fisica.
[Manual Intel de julio1980](https://ethw-images.s3.us-east-va.perf.cloud.ovh.us/ieee/2/2f/Intel_8086_family_users_numeric_supp.pdf).
No se usan FPUs posteriores como especificacion del8087. Recibo
`evidence/f2xm1-precision-source-review.json`; no se conserva PDF o imagen nueva.

Sigue pendiente reconstruir/contrastar el tramo desde el exponente-63
hasta0,5, resolver los ambiguos y completar U, entradas originales y tiempos.
La ampliacion opt-in no se presenta como F2XM1 nativo ya cualificado.

## Una sola campana PCS86 preparada

Suite **A36A0500FA70B154**,61 modulos,14417 observaciones. Agrega20 sondas
PC/RC en el exponente-64, maximo y transicion de normalizacion. No incluyen
respuesta supuesta del chip. Conserva13325 casos genericos previos y el
BCD de1072 filas; EXC00 pasa de72 a92 casos. La ocupacion FAT12 permanece
728064 bytes y cabe en720KB de datos. Las cuatro entregas previas conservan
sus hashes. El recolector sintetico completo, ocho controles de fallos y
nueve pruebas del analizador pasan: no se ejecuta el PCS86 ni COMMAND.COM.

Version nueva: palim8087-pruebas-PCS86-20261031-F2XM1-PRECISIONES. Hay que
usar su contenido completo, sin mezclar versiones. Recibo
`evidence/dos-campaign-f2xm1-precisions.json`.
