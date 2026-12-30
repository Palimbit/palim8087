# Publicación de C1 al retirar el redondeo — 2026-12-03

La [segunda captura de P87NEXT](mister-p87next-fixes.md) en PC1512/MiSTer
confirmó las dos correcciones de R2 y conservó las mismas 30 diferencias
C1 del primer ensayo. Los estados numéricos, TOP, tags y los campos de
memoria comparados coinciden en las 308 filas con los perfiles seleccionados.
El RBF físico R2 no se modifica en esta fase.

## Alcance del nuevo perfil

EXPERIMENTAL_ROUND_C1 selecciona el incremento de magnitud del redondeo
de destino. La opción se transmite desde los pines al secuenciador,
está deshabilitada por defecto y se limita a dominios contrastados:

- FADD/FSUB/FSUBR/FMUL/FDIV/FDIVR de registro, incluidas formas DC/DE
  e instrucciones con pop, con ambos operandos normales y etiquetas
  coherentes. Resultado normal o cero, sin O/I/Z/D. En PC24/53/64,
  acepta P con y sin máscara. No se extiende a aritmética de memoria,
  entradas cero, unnormal o desnormal, ni saturación de exponente máximo.
- U enmascarada solo en PC64 y RC0/RC3 con resultado desnormal canónico
  no nulo. Las diferencias de palabra y flags U de los demás PC/RC
  se registran por separado; no se altera la política previa de rango.
- [FSCALE con U enmascarada](scale-masked-normal-20261214.md) para ambos
  operandos normales en PC24/53/64. Usa el incremento del redondeo
  gradual, también para cero y para J=1 con exponente cero. La instrucción
  espera los cinco acuses de ST(0).
- FRNDINT con entrada normal y FIST/FISTP de 16/32/64 bits con fuente
  normal y una conversión válida. P con y sin máscara. No se amplían
  C1 de NaN, inválidos, BCD o conversiones reales.
- FYL2X/FYL2XP1 del productor experimental de desplazamientos normales
  −78..−16, en el dominio de producto normal ya admitido. Se usa
  exactamente el incremento del último redondeo del producto; no se
  deduce del resultado aproximado sin información GRS. Las demás rutas
  de logaritmo, FPTAN, FPATAN y F2XM1 conservan sus perfiles propios.

C1 se registra cuando el productor entrega su respuesta. El registro
se reinicia en cada instrucción y en FNINIT. Se publica exclusivamente
en el último METADATA o POP_METADATA, después de las cinco escrituras
de un resultado y del acuse de un destino de memoria. El pop comparte
la publicación, y los códigos C0/C2/C3 no se modifican. La máscara de
conocimiento de C1 permanece sin definir en esta nueva ruta empírica:
el valor raw se puede observar y contrastar, pero no se afirma una
garantía nueva del silicio original. No se modifica la lógica de
transferencia, RQ/GT, READY, WAIT ni la publicación anterior de las
excepciones de las rutas ordinarias.

La fuente de la regla es E8087 1.3 y los oráculos racionales propios;
Intel 1981 S-10/S-82 describe otros usos de CC y S-19 la retirada de
excepciones, pero no establece universalmente esta regla para C1.
La [investigación inicial](p87next-c1.md) se conserva.

## Contrastes del modelo

- 1.088/1.088 casos ya congelados de aritmética finita, FRNDINT y
  conversiones enteras con C1 inicial 0/1.
- 234/234 casos de P desenmascarada con IEM 0/1. El manejador invitado
  coincide con los eventos esperados; no es una medida eléctrica de INT.
- 288 observaciones de U enmascarada: 48/48 en el nuevo dominio PC64
  RNE/chop no nulo. Fuera de él quedan contrapruebas con 184 diferencias
  de palabra o flags (y 20 de C1 en la muestra U completa). Se preservan
  sin extrapolar una regla universal ni cambiar el RTL de rango.
- 29.312/29.312 observaciones archivadas de FYL2X/FYL2XP1 coinciden
  también en el incremento final. 412/412 casos adicionales siembran
  C1 inicial, varían RC, PC, signos y PM. El testigo físico 313F de
  FYL2XP1 devuelve la palabra 3FE38A7FAC5DF0129BD2 con incremento 1.

## RTL y transporte

La regresión del nuevo perfil contiene 2.895 vectores, 2.647 admitidos
y 248 controles excluidos. Se ejecuta tanto con opción activa como
apagada; verifica C1 en cada flanco antes y después de la retirada,
estado de pila, destino, P/IEM, cancelación FNINIT, y propuesta de
store retenida con paso de servicio desactivado. Dos mutaciones
deliberadas (publicación antes de pop y pérdida de incremento) fallan.
Se han reproducido las 139 recetas físicas R2 calificadas por el perfil
en el secuenciador, activado y desactivado, con los 30 testigos C1
objetivo. La proyección del resto de P87NEXT no añade discrepancias.
Esto no es una tercera captura física ni certifica los demás dominios.

Pasan los ocho perfiles de pines (120 escenarios por combinación,
960 en total). Incluyen 384 destinos FIST/FISTP de 2/4/8 bytes,
direcciones pares e impares con READY, 68.160 ciclos físicos simulados
y 1.344 devoluciones de RQ/GT un reloj después de T4. Los pop y C1
se mantienen hasta el último acuse. Se corrigió un fallo del banco
preliminar que enviaba una ESC con disp16 sin los desplazamientos:
la segunda ejecución emplea el direccionamiento normal de dos bytes
con la misma dirección efectiva suministrada por el modelo de bus.
No se ajustó la lógica del 8087 para acomodar el defecto del banco.

Pasan de nuevo los 21.285 vectores aritméticos ordinarios, los 71
controles estrictos de Verilator y lint con la opción C1 y logaritmos
activos. Se eliminaron las dos sombras de nombres locales del
generador de logaritmos que ya provocaban ocho fallos de lint en R2.

La repetición histórica con C1 desactivado pasa también los 29.346
vectores de logaritmo activo y los 64 de opción apagada.

## Ajuste aislado en MiSTer

Quartus 21.1, Cyclone V 5CSEBA6U23I7, perfil experimental completo
con C1, 48 MHz de servicio. **17.362 ALM, 9.658 registros y dos M10K**.
Slow setup +1,563 ns, hold +0,251 ns; fast setup +12,101 ns, hold
+0,120 ns. Son 53 ALM más que el 8087 R2 aislado. No incluye la CPU
ni el core PC1512, no cualifica todavía el RBF completo R3 y no
sustituye el refit final solicitado.

[Recibo de resultados y huellas](../evidence/round-c1-retirement-20261203.json).

## Lo que falta

La integración R3B se ha contrastado físicamente el 4 de diciembre de 2026:
308 filas válidas, 304 coincidencias directas con E8087 1.3, cuatro del
perfil de constantes, 175/175 controles racionales. Las 30 diferencias
C1 se corrigen exclusivamente en el bit 0200h de FNSTSW, FNSTENV y
FNSAVE, sin modificar los otros campos salvo las muestras PIT. Se
mantiene la primera recogida ambigua como control negativo que falla.
[Recibo físico R3B](../evidence/mister-r3b-physical-20261204.json).

El perfil se mantiene experimental pendiente del 8087 original del PCS 86. Esta campaña 308/308 no
equivale a fidelidad completa de la ISA. Quedan dominios generales y excepciones originales, los
casos C1 fuera del perfil, y el calendario nativo. Cuando el 8087 esté cerrado hará falta un
ajuste final: se repetirá la medida aislada y el ajuste del core completo en MiSTer para el perfil
realmente elegido, sin confundir 48/50 MHz de servicio con los 8/10 MHz externos ni volver a
destinar el coprocesador a SiDi.
