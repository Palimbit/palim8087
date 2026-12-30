# F2XM1: semilla en coordenadas reciprocas

Se obtiene un productor experimental **solo de datos** para PC3 y normales
positivos de exponente -63..-17. Explica los 301 argumentos conocidos de ese
intervalo y supera 3196 capturas nuevas. No se conecta aun al secuenciador
ni se presenta como control fisico identificado del 8087.

## Por que no bastaba ajustar ln(2)

El instrumento nuevo invierte las celdas de salida RNE64. Usa una rejilla de
128 bits solo para analisis y expande los extremos hacia fuera: una
interseccion vacia descarta todos los coeficientes reales admisibles, no
solo constantes probadas en una busqueda discreta. Monotonia de la semilla,
sus cuantizadores y RNE mantiene encerrados los extremos, incluso en empates.

Se descartan 231 familias del planteamiento anterior: producto inicial por
un coeficiente en [1/2,1], varios recortes y transferencias completas de N/D,
en dos escalas de coordenadas. Cada exclusion conserva dos argumentos con
intervalos incompatibles. No se excluyen otros algoritmos o transferencias
parciales. Es una conclusion sobre estas hipotesis, no sobre el silicio.
Recibo `evidence/f2xm1-seed-constraints.json`.

## Cambio de coordenadas y fuentes

La semilla racional anterior puede escribirse tambien como

```text
y = x / (A - x/2 + B*x*x/4)
A = log2(e)
B = ln(2)/3
```

La equivalencia es algebraica: se divide por ln(2) el numerador y denominador
del Pade anterior. Se evita asi formar primero x*ln(2). Los redondeos de
ambas realizaciones no tienen por que coincidir.

Se consulta la nota original de William Kahan de 1989, ocho paginas,
renderizadas e inspeccionadas; el PDF no tiene texto extraible. Describe
seudodivision, variables escaladas y reconstruccion de exponenciales de la
familia 8087; no especifica el microprograma de esta semilla.
[Nota de Kahan](https://www.arithmazium.org/library/lib/wk_pseudo_division_mar89.pdf).
Las menciones cualitativas a constantes de la investigacion de Shirriff
sirven como pista, no como palabras ROM importadas. Tambien se registra la
exposicion a fragmentos de busqueda de una respuesta de terceros; su codigo
no se abre, copia o adapta. Se retiran los ocho PNG y no se guarda el PDF.
Recibo `evidence/f2xm1-seed-source-review.json`.

Las constantes se generan desde los intervalos matematicos propios.
Se comparan 234 perfiles sobre los 301 argumentos anteriores. Seis etiquetas
de control ajustan todos: representan una misma palabra A (nearest67 y
ceil67 coinciden) y dos palabras contiguas B. El perfil congelado conserva
ambas B; redondea el denominador hacia arriba a 67 bits y el cociente a
nearest-even64. Eso describe una hipotesis software: tampoco distingue
redondeo hacia arriba de otras realizaciones equivalentes con prestamo.

## Contraste independiente y alias

Antes de consultar la referencia se fijan fuentes y predicciones para
799 argumentos nuevos, con escalones de bits bajos, exponentes y muestras
aleatorias. Se excluyen todas las entradas anteriores. Los cuatro RC dan
3196 capturas: **cero discrepancias admitidas y cero fuera del intervalo**.
Mascaras e IEM activos; solo PC3 y salidas normales. No se cualifican
excepciones sin mascara, entrada al manejador, IRQ/IR o tiempos nativos.

Una busqueda matematica independiente encuentra dos argumentos que separan
las B compatibles. Usa cuatro iteraciones enteras junto a umbrales
cuadraticos; el generador completo se conserva y reproduce sus resultados.
Se capturan ocho respuestas adicionales (RC0..3). Todas estan dentro del
intervalo y favorecen B inferior en el software. El productor **sigue
rechazando esos argumentos**; no se cambia
la eleccion de constantes despues de la captura ni se afirma una ROM nativa.

Recibos `evidence/f2xm1-seed-followup.json`, `f2xm1-seed-alias-inputs.json`
y `f2xm1-seed-alias-capture.json`. El instrumento de restricciones y
denominadores pasa 14374 comprobaciones; conserva las exclusiones previas
y comprueba por Fraction la expresion entera independiente del denominador.

## Productor RTL

`palim8087_f2xm1_reciprocal_seed` usa tres productos seriales propios para
formar x*x*B con los dos extremos, separa parte entera/fraccion y prestamo
para obtener los denominadores de 67 bits y calcula los cocientes por
division restauradora. Conserva los restos para G/R/S y redondea a 64 bits.
Solo entrega dato si coinciden ambos paquetes de 80 bits.

Servicio: 172 flancos habilitados para trabajo admitido; rechazos de dominio
o PC responden sin computo. Son pasos internos, no clocks originales.
Pausas, salida retenida, consumo pausado, sustitucion y cancelacion del hijo
se prueban en los 173 puntos de 0..172, con recuperacion posterior.

Validacion directa contra 3505 observaciones: 3497 admitidas y ocho ambiguas.
Con 1424 rechazos propios, pasa **4929 vectores, 958267 comprobaciones y diez
fallos deliberados**: constante, alias, prestamo, normalizacion, division,
sticky, entrada viva, cancelacion, pausa y limite. Lint global44/44.
No se mide nueva ocupacion/Fmax. Recibos `evidence/f2xm1-reciprocal-seed-rtl.json`
y `evidence/f2xm1-seed-lint.json`.

La interfaz no aplica PC0/PC2 ni decide flags, etiquetas, TOP, punteros o
calendario ISA. Su RNE pertenece al perfil observado: no demuestra que la
instruccion fisica ignore RC. Los productores y parametros anteriores siguen
sin cambios. Falta enlazar esta semilla con las transferencias y la
reconstruccion general, resolver PC fisico/excepciones y contrastar el chip.

## Campana PCS86 compactada sin perder casos

Suite **F4767C112A222F24**:14525 observaciones en57 modulos. Agrega36 sondas
para los dos alias cuadraticos y un testigo de la exclusion de coeficiente,
cruzadas con tres PC y cuatro RC, sin resultado de chip supuesto.
Se conservan13417 casos genericos anteriores y el BCD de1072 filas.

Para seguir en720KB se agrupan hasta256 casos por modulo. El recolector
ya empleaba un contador de16 bits; se revisa ese uso y la simulacion completa
ejercita los modulos de256 filas. No se cambia el ensamblador. El mayor
binario tiene27733 bytes, por debajo del limite verificado. La ocupacion
FAT12, incluida carpeta, es727040 bytes. Las seis entregas anteriores
conservan sus hashes. Recolector sintetico completo, ocho controles de
fallos y nueve pruebas del analizador pasan; no COMMAND.COM ni PCS86.

Version nueva: palim8087-pruebas-PCS86-20261031-F2XM1-SEMILLA. Hay que
usar esa suite completa, sin mezclar versiones. Recibo
`evidence/dos-campaign-f2xm1-seed.json`.
