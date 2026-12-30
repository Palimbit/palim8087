# FPATAN PC64: controlador común de rotaciones — 2026-12-07

La opción `EXPERIMENTAL_FPATAN_PC64_VECTORING` (desactivada por defecto)
integra el dominio de rotaciones PC64 para X e Y positivos normales y
0 < Y < X: diferencia bruta de exponentes d0..15, con B<A en d0 y
B>=A en d15. d15 B<A conserva el productor de cociente normalizado 16.
Puede coexistir con las opciones rápidas d14/d15, que mantienen su
prioridad; se pueden eliminar ambas para ajustar el perfil común. No
se modifica la elección de las rutas ordinarias ni se admite X=Y por
esta guarda.

## Coordenadas y ángulo

La [referencia entera corregida](../verification/fpatan_pc64_fixed_vector_corrected_reference.py)
conserva X e Y en la escala original: se inicia en i=d+[B<A], se
dobla Y al avanzar y se gira si Y>=X:

- Se conserva Y-X exactamente y se suma a X la antigua Y dividida por
  2^(2i). X se transfiere half-up a 64 bits; al cruzar por primera vez
  el límite de significando se redondea sobre la rejilla anterior y
  se descarta el nuevo bit bajo. En la rejilla ya doblada el redondeo
  emplea el bit bajo de la antigua Y desplazada.
- El comparador de la división restauradora calcula 2Y+bit-X también
  durante los giros. Se reutiliza el registro de producto para desplazar
  dos bits por flanco habilitado, reteniendo guard. El X efectivo se
  almacena en el divisor y la máscara de quince giros registra el camino.
- Tras i=15 se extrae Q=floor(Y*2^66/X) en 66 pasos de división. El
  cuadrado y el producto corregido usan la cola cruda y las reglas
  d14/d15 ya observadas. El residuo, más las constantes de ángulo
  alineadas a −16, se acumula en 82 bits aprovechando de nuevo el
  producto. Se normaliza un bit por flanco y se redondea half-up una
  única vez; no se redondean los sumandos individualmente.

Las constantes se derivan de intervalos racionales propios y seis
correcciones de cola de una unidad GRS observadas en los campos numéricos
del software E8087 1.3, no de código o ROM copiados. El estudio previo
también distingue el orden de normalización de X en d0/1 (véase
[la fase d14](fpatan-pc64-d14.md)).

## Contraste independiente

Se revalidan 4.042 observaciones anteriores, 2.068 de la segunda semilla
y 240 constancias de giros exactos. La nueva semilla fija 2.212 casos:
1.024 aleatorios, 948 fronteras racionales de selección de giro y 240
cortes de reconstrucción. Todos concuerdan en palabra, tag y los
campos de estado seleccionados; la reconstrucción con redondeo
intermedio falla en los 240 testigos. Se añaden 512 semillas de PM,
IEM y C1, también concordantes. La captura software no identifica ni
mide el 8087 físico.

La unidad RTL cubre 23.307 registros, 7.324.498 comprobaciones y 2.869
máscaras distintas; incluye los 8.852 d14 y 5.381 d15 ya probados por
las rutas rápidas, reejecutados por esta ruta. Latencia interna
de 252–386 flancos habilitados dentro de los vectores ensayados.
No es una medición de relojes del chip original. El control de
antiguo productor conserva los 18.350 casos de unidad.

El secuenciador pasa 9.074 casos por configuración C1 (7.910.106
comprobaciones cada una), 8.852 d14, 5.381 d15 y 9.402 del productor
anterior, además de 512 controles de prioridad de las rutas rápidas.
El primer ensayo de secuenciador descubrió que el generador reutilizaba
una etiqueta de cualificación C1 destinada a P desenmascarada y U
enmascarada, y marcaba las semillas de P enmascarada como no
cualificadas, aunque se había observado C1=0. Se corrigió el generador
y se repitieron todas las variantes; no se cambió el RTL ni se
relajó la comprobación de retirada. Ocho controles negativos
desactivan el productor o alteran selección, normalización, constantes,
cuadrado, producto u orden de reconstrucción. Todos son detectados.
FNINIT cancela en los 18 estados (29.135 comprobaciones),
cinco flancos de pausa por estado. P, C1 y pop se retiran al final,
no durante el cálculo ni las transferencias.

38.510 casos históricos (956 nuevas admisiones y 37.554 anteriores
sin cambio), 21.285 de aritmética ordinaria (3.471.099 comprobaciones)
y 72 lint pasan, además del lint del perfil activo.

La comprobación por pines pasa **4.096 escenarios**, 512 por cada
combinación 8086/8088, 8/10 MHz externos y 48/50 MHz internos.
Se observan 284.672 ciclos de bus, los 4.096 retornos RQ/GT ocurren
un reloj después de T4 y las ráfagas sin READY retenido conservan
cuatro relojes. FPATAN no realiza aquí transferencias de memoria;
las restauraciones de contexto sí ejercitan el bus. No se adelantan
cabeceras ni acuses.

## Preparación de PC24 y PC53 (solo modelo)

Los giros y las constantes de PC64 conservan las mismas coordenadas
para PC24 y PC53 en el dominio seleccionado. El residuo, sin embargo,
usa rejillas distintas. Para Q de 67 bits, las observaciones apoyan
estas fórmulas de residuo alineado a −16:

- PC24: C=Q>>40. Usar R=(C−[C>=363])<<41. La bisección y 264
  testigos alrededor y dentro del intervalo fijan el primer préstamo
  en Q=0x16b0000000000 (363 celdas). El control con préstamo incondicional
  no reproduce los residuos diminutos.
- PC53: Q55=Q>>11, N=floor(Q55*(Q>>36)/2^56).
  K=ceil(N*Q55/(12*2^63+N)); R=max(0,(Q55−K)>>3)<<9.
  El cuadrado requiere ambos truncados: no equivale a reducir el
  cuadrado PC64 calculado previamente. Tampoco basta la cúbica ideal.

La primera hipótesis del divisor falló en 88/96 cortes nuevos y se
conserva ese recibo fallido. El nuevo ancho de la parte alta del
cuadrado recuperó esos casos; la segunda hipótesis (Q crudo) falló
en 96/398 nuevos cortes. Q>>11 en el primer multiplicando recupera
todos. Se reejecutan 6.154 registros y pasan 390 cortes independientes
que distinguen Q crudo, Q>>10, Q>>12, Q>>33 y los anchos altos 35/37:
6.544 observaciones concordantes en total. Se añaden 256 semillas
PM/IEM/C1 ya concordantes en la campaña previa. Quedan las bandas
sin giro d16..23, las excepciones y la integración RTL. No se habilitan
nuevas instrucciones ni precisiones con este modelo. [Referencia
numérica](../verification/fpatan_reduced_vectoring_pc53_width_reference.py).

## Ajuste aislado MiSTer

| Cyclone V 5CSEBA6U23I7, servicio 48 MHz | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| Vectoring común sin tablas d31/d32 ni rutas rápidas d14/d15 | 19.370 | 10.343 | 2 | +1,790 / +0,250 | +12,292 / +0,112 |

Conserva todos los márgenes positivos, supone +46 ALM y −164 registros
respecto a d14. No comprende el 8086 ni el core de placa y no es una
prueba de ajuste completo a 48 MHz ni un calendario del 8087 original.
La configuración de MiSTer R3 física queda intacta, no se genera otro RBF.

## Campaña original

El [plan de 336 recetas](../evidence/fpatan-vectoring-physical-plan-20261207.json)
añade 24 por d0..13 (incluidas PM/IEM/C1 y fronteras de selección y
reconstrucción). Se identifican otras 28 recetas ya incluidas en
P87ALL. En total quedan 784 nuevas pendientes de consolidación con
el plan d14/d15. No cambia el ZIP existente ni se pide otra recogida
al dueño; se hará una sola campaña cuando el PCS 86 esté disponible.

[Recibo de componente](../evidence/fpatan-vectoring-20261207.json).

**Continuación:** las [rotaciones PC24/53](fpatan-reduced-vectoring.md) ya están integradas y verificadas en el mismo controlador. Se conserva este recibo histórico.
