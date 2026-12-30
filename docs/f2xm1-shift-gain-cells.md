# F2XM1: dependencia sencilla de ganancias con el desplazamiento

Las21 discrepancias PC3/RC0 siguen abiertas. Se estudia si la imposibilidad
de unas ganancias comunes desaparece al permitir una dependencia sencilla
del indice i, sin asignar dos coeficientes libres a cada indice.

## Familias y resultado

Sobre las134 celdas inversas anteriores se permite:

`N'=floor68(N+2^-i*((1+alpha*2^(en*i))*N+(1+beta*2^(ed*i))*D))`

alpha y beta pueden ser cualquier real. en y ed toman independientemente
-1,0,1: nueve familias que incluyen ganancias corregidas en proporcion a
2^-i,1 o2^i. No son controles del8087 decodificados ni precisiones elegidas.
Se mantienen semilla RNE64, D corto, reduccion, orden de operaciones y
empaquetado final RNE64 del modelo previo.

Las nueve familias tienen intersecciones vacias. No existe un par real de
parametros que reproduzca todos los casos aislados bajo esas hipotesis.
El recibo conserva un pequeno conjunto de testigos por familia, con sus
limites racionales incompatibles, y vuelve a comprobar cada conjunto.

Tambien se permite un par de ganancias comun a indices pares y otro a impares.
Los73 casos pares ya son incompatibles entre si. Los61 impares no quedan
excluidos por sus celdas exteriores; eso no valida un modelo ni resuelve la
familia completa, que falla por el grupo par. No se selecciona ningun coeficiente.

## Derivacion y comprobaciones

Las celdas anteriores tienen forma l<=g*y+h<=u, con y=N/D. Tras sustituir
g=1+alpha*fN y h=1+beta*fD, con fN,fD positivos, se obtiene:

`(l-y-1)/fD <= alpha*(fN/fD)*y+beta <= (u-y-1)/fD`

Esta transformacion conserva las desigualdades. Se elimina beta mediante
las restricciones por parejas ya verificadas en la fase anterior. Por ser
celdas cerradas exteriores, la incompatibilidad excluye todos los parametros
reales de la familia, tambien cuando los empates verdaderos dejan un extremo
abierto. No se trata de enumerar valores pequenos de los coeficientes.

19296 sustituciones racionales comprueban identidad y pertenencia de las
transformaciones. Se verifican diez conjuntos inconsistentes: nueve familias
y el grupo par. La herramienta tools/check_f2xm1_shift_gain_cells.py acepta
--output build/NUEVO; evidence/f2xm1-shift-gain-cells.json fija15 fuentes LF
y la entrada de celdas, ademas de los certificados.

## Alcance y continuidad

No se deduce que la causa sea necesariamente un acarreo, sticky o la paridad.
La semilla, D, escalas, redondeos intermedios o reduccion podrian ser distintos.
La conclusion solo descarta estas dependencias uniformes sencillas dentro del
modelo propio. Las calibraciones libres por indice de la fase anterior siguen
sin ser un perfil original o una solucion para varios factores.

Sin nuevas fuentes externas, capturas E8087/fisicas, cambios de tablas,
RTL/ISA/tiempos o sintesis. Los134 argumentos ya estan en la campana DOS
actual en PC3/RC0 y sus seis archivos conservan hashes.

El siguiente foco es el transporte efectivo de campos y acarreos dentro del
paso, manteniendo separada esa hipotesis de posibles errores de semilla/D.
