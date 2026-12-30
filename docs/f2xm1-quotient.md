# F2XM1: cociente final y resultado experimental completo

Se completa la cadena de palabras hasta dos resultados reales de 80 bits:
reduccion -> transferencia -> N/D -> reconstruccion -> division -> RNE64.
**El perfil numerico general sigue rechazado y no se habilita en ISA.**
La verificacion del cociente acredita ese contrato aritmetico, no la
seleccion de controles originales del 8087.

## Contrato del cociente

`palim8087_f2xm1_quotient` recibe N positivo Q83 de 87 bits y D Q66
normalizado de 67 bits. Calcula N/(D*2^17), incluyendo N=0; rechaza D sin
bit entero. Normaliza N en serie, conserva un resto exacto y obtiene 65
bits fraccionarios tras el bit entero. Guard/round y resto sticky llegan
al redondeador comun de 64 bits. No utiliza division combinacional gigante.

RC es explicito en este componente matematico: nearest-even, abajo, arriba
y truncado. No se afirma que F2XM1 aplique el RC de esa forma. La salida
`inexact` indica exclusivamente si el cociente se representa exactamente;
**no es la excepcion P del 8087** y no resume los recortes anteriores.
No se modifica estado arquitectural ni se infieren IRQ/IR o excepciones.

El rango de este formato cerrado produce resultados normales entre los
exponentes -84 y 4; no se necesita inventar una politica de subdesbordamiento.
El acarreo hasta 16, los empates y los cuatro RC se prueban directamente con
Fraction exacta y el codificador independiente propio. Servicio de 0 a 153
flancos habilitados, no ciclos originales del coprocesador.

## Pareja y cadena completa

`palim8087_f2xm1_quotient_pair` retiene dos divisiones hasta que ambas
terminan. Sus latencias pueden ser distintas: cero/rechazo inmediato en
una rama y normalizacion larga en otra. La rama rapida no se consume antes
de que la lenta este disponible. Devuelve ambos datos y sus inexactitudes,
y marca rechazo si cualquier denominador es invalido. Maximo 155 pasos.

`palim8087_f2xm1_word_result` enlaza la cadena N/D anterior con esta pareja,
usando RC0 como control del perfil experimental. Entrega ambos paquetes de
80 bits; no selecciona uno como palabra fisica por coincidir con software.
La igualdad entre ellos tampoco acredita fidelidad: el perfil completo
conserva discrepancias conocidas. La entrada sigue siendo el contrato de
palabras normalizadas del reductor, no un operando ISA de 80 bits.

Su contador es ahora de nueve bits. Maximo de contrato: 337 pasos, probado
con entrada de palabra 4 e indice inicial 0. Para residuos no diminutos,
N inicial Q83>=2^18; reconstruir no lo disminuye. Por tanto el cociente
tarda como maximo 135 pasos, la cadena previa 196, y los enlaces seis:
196+135+6=337. Para la rama diminuta, la cadena previa es como maximo 107
y el cociente 152; ese limite es menor. Los ceros/rechazos no lo superan.
Nada de esto fija el reloj, Fmax o calendario nativo de F2XM1.

## Controles que no resuelven las discrepancias

Se contrastan 37 variantes: salida directa y transferencias a 64..72 bits
con floor, nearest-even, ceil y round-to-odd, seguidas de RNE64. Sobre los
1810 argumentos PC3/RC0 disponibles ninguna mejora el total directo:
1738 coincidencias, **72 discrepancias**. De estas, 51 no tienen factores
segun el reductor propio y 21 si. Todas las variantes tienen testigos que
las rechazan; no se selecciona un ancho como original por sus coincidencias.

Esto solo excluye esas variantes con N/D y reconstruccion fijados. No
descarta otros controles de transferencia, preparacion de N, division o
constantes. No se recogen datos nuevos ni se reinterpreta E8087 como silicio.
Recibo `evidence/f2xm1-quotient-controls.json`.

## Validacion y limites

Pasan **3740 vectores individuales**, **961 parejas** y **927 entradas de
cadena completa por cada uno de los dos perfiles** (6555 ejecuciones).
Total: **1649154 comprobaciones RTL** y doce fallos deliberados detectados.
Incluye empate, sticky, acarreo, exactitud, RC vivo, pausa, normalizacion,
latencia asimetrica, contador y cancelacion de hijos. INIT y recuperacion:
154 puntos del cociente, 156 de la pareja y 338 por perfil completo.
Lint global 51/51 y cuatro configuraciones dedicadas, sin nuevas exenciones.

707 argumentos observados alimentan el enlace completo y se comparan con
el modelo racional. Frente al resultado software, el perfil principal aun
discrepa en 72 y la variante floor32 rechazada en 103. Esos fallos se guardan
en el recibo; el exito del banco no se convierte en aprobacion numerica.
No se modifica ningun productor/secuenciador ISA existente. Sin nueva
sintesis, area, Fmax, PC original, casos especiales o tiempos fisicos.
Recibo `evidence/f2xm1-quotient-rtl.json`.

## Campana del PCS86 conservada

Se comprueba que la suite **E430BEB3C89085A5** ya contiene PC3/RC0 para los
72 testigos principales y los 103 de floor32. Se verifican sus cuatro
archivos entregados por SHA. No se genera otra version: siguen siendo 15197
observaciones, 34 modulos y 657408 bytes FAT12 incluida carpeta. No es
cobertura de resultados fisicos; solo existencia de entradas/CW. La version
vigente sigue siendo `palim8087-pruebas-PCS86-20261031-F2XM1-ND`. Recibo
`evidence/f2xm1-quotient-coverage.json`.

Quedan los controles originales de preparacion/transferencia y los fallos
numericos, dominios/PC/excepciones y retiro de la instruccion general. El
cociente y la conexion ya estan disponibles para estudiar esos controles
sin perder el resto exacto ni confundir los resultados de ambos extremos.
