# F2XM1: producto corto experimental

## Resultado y alcance

Una nueva regla uniforme de producto corto reproduce todos los argumentos de
semilla del corpus software: 1370 anteriores y512 nuevos, 1882 distintos.
La captura independiente comprende2048 observaciones PC3 por los cuatro RC:
cero discrepancias nuevas, frente a532 con el perfil anterior. El modelo y el
plan quedaron fijados antes de consultar E8087 1.3 mediante el cargador vigilado.
Son resultados observados del software, no del 8087 fisico.

El corpus general combinado tiene2322 argumentos y21 discrepancias restantes,
todas con factores de reconstruccion. Sobre el corpus anterior1810 pasan1789:
se eliminan los51 fallos de semilla y permanecen los21 de reconstruccion.
No se habilita F2XM1 general en la ISA, ni se acreditan PC0/2, excepciones,
especiales o tiempos originales. La cualificacion nativa sigue pendiente.

## Regla matematica propia

Se conserva r redondeado RNE64, N=r y A. Para formar el termino cuadratico,
el primer producto usa floor34(r) por r; el segundo, floor34(B) por ese producto.
D sigue siendo ceil67(A-r/2+termino/4). Las tablas logaritmicas ceil67 y la
reconstruccion floor68 anteriores permanecen. No se ajusta una constante por
argumento. Las constantes proceden de cotas matematicas propias de ln(2),
sin ROM, microcodigo o implementacion aritmetica externa importados.

El estudio reproduce336 variantes de transferencia X,78 del cuadrado y320
combinaciones de operandos/coeficientes. Dieciseis etiquetas sobreviven a
los1370 argumentos y a los512 independientes. Todas usan34 bits en el primer
operando; cortar el segundo a38/39/40 o conservar64 no se distingue aqui.
B a32/33/34/35 tiene exactamente el mismo prefijo. Se escoge la regla con
menos recortes y34 uniforme por producto; no identifica una anchura nativa.
Las exclusiones previas de A/N conservaban otras hipotesis: el cambio conjunto
de ambos productos queda fuera de esas familias. Tambien se documentan
intersecciones vacias para A por exponente y para B global con cuadrado exacto.

La captura nueva distribuye128 argumentos por cohorte: discriminadores del
perfil anterior, fronteras floor34 de r, aleatorios de semilla alta y exponentes
-63..-17. Ninguno estaba en los siete corpus usados como entrenamiento.
Los alias supervivientes y todos los fallos se conservan en los recibos.

## RTL y verificaciones

EXPERIMENTAL_SHORT_MULTIPLY34=0 por defecto en seed_pair, reciprocal_words y
word_result. Al activarlo aplica la regla anterior y tiene precedencia sobre
el antiguo experimento QUADRATIC32. Se conserva r completo para N y el
termino lineal. Los dos extremos B anteriores se vuelven iguales tras el
recorte. El multiplicador serial conserva sus33 pasos; el nombre del perfil
no supone un multiplicador fisico nuevo o una mejora de frecuencia medida.

El contrato de palabras Q82 se comprueba con oraculos Fraction independientes:
1552 pares,1310 cadenas,1310 resultados completos y1552 pares de precedencia.
Hay1441294 comprobaciones RTL y siete fallos deliberados detectados. Se prueban
todas las cancelaciones hasta159/197/338/159 ciclos de las cuatro configuraciones,
pausas, retencion, entradas vivas y recuperacion.1091 argumentos capturados
se acoplan al contrato Q82; no se afirma que todos los exponentes bajos sean
representables en ese formato.

Los modos previos pasan otra vez918366 y1649154 comprobaciones y13/12 fallos
deliberados. Conservan sus resultados:72 discrepancias del perfil anterior y103
del floor32 rechazado. El comprobador anterior de pares solo cambia dos anclas
de mutacion para los nuevos nombres/precedencia; no se suavizan oraculos.
Verilator global pasa51 configuraciones sin nuevas exenciones. Los recibos
historicos permanecen inmutables; estos recibos nuevos acreditan los tres
modulos de laboratorio modificados. La ISA y el productor raw80 previo no cambian.

## Reconstruccion pendiente

Se evaluan64 tablas propias (64..67 bits, cuatro modos y cuatro desplazamientos).
La mejor alcanza1791/1810, todavia19 fallos. No se adopta: falta contrastarla
independientemente y no identifica el original.128 variantes de ventana fija,
redondeo por paso y terminacion alcanzan como maximo419/440 entradas factorizadas:
los21 fallos persisten. Se retienen tabla ceil67 y RTL de reconstruccion.
El siguiente paso es resolver las transferencias entre factores con esos testigos.

## Entrega fisica preparada

Suite04F57A7F814A118F:16011 observaciones,36 modulos,683008 bytes FAT12 incluida
carpeta, compatible con disco de datos720KB. Agrega688 casos:512 argumentos y16
seleccionados en PC0/2/3 por los cuatro RC, deduplicados. Conserva los14251 casos
genericos anteriores y BCD binario identico. Las diez entregas anteriores
conservan sus cuatro hashes. No hace falta ejecutar el PCS86 ahora.

El recolector sintetico verifica36 modulos,16011 filas y ocho fallos; nueve
pruebas del analizador pasan. Todas las instrucciones FPU se interceptan y el
batch se modela: no son resultados numericos nativos. La carpeta de entrega
PRODUCTO-CORTO contiene ZIP, manifest, recibo e instrucciones. Ejecutar desde
volumen escribible con8MB libres para resultados; conservar RUNxxxx completa.

## Evidencia reproducible

- f2xm1-short-product-followup.json: captura y plan fijado.
- f2xm1-short-product-study.json: familias, ambiguedades y exclusion exacta.
- f2xm1-short-product-rtl.json: Fraction, acoplamiento, protocolo y mutaciones.
- f2xm1-short-default-pair-regression.json y f2xm1-short-default-quotient-regression.json.
- f2xm1-short-product-lint.json y f2xm1-short-reconstruction-controls.json.
- dos-campaign-f2xm1-short-product.json: conservacion y entrega acumulativa.

Los archivos estan en evidence/. Las herramientas homonimas en tools/ guardan
resultados bajo un directorio nuevo build/ mediante --output; los modelos estan
en verification/. docs/sources.json registra origen GPL-3.0-or-later propio y las fuentes
primarias ya inventariadas. Esta fase no incorpora nueva fuente externa.
