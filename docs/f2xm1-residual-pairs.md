# F2XM1: observaciones emparejadas del residuo

Los21 desacuerdos generales siguen abiertos. Esta fase sustituye otra busqueda
masiva de precisiones por una consulta externa emparejada: cada uno de los440
argumentos con factores y su residuo RNE64 del modelo. Las conclusiones siguen
siendo software; no se observa el estado interno del8087.

## Captura fijada antes de consultar

El modelo y el plan se fijan y verifican por SHA antes y despues de ejecutar
E8087 1.3 mediante el cargador vigilado anterior. Se consultan440 originales en
PC3/RC0 y430 residuos distintos por los cuatro RC:2160 observaciones. Los440
originales reproducen exactamente sus capturas anteriores. No se cambia RTL.

De los430 residuos,344 pertenecen al tramo ordinario de semilla y86 al tramo
diminuto. Las1376 observaciones ordinarias coinciden con short34. Las344 del
tramo diminuto coinciden todas con el perfil tiny de precision ya existente,
que no se modifica. Ninguno de los21 argumentos generales tiene un residuo
externo discrepante en RC0 respecto al comparador de semilla.

El plan conserva un comparador RNE comun, incluso para RC dirigidos. Frente a
ese comparador hay140 diferencias:137 de RC dirigidos y tres RC0, todas en
residuos diminutos. No son140 fallos del perfil vigente: el perfil tiny previo
explica las344 respuestas diminutas.96 pares (86 entradas distintas) cambian
con RC. Esto demuestra por que ejecutar el residuo solo no garantiza seguir
el mismo camino que usarlo internamente durante otra entrada de F2XM1.

## Restriccion de los bits ocultos

Para cada resultado externo de semilla se calcula la celda RNE64 exacta, entre
los puntos medios con sus vecinos. Se usa su cierre como envolvente conservadora,
reteniendo incluso extremos que ciertas paridades excluirian. Se permite
cualquier valor de semilla en esa celda, no solo una precision discreta.

Con D fijado al perfil actual, N inicial recorre D por esa celda. La funcion
N <- floor68(N+(N+D)/2^i) es monotona en N para D positivo; se propagan sus
extremos y se compara la envolvente con la celda del resultado general observado.
1320 testigos racionales interiores verifican tanto la celda como la propagacion.

En17 pares las envolventes cerradas son disjuntas: alterar unicamente la cola
oculta de la semilla no puede resolverlos bajo esas ecuaciones, D y decisiones.
Trece tienen residuo externo ordinario y cuatro diminuto. La exclusion es
condicional a compartir la semilla externa; no establece tal equivalencia,
ni descarta otro D, otra reduccion, escalas o aritmetica interna del8087.
Los cuatro casos sin disjuncion tampoco se declaran resueltos.

El resultado dirige la siguiente investigacion hacia el contrato conjunto de
numerador/divisor y el transporte posterior, no hacia elegir mas bits de cociente
manteniendo intacto el resto. No se habilita ISA ni se identifica un control nativo.

## Pruebas fisicas preparadas

Los430 residuos se agregan en PC0/2/3 y RC0..3:5160 combinaciones nuevas.
Los440 originales ya estaban incluidos. Se conservan los16487 casos genericos
anteriores y BCD identico. La nueva suite CFB3D7025E502433 tiene22719 observaciones
en49 modulos; el limite512 por modulo y maxCOM52821 permanecen.

La carpeta completa ocupa874496 bytes FAT12 y ya no cabe en un solo disco720KB.
Se entrega completa como P87DOS.zip y tambien dividida en DISCO1.zip/DISCO2.zip,
con722944 y152576 bytes asignados: cada transporte cabe en un disco de datos720KB.
El empaquetador comprueba54 archivos y que reunir ambos archivos ZIP devuelve
exactamente todos los bytes del directorio original, sin duplicados o perdida.
No son imagenes arrancables ni incluyen DOS.

En el PC de preparacion se extrae cada ZIP de transporte por separado. En el
PCS86 se copian ambos contenidos P87DOS a la misma carpeta del disco duro antes
de ejecutar P87ALL una sola vez. Se requieren8MB libres para resultados.
Tambien puede transferirse directamente la carpeta completa del ZIP general.
Las trece entregas previas conservan sus52 hashes; la version RESIDUOS tiene
seis archivos.

El recolector sintetico pasa49 modulos/22719 filas, ocho fallos deliberados y
nueve pruebas de analizador. Sus salidas DOS suman5597327 bytes. Todo FPU se
intercepta y el batch se modela: no son resultados fisicos ni mediciones de reloj.

## Reproduccion y custodia

- tools/probe_f2xm1_residual_pairs.py: plan y captura vigilada, --output build/NUEVO.json.
- tools/check_f2xm1_residual_pairs.py: --observations, --manifest y --output build/NUEVO.
- tools/package_8087_media.py: --build y --output build/NUEVO, verifica ambos transportes.

Los recibos son evidence/f2xm1-residual-pair-observations.json,
f2xm1-residual-pair-check.json, dos-residual-pair-media.json y
dos-campaign-f2xm1-residual-pairs.json. El modelo anterior, el capturador y su
plan no se retocan despues de consultar. El analizador posterior documenta las
ramas distintas; no redefine una observacion como resultado nativo. Esta fase
no consulta nuevas fuentes externas ni importa aritmetica, ROM o microcodigo.
