# FPATAN PC64 d=31 con comparador compartido — 2026-12-06

La nueva opción `EXPERIMENTAL_FPATAN_PC64_GAP31`, por defecto apagada,
admite el caso d=31, B>A, de operandos normales positivos PC64.
Conserva el caso A=B previamente admitido de cociente diádico y
no cambia la palabra de ese extremo. Bajo la nueva opción y
C1 experimental, también publica C1 raw=0 en el caso diádico.
Con la [tabla anterior](fpatan-pc64-table.md), ambos órdenes de
significando de d=31 están cubiertos en este dominio.

## Regla y productor

Sea Q67=floor(B*2^66/A), Q64=Q67>>3 y t=Q67&7. Se resta
una unidad inicial si t<2 y otra por cada corte Q64 alcanzado
de la [referencia](../verification/fpatan_pc64_gap31_reference.py).
Las 36 constantes pertenecen a ocho listas de cuatro o cinco
cortes, medidas previamente en E8087 1.3. El banco compara
las 36 entradas de ROM del RTL con esos enteros exactos.
C1 raw=0, P se publica después del pop, y RC no cambia la palabra.

La ROM de 64x64 bits tiene dirección {cola, índice}; las cuatro
entradas de cada cola están presentes, y su quinta solo existe
en colas 2–5. Una lectura síncrona y un solo comparador de
64 bits compartido con la tabla previa sustituyen el banco
de comparadores paralelos. Un índice y un contador de tres
bits completan el barrido en seis flancos habilitados:
precarga del primer corte y cinco comparaciones (se ignora
el quinto inexistente). Luego se utiliza el sumador PC64 ya
existente con un delta negativo de 0 a 5. No se inicia otra
división ni se modifica el cociente durante el barrido.
La palabra final se captura antes de escribir las cinco
palabras de ST(1). No se adelanta TOP, P, BUSY ni el acuse.
Los casos antiguos de un solo corte conservan un flanco de
comparación y el caso diádico su ruta anterior.

El modelo es una observación de software, no una confirmación
en silicio ni una afirmación sobre el reloj nativo del 8087.

## Validación

4.560 observaciones de E8087 1.3 de la fase anterior, 1.440
semillas nuevas PM/IEM/C1 cubriendo 180 grupos (cola, recuento,
RC y caso diádico), todas coincidentes. 521 registros permiten
detectar la confusión entre cola cruda y GRS con sticky.

El banco RTL ejercita 6.003 vectores por variante C1. Los
testigos de exclusión de la opción, cola jammed y pérdida del
quinto corte constituyen controles negativos. Se ha comprobado
FNINIT en cada uno de los índices 1–6: el testigo exige los
cinco cortes, el contador debe conservarse tras cinco flancos
de servicio deshabilitado y la cancelación debe limpiar la
operación antes de la escritura. La siguiente operación debe
retirar correctamente su palabra y no heredar C1 ni el recuento.

Doce recetas adicionales ya están en P87ALL: 4 TRN00 y 8 APC00,
8 con P enmascarada y 4 desenmascarada. Coinciden con E8087.
No se vuelve a generar un programa para el PCS86.


## Regresiones y ajuste aislado

- 6.003 vectores por variante C1 (1.890.397 comprobaciones).
  Los tres controles negativos fallan como se espera; los de
  sticky y quinto corte fallan por la palabra de destino.
- 5.351+8.312+3.743+3.724+8.869+16.181 vectores de las
  ampliaciones anteriores, 38.510 históricos, 21.285 aritméticos,
  139 C1 derivados de P87NEXT: todos pasan.
- Los seis controles FNINIT y pausa pasan, con recuento exacto
  de 0 a 5 tras cinco flancos deshabilitados.
- 2.880 escenarios de pines (360 por perfil, 180 grupos de
  cola, recuento, P y semilla C1 con dirección par e impar);
  200.160 ciclos y 2.880 devoluciones RQ/GT en T4+1.
  Cuatro relojes sin espera; 8086/8088 a 8/10 MHz externos,
  servicio 48/50 MHz. No se anticipan acuses.
- 71 lint más perfil activo. Fit aislado 5CSEBA6U23I7 a
  48 MHz: 17.809 ALM, 9.664 registros, 4 M10K; dos M10K
  adicionales para la ROM de 4.096 bits, +78 ALM y +6 registros.
  Slow setup/hold +1,236/+0,259 ns, fast +12,015/+0,121 ns.
  CPU y placa excluidas; falta el refit final.
- R3 permanece intacto, sin RBF nuevo ni prueba física del original.

La [fórmula general de residuo](fpatan-pc64-general-residue.md)
encontrada durante esta fase reproduce las tablas y el contraste
de todas las escalas 16..30 en 16.125 registros, incluido el
modelo de anchuras finitas; aún no se activa en RTL.

[Recibo de validación](../evidence/fpatan-pc64-gap31-20261206.json).

**Continuación:** la [opción de productor común](fpatan-pc64-general-rtl.md)
permite prescindir de esta tabla y de la tabla normalizada 32;
si ambas opciones se activan, conserva el barrido de 36 cortes.
