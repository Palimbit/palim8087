# F2XM1: cola de semilla y contrato del cociente final

Siguen abiertas las 21 discrepancias del perfil general. Conservar el residuo
exacto al entrar en la reconstruccion, combinado con las transferencias de
cociente ensayadas, no resuelve el problema. No se cambia RTL o ISA.

## Ensayo conjunto sobre el corpus completo

Se contrastan 2.322 argumentos conocidos en PC3/RC0: 440 con factores y 1.882
sin ellos en el reductor propio. Se verifican las coincidencias entre entradas
duplicadas de los ocho recibos de observaciones originales.

N entra como residuo exacto o RNE64 del residuo. D permanece calculado desde
RNE64 con el producto corto congelado; no se altera simultaneamente su contrato.
Los pasos de reconstruccion siguen usando floor68. Al final se compara dividir
exactamente con 64..72 bits de transferencia, cuatro modos y dos anclajes:
exponente del cociente normalizado o exponente del numerador antes de dividir.
Este ultimo permite que se pierda un bit significativo al normalizar el cociente.
Son coordenadas propias, no registros o controles originales decodificados.

Las dos entradas por 73 transferencias producen 146 perfiles. Ninguno supera
las 2.301 coincidencias del perfil actual. Los mejores son el mismo resultado
RNE64 o alias que lo conservan; no aparece una nueva regla mejor.

| Entrada; cociente exacto antes del empaquetado RNE64 | Coincidencias | Fallos anteriores corregidos | Casos antes correctos que fallan |
| --- | ---: | ---: | ---: |
| Residuo RNE64 | 2301/2322 | 0 | 0 |
| Residuo exacto | 2300/2322 | 1 | 2 |

El residuo exacto deja 22 errores y mantiene siete fallos de factor aislado.
La ausencia de mejoras no excluye cambios conjuntos de D, operaciones entre
factores, otra reduccion o un retorno distinto del ayudante. No se conserva una
mejora parcial ni se usa la matematica ideal como sustituto del chip.

## Contrato generico de division y fuentes

La [patente Intel, reedicion USRE33629E, descripcion E](https://patents.google.com/patent/USRE33629E)
describe dos bits adicionales de cociente y sticky obtenido del resto no nulo.
Se escribe una comprobacion propia de ese contrato: division entera, extraccion
de G/R y decision de incremento con el resto. Concuerda con Fraction en los
cuatro RC para valores positivos normalizados. No determina donde F2XM1 aplica
estos controles ni que campos devuelve J14.

Se reconsultan tambien el [sumador](https://www.righto.com/2026/06/intel-8087-adder-reverse-engineered.html)
y la [ROM de constantes](https://www.righto.com/2020/05/extracting-rom-constants-from-8087-math.html)
analizados por Ken Shirriff. La anchura de la via, overflow, GRS y precision
significativa siguen siendo conceptos distintos. El inventario de constantes
no fija por si solo el bucle empleado por F2XM1. No se adquieren ROM, codigo,
fotografias o tablas binarias; se conserva la exposicion historica ya registrada.

El ayudante J14 previo al bucle, cuyo retorno completo sigue sin cualificar,
es la siguiente interfaz que debe investigarse. La consulta Granite anterior
ya identifico esa llamada y su referencia al registro de cociente; no prueba
una division final N/D del modo implementado por el laboratorio. Las nuevas
lecturas no proporcionan una especificacion completa para asignarle controles.
No se vuelve a leer el listado o el decodificador Granite en esta fase.

## Comprobacion y reproduccion

tools/check_f2xm1_seed_tail_final.py --output build/NUEVO genera el recibo.
evidence/f2xm1-seed-tail-final.json incluye 11 fuentes con huellas Git LF,
ocho entradas, puntuaciones y regresiones por perfil, y todos los errores
de las dos variantes con cociente exacto. La revision de fuentes esta en
evidence/f2xm1-seed-tail-source-review.json y docs/sources.json.

Se comprueban 3.404 errores locales de truncamiento, 250.776 equivalencias de
cuantizacion y 61.430 identidades RNE64 tras round-to-odd con precision suficiente.
El certificado generico de division agrega 18.756 verificaciones RC, incluyendo
45 valores sinteticos propios de empate par/impar, cola no nula y acarreo.
Estas verificaciones no son ejecuciones F2XM1 con RC dirigido ni pruebas fisicas.

No se realizan nuevas consultas E8087, sintesis o pruebas RTL de fuentes sin
cambios. La campana CFB3D7025E502433 ya contiene los 2.322 argumentos en PC3/RC0;
se verifican sus seis archivos actuales. Sin entrega DOS adicional, sin borrados
y sin atribuir disponibilidad a las carpetas historicas ausentes.
