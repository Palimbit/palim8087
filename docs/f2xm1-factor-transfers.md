# F2XM1: discrepancias entre factores y controles de transferencia

## Estado

Las21 discrepancias del perfil short34 siguen abiertas. Ninguno de los
controles estudiados en esta fase reproduce todo el corpus. No se cambia RTL,
no se selecciona un parche por tabla o por argumento y la ISA general permanece
inactiva. Los recibos passing=true certifican la ejecucion del estudio, no
la aprobacion de una implementacion de F2XM1 o del chip.

La referencia matematica independiente certifica el vecino RNE64 de cada caso:
en17 el perfil actual coincide con ese vecino y E8087 da el inmediatamente
inferior; en cuatro E8087 coincide y el perfil da el inferior. Las diferencias
son de un vecino representable, no una prueba de error del chip. Acercarse a
la funcion matematica o al software por separado no decide fidelidad original.

## Familias ensayadas

| Estudio | Configuraciones etiquetadas | Corpus y mejor resultado |
| --- | ---: | --- |
| Orden de sumas y precision de transferencia |3364|420/440 factorizados;20 fallos |
| Logaritmos acortados a64 en un prefijo y residuo normalizado |1887|1789/1810;21 fallos |
| Tabla, suma intermedia y acumulador combinados |4608|1791/1810;19 fallos |
| Division antes de reconstruir, incluido sticky como odd |2448|2293/2322;29 fallos |

Las etiquetas pueden representar funciones iguales; no son todos comportamientos
distintos. Las mejoras parciales introducen tambien regresiones. Ninguno se
adopta. El resultado vigente conserva sus21 discrepancias y sus1882 semillas
coincidentes. No hay nuevas consultas a E8087: se reutilizan recibos inmutables.

Las primeras tres familias conservan la division al final, semilla corta
uniforme34 y transferencia inicial RNE64. Se comparan N+(N+D)/2^i, las dos
sumas sucesivas y terminos separados;64..70 bits, floor/nearest/ceil/odd y
cuantizadores inactivos. La familia acoplada combina logaritmos propios64..69,
cuatro modos, desplazamientos -1..2, suma sin recorte/67/68 y N66..69.
El estudio de division previa contrasta cociente64..80 y reconstruccion64..72,
incluyendo los1882 argumentos sin factor para impedir mejoras por regresion
silenciosa de la semilla. El mejor sigue fallando29 entradas.

Todos los calculos usan enteros exactos Q192 o Fraction.21120 comprobaciones
comparan cuantizadores con Fraction,1810 comprueban la formula entera del
D corto y157896 comprueban cocientes contra Fraction. Los desplazamientos
intermedios se verifican sin perdida en las familias de orden/division.
Las ecuaciones y constantes se derivan de los intervalos matematicos propios.
No se importa un algoritmo, ROM o aritmetica externa.

## Testigos de factor aislado

De134 argumentos con exactamente un factor se forman conjuntos de correcciones
enteras del logaritmo: -64..64 unidades de su ultimo bit normalizado67.
Se mantienen las otras constantes, camino de un solo factor, RNE64 inicial,
semilla short34 y reconstruccion floor68. Para indices8,15 y16 la interseccion
queda vacia. Cada exclusion conserva dos argumentos cuyo conjunto permitido
no se intersecta; el estudio permite reproducir todos los conjuntos.

Por ejemplo, para8 el argumento3FF7B84E236BD563BA57 exige offsets -4..0 y
3FF7B84E236BD563BA5C exige1..12. No basta elegir una correccion entera fija
para ese factor dentro de esta familia. Esto no excluye correcciones fraccionarias,
otras secuencias, otras escalas, valores fuera del margen o controles originales.
Tampoco prueba que el8087 use el factor16 de nuestra hipotesis.

El articulo primario de Shirriff sobre constantes se reconsulta como contexto:
sus primeras doce constantes fisicas de64 bits son NO CORDIC. No justifica
acortar a64 los primeros doce logaritmos. La tabla decimal interpreta catorce
logaritmos2..15; no proporciona aqui una secuencia completa de F2XM1 ni
cualifica nuestros limites de bucle. No se adquieren datos binarios, imagenes
ROM, codigo enlazado o tablas hexadecimales. Vease el recibo de fuentes.

## Campana nativa preparada

Los21 casos y los nucleos de exclusion suman24 argumentos. Se confirma que
los288 pares argumento/CW de PC0/2/3 por RC0..3 estan en la campana acumulativa.
Solo faltaban36 combinaciones, ya agregadas. Suite8FEE4C9EC424891A:
16047 observaciones,36 modulos,684032 bytes FAT12 incluida carpeta; cabe en
720KB de datos. Conserva14939 casos genericos anteriores, BCD identico y las
once entregas anteriores con cuatro hashes cada una sin cambios.

El recolector sintetico pasa36 modulos/16047 filas, ocho inyecciones y nueve
pruebas de analizador. Todas las FPU se interceptan y el batch se modela; no hay
ejecucion fisica, medicion de reloj o resultado de chip supuesto. La version
FACTORES contiene ZIP, manifest, recibo e instrucciones: se ejecuta desde un
volumen escribible con8MB libres y se guarda RUNxxxx entera.

## Reproduccion y proximo paso

Herramientas tools/check_f2xm1_{factor_transfers,reduction_transfers,
coupled_factors,single_factor_cells,division_order}.py con --output build/NUEVO.
Los cinco recibos evidence/f2xm1-*.json homonimos pinan entradas y fuentes;
f2xm1-factor-transfer-source-review.json documenta consulta y limites;
dos-campaign-f2xm1-factor-transfers.json documenta la entrega y cobertura.

El objetivo siguiente es distinguir transferencias de campos/GRS y cambios de
escala en torno a los testigos aislados, en vez de seleccionar otra precision
uniforme. La captura nativa preparada permitira contrastar si estas firmas
software corresponden al8087 fisico. La documentacion primaria, la matematica,
E8087 y RTL conservan papeles separados.
