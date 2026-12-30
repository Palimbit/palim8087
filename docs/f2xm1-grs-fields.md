# F2XM1: campos GRS y escalas entre factores

Las 21 discrepancias siguen abiertas. Esta fase agrega trazas por factor,
certificados de alineacion y tres estudios de controles. Ningun ajuste se
selecciona y el RTL permanece igual. Las verificaciones aprobadas certifican
los instrumentos y la reproduccion de cada estudio, no fidelidad al silicio.

## Campos y significado de sticky

El modelo propio trabaja con enteros Q192. Alinea N, N/2^i y D/2^i a una
unidad comun y registra exponente, unidad, palabra, cola descartada y los tres
bits bajos antes/despues de la transferencia. Se generan trazas para los 21
argumentos. La mascara usa G/R/S en bits 2/1/0; es una hipotesis de campos,
no una asignacion de controles del 8087.

Se comparan 1.920 configuraciones: 65..69 bits, ancla de factor, factor+1 o
suma, descarte u OR de cola, ocho mascaras bajas, operandos o resultado,
suma combinada/separada y normalizacion opcional. La mejor coincide en
421/440 entradas: conserva 19 fallos y no se adopta. Usa una etiqueta de
69 bits significativos; eso no identifica la anchura nativa del sumador,
que incluye otros campos. No hay una mejora general cualificada de los 21.

20.424 comprobaciones Fraction verifican alineacion y codificacion OR de cola.
Para una palabra impar con sticky, su prefijo par p representa la cola abierta
(p,p+2), no el valor exacto p+1. Doce pares de testigos racionales dan codigos
distintos al desplazarse a la izquierda. Por tanto, convertir sticky en un
bit numerico y luego tratar esa transferencia como reversible no es una prueba
valida de transporte exacto. El estudio de campos suma patrones numericos como
hipotesis explicita; no afirma aritmetica exacta de intervalos tras la suma.

## Cociente y residuo con escalas explicitas

El segundo estudio compara 1.344 perfiles de cociente previo a los factores.
La precision se ancla al numerador antes de dividir y pierde un bit si la
normalizacion del cociente requiere desplazamiento a la izquierda. Prueba
floor/nearest/ceil/odd y anclas normalizada o por factor. El mejor alcanza
2293/2322: 29 fallos, sin regresion de semillas en esos mejores perfiles.
No resuelve la instruccion ni determina el contrato del ayudante historico.

El tercer estudio separa el residuo completo, su fraccion a 64 bits con ancla
fija y su transferencia normalizada RNE64. N, termino lineal y producto pueden
usar rutas distintas. Compara recorte fijo a 34 bits frente a 34 significativos,
anclas alrededor del ultimo factor y acumulador 67..69: 1.296 etiquetas.
Con ultimo factor 16 obtiene 419/440; con 15, 397/415 del subgrupo reducido.
Los 25 argumentos que pasan a no tener factores en la segunda topologia no
se cuentan como aprobados: este estudio solo examina el camino reducido.

10.260 comprobaciones Fraction validan las transferencias fijas y 7.733 los
divisores distintos. Los modelos, constantes y operaciones son propios;
no se usa aritmetica externa, libm o una FPU posterior como gold original.
No se realizan nuevas capturas E8087: ninguno de los candidatos de calibracion
es suficiente para justificar un contraste independiente y una integracion.

## Consulta primaria y controles pendientes

Se reconsulta el articulo del sumador de Shirriff: distingue fracciones de
64 bits, GRS y capacidad adicional de ciertos registros. La tabla de condiciones
asocia 34/35 a un registro de desplazamiento, pero el autor la marca provisional.
No se confunden esos numeros con una decodificacion definitiva del listado.

Tambien se consultan en RAM los dos activos Granite previamente registrados,
con sus revisiones, tamanos y SHA-256 originales verificados. La auditoria guarda
solo conteos y preguntas, sin palabras de opcode, listado, ROM o microprograma
traducido. El repositorio externo es GPL-3.0; no se importa codigo ni se atribuyen
al proyecto derechos sobre ROM Intel. Se conserva la exposicion historica.

La inspeccion acota cuatro preguntas, todavia sin semantica nativa completa:

- Como se separan fraccion y campos bajos del residuo en las dos rutas de entrada.
- Que campos deja el ayudante J14, cuya definicion esta vacia en la documentacion
  fijada, aunque el listado referencia el registro de cociente.
- Que efecto tienen la transferencia modificada y los cambios de escala sobre GRS.
- Que controles anteriores a la copia final de fraccion deciden el redondeo.

Las ventanas consultadas son F2XM1 900..1001 y J14 859..867. El acceso manual
inicial tambien expuso contexto adyacente 890..899,1002..1003,868..881 y las
primeras lineas del listado al localizar J14; no se oculta esa exposicion.
No se traduce el microprograma ni se asigna una funcion a los controles opacos.

## Cobertura fisica preparada

La auditoria encontro que la entrega FACTORES cubria los testigos, pero solo
810 de los 2322 argumentos del corpus en PC3/RC0, incluidos 28/440 factorizados.
Se agregan las 1512 combinaciones ausentes: 412 de factores y 1100 de semilla.
La nueva suite 458A1287F9A64159 cubre los 2322, conserva los 24 testigos por
sus doce CW y todos los casos anteriores y BCD. No contiene respuestas de chip
esperadas. La cobertura de entradas no es ejecucion nativa ni fidelidad numerica.

Version GRS: 17559 observaciones, 39 modulos y 728064 bytes FAT12 incluida
carpeta, aun en disco de datos 720KB. Maximo COM 52821 bytes; limite por modulo
512 sin cambios. Doce entregas anteriores mantienen sus cuatro hashes. El
recolector sintetico pasa 39 modulos/17559 filas, ocho fallos deliberados y nueve
pruebas del analizador. Todo FPU se intercepta; batch modelado. Cuando sea
posible ejecutar, se necesitan 8MB libres para resultados y guardar RUNxxxx
completa.

## Recibos y reproduccion

Los recibos evidence/f2xm1-grs-fields.json, f2xm1-grs-division.json,
f2xm1-scaled-seed-fields.json y f2xm1-grs-control-audit.json conservan fuentes,
entradas y limites. f2xm1-grs-coverage.json y dos-campaign-f2xm1-grs.json
acreditan la cobertura y entrega. Los comandos correspondientes en tools/
aceptan --output build/NUEVO; el auditor historico necesita red y la cobertura
--manifest del constructor. docs/sources.json registra origen y consulta.

Siguiente paso: determinar el contrato de retorno del cociente y el transporte
separado de fraccion/GRS en los testigos aislados. El perfil de 21 fallos,
la ISA, excepciones y tiempos originales conservan sus limites anteriores.
