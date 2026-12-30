# FPATAN PC64: uno/dos giros y primera normalización — 2026-12-07

La opción `EXPERIMENTAL_FPATAN_PC64_D14` (apagada por defecto) admite
normales positivos PC64 con d=14, ambos órdenes de significando. Se reutiliza
el [productor común](fpatan-pc64-general-rtl.md) ampliado en la
[primera rotación](fpatan-pc64-first-rotation.md). No se habilitan d<14 ni
precisiones reducidas fuera de sus guardas previas.

## Tres recorridos

Sean A y B los significandos de X e Y (J=2^63). Si B<A se toma i=15:
X'=A+B/2^29, Y'=2B−A a escala −15. Si B>=A, se toma i=14:
X'=A+B/2^28, Y'=B−A a escala −14. Si 2Y'>=X' ya transferida,
se toma i=15, usando las coordenadas anteriores en ambas expresiones.
En este caso X todavía cabe en 64 bits; 2Y'>=X' implica A<4J/3 más
la cota de la suma. Si no se toma el segundo giro, se generan 67 bits
por división de Y en la escala −14; en los otros dos recorridos son 66.
El residuo bruto permanece en escala −15 y Q<2^66.

La reconstrucción suma el residuo de la corrección Padé y las constantes
C14/C15 en rejilla común −16; no redondea entre los giros. Las 1.695
observaciones archivadas ya concordaban. La nueva muestra independiente
de 6.283 casos incluye 1.536 vecinos de empate en X inicial, 384 en
X del segundo giro y 2.827 colas de cociente dirigidas. Se distinguen
80 empates en X inicial y seis en el segundo giro frente a nearest-even.
Otros 192 casos siembran P/IEM/C1. Los 330 cortes dirigidos reproducen
48 cuadrados por camino, productos 48+48+42 y 48 casos de reconstrucción
que fallarían si se redondeara el resultado parcial a 64 bits.

## Corrección de la primera normalización de X

La muestra de las tres rutas d14 pasó inicialmente, pero en el análisis
de d0/1 apareció una diferencia entre redondear al doble de la rejilla
cuando X cruza 2^64 y redondear primero en la rejilla anterior. Se buscaron
nuevos A cercanos a 2^64, B<A, y se obtuvieron **192 contraejemplos d14**
que difieren un ULP: todos confirman el segundo orden, ninguno el anterior.
Si la suma efectiva es Z=(A<<s)+B y A aún está normalizado en la rejilla
original, se calcula `X1=(Z+2^(s−1))>>s`. Si su exponente aumenta,
se borra el bit inferior de X1 al representar la coordenada efectiva.
En d14/d15 cada giro admitido empieza con X en esa rejilla.

La primera sonda exacta del campo de X no observó los valores completos
porque algunas escrituras eran adyacentes al campo. Se conserva su recibo
inconcluso, aunque los 240 resultados numéricos y 128 controles sembrados
coincidían. Un observador con ventana acotada, que conserva únicamente
las palabras candidatas y no código o volcados de memoria, confirmó las
48 palabras X (32 d14, 16 d15): solo la transferencia antes del cambio
de rejilla. La regla se aplica también a la anterior rotación d15; todas
sus observaciones anteriores permanecen concordantes. No se atribuye
el mecanismo a silicio original sin el contraste físico.

El RTL registra el redondeo en una suma de 65 bits y borra el bit inferior
si hubo acarreo de magnitud; reutiliza el comparador del divisor para elegir
la segunda rotación y el mismo divisor, multiplicador y suma de residuo.
Se usan tres constantes alineadas y una suma de 69 bits, con dos bits
para seleccionar las tres rejillas finales. No se importa microcódigo ni
se añade un segundo motor aritmético.

La latencia desde la aceptación es 221 flancos habilitados con solo i=15,
223 con solo i=14 y 224 si se toman ambos; son flancos del servicio propio,
no relojes originales. No se lanza una división redundante del cociente
sin girar. Se conservan los cinco limbs, el pop y la publicación de P/C1,
FRSTOR y la devolución RQ/GT. FNINIT puede cancelar cada estado, incluida
la elección del segundo giro, incluso durante pausa.

## Modelo común que queda preparado para d0–13 (software)

[Primera formulación](../verification/fpatan_pc64_fixed_vector_reference.py):
se inicia en i=d+(B<A) para 0<Y<X. Se lleva Y a la escala de i,
se duplica al avanzar y se gira si Y>=X. Tras el giro Y'=Y−X se conserva
exacto y X'=X+Y/2^(2i) se transfiere a 64 bits. En una rejilla duplicada
posterior X e Y alineada son pares; el residuo Y no precisa redondearse.
Se recorre i hasta 15, se calcula Q=floor(Y*2^66/X) y se suma el residuo
con las constantes alineadas a −16. Para d=0 solo B<A está en el dominio.

La hipótesis de constantes matemáticas con OR de cola coincide en
3.873 de 4.042 observaciones (588 archivadas y 3.454 nuevas), con 169
fallos. Se observan los quince números de giro en 240 ejecuciones diádicas
de E8087 1.3. Comparados con los intervalos racionales calculados de forma
independiente, sus colas difieren ±1 unidad GRS en índices 1,3,4,5,7,8;
las otras nueve concuerdan. No se extraen palabras ROM ni instrucciones,
solo números de un campo scratch ya identificado; el cálculo de los
intervalos permanece en el código de verificación.

Usar las constantes observadas deja 24 desacuerdos de una ULP, todos en
d0/1 y con X cruzando el límite de significando. Aplicar la primera
normalización de la sección anterior recupera los 24; el modelo reproduce
las 4.042 observaciones. Se congeló otra semilla: 2.068 casos nuevos,
192 de ellos que distinguen el orden de redondeo (192/192 corrección,
0/192 modelo anterior). Se repiten 17.370 registros previos, incluidos
d14/d15, y todos concuerdan. En 84 trazas de transferencia X nuevas, 82
muestran solo la palabra correcta. En dos aparece un valor intermedio
ambiguo en el primer campo: la segunda copia numérica, observada después
con orden de escrituras, contiene únicamente la palabra corregida.
Se conservan ambos recibos y el orden; no se confunden instrucciones del
invitado con el tiempo físico. El [modelo corregido](../verification/fpatan_pc64_fixed_vector_corrected_reference.py)
queda listo para diseñar el controlador común y cualificar los límites
amplios y las precisiones reducidas. **No está integrado en RTL d0–13.**

## Campaña física

P87ALL 7C727934DB7EA379 no contiene recetas d14 PC64. El
[plan de 256 recetas](../evidence/fpatan-d14-physical-plan-20261207.json)
incluye empates, selección, productos, reconstrucción, normalización
incluyendo 64 recetas nuevas del último contraste, y PM/IEM/C1. Se suma
al pendiente d15 de 192 recetas, para consolidar 448 en el próximo P87ALL
sin preparar el PCS 86 más de una vez. Los resultados previstos son
software, no respuestas verificadas del chip. No se cambia el ZIP vigente.

## Regresiones finales y ajuste MiSTer

- 8.852 registros de unidad, 2.274.612 comprobaciones; 5.381 d15 y
  18.350 del productor anterior. Secuenciador d14 con/sin C1:
  5.971.484 comprobaciones por variante; 5.381 d15 y 9.402 anteriores
  también pasan con la nueva opción activa. Ocho mutaciones fallan con
  sus testigos, incluida la primera normalización.
- FNINIT en los 16 estados, pausas de cinco flancos y 18.183 comprobaciones.
  Se repiten 38.510 históricos, 21.285 aritméticos, 72 lint y lint activo.
- 2.336 escenarios de pines en ocho perfiles 8086/8088, 8/10 MHz externos
  y 48/50 MHz de servicio. 162.352 ciclos, todos los retornos RQ/GT T4+1,
  cuatro relojes sin espera. No se adelantan los acuses.

| Cyclone V 5CSEBA6U23I7, servicio 48 MHz | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| d14 corregido, sin tablas d31/d32 | 19.324 | 10.507 | 2 | +2,081 / +0,255 | +12,370 / +0,118 |

+214 ALM respecto a d15, cinco registros y mismos M10K. Solo el 8087
con su interfaz aislada; no el core del PC. R3 no se modifica y no se
prueba todavía un 8087 original. [Recibo](../evidence/fpatan-d14-20261207.json).

**Continuación:** el [controlador común PC64 d0–15](fpatan-pc64-vectoring.md) lleva esas reglas a RTL y permite reemplazar ambos caminos rápidos de esta fase. Se conserva el recibo anterior.
