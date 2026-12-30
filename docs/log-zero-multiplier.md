# FYL2X y FYL2XP1 con multiplicador cero

La opción `EXPERIMENTAL_LOG_ZERO_MULTIPLIER=1` admite ±0 canónico en ST(1).
En FYL2X, X es normal positiva. En FYL2XP1, X es normal de cualquiera de
los dos signos y cumple `0 < |X| < 1−sqrt(1/2)`. El límite se calcula
con una desigualdad entera exacta. Ambos códigos sustituyen ST(1) por
el cero con signo y hacen pop. [Manual Intel de julio de 1980, S-38](https://www.pcjs.org/documents/manuals/intel/8087/).

| Instrucción | Signo invertido respecto de Y | P observada en E8087 |
| --- | --- | --- |
| FYL2X | X menor que 1 | Para X=1 o X con fracción no nula |
| FYL2XP1 | X negativo | En todas las entradas de esta muestra |

Las 2.064 respuestas congeladas coinciden en resultado, signo, P y tres
PC con los cuatro RC. Incluyen 1.104 casos de FYL2X, de los que 168
dejan P limpia, y 960 de FYL2XP1. Se cubren ambos signos del cero y
los cuatro valores de 80 bits más próximos al límite publicado de
FYL2XP1 dentro del dominio. [Resumen de captura](../evidence/log-zero-software-summary.json).

El secuenciador comprueba que la etiqueta corresponde a cero canónico
antes de publicar. P se publica con el pop tras terminar las cinco
escrituras. IEM sólo inhibe el pin de interrupción digital. La opción
de FYL2X para Y normal sigue disponible por separado.
[Perfil de potencias de dos](fyl2x-power-two.md).

- 2.120 vectores activos y 92.168 comprobaciones, incluidos 56 rechazos.
  Las opciones desactivadas pasan sus 48 regresiones.
  [Secuenciador](../evidence/log-zero-sequencer.json).
- 1.632 escenarios en el banco combinado, 384 para los dos logaritmos
  con ±0. Pasa los perfiles 8086/8088 a 8 y 10 MHz nominales, con READY
  variable, 113.424 ciclos de transferencia, 1.632 devoluciones después
  de T4 y validación de cabecera antes del payload de FRSTOR.
  [Pines](../evidence/log-zero-fpatan-pins.json).

Quartus ajusta el 8087 aislado para el Cyclone V de MiSTer con las opciones
numéricas experimentales activas en conjunto. A 48 y 50 MHz internos usan
14.177 y 14.153 ALM, respectivamente, y pasan setup y hold.
[Ocupación y márgenes](current-resources.md).

Quedan los productos generales de FYL2XP1 y FYL2X, casos especiales, tiempos por operando y validación física. Las excepciones extremas cubiertas se describen en sus apartados.
La ruta ampliada se habilita al compilar el perfil experimental.


## FYL2XP1 con argumento cero

Si X es ±0 canónico y Y es cero canónico o un normal finito, el
perfil experimental devuelve ±0 con el XOR de los signos. La
etiqueta queda en cero y se retira un registro al completar las
cinco escrituras de ST(1). No se señala P. El informe de E8087
recoge 2.496 observaciones con los dos signos y las tres
precisiones, incluidos multiplicadores normales en ambos
extremos y P con y sin máscara.

La lectura del listado fijado localiza la bifurcación por X cero
antes de la aproximación. La rama compartida hace un pop y
copia el cero de un temporal según la clase de Y. El signo
corresponde al cálculo exacto y a las observaciones de E8087.
El control interno de signo y los tiempos originales quedan
por contrastar con el chip.
[Manual ASM86 de Intel](https://studylib.net/doc/27818999/121703-003-asm86-language-reference-manual-nov83) ·
[Recibo de pruebas](../evidence/fyl2xp1-zero-argument-20261118.json).

## FYL2XP1 con multiplicador unitario

El barrido con Y=1 toma 3.456 entradas en las tres precisiones y los
cuatro RC. Frente a E8087, redondear directamente el logaritmo
matemático produce 473 diferencias. La aproximación lineal con
log2(e) produce 693. Para 25 de los 36 grupos de exponente, signo y
PC, las celdas de redondeo ni siquiera admiten un único coeficiente
ajustado. Queda por aislar el redondeo anterior al producto. Este
resultado mantiene la ruta de multiplicador normal en desarrollo.
[Recibo e intervalos](../evidence/fyl2xp1-unit-factor-summary.json).

## Resultados diminutos de FYL2XP1 con dos operandos normales

Con UM=1, se admite la región en que los exponentes sin sesgo suman
−16.449 o menos. Para esa suma, X queda muy por debajo de un cuarto
en magnitud y |log₂(1+X)| < 2|X|. Por las cotas superiores de ambos
significandos, |Y·log₂(1+X)| queda estrictamente por debajo de medio
desnormal mínimo PC64.

E8087 devuelve cero del signo del producto con U/P para RC0 y RC3.
En RC1 y RC2 entrega cero con signo o el menor desnormal de la
precisión seleccionada, con P. El signo es el XOR de los operandos.
Los 2.736 casos congelados cubren ambos signos de X e Y, las tres
precisiones, los cuatro RC y vecinos del límite.

La opción `EXPERIMENTAL_LOG_ZERO_MULTIPLIER` incluye esta región.
Se verifica la escritura completa de ST(1) antes del pop y las
excepciones. El caso con U sin máscara necesita el producto con
exponente ajustado. Otros rangos y tiempos del chip quedan pendientes.
Pasan 7.400 vectores de secuenciador y 4.688 escenarios de pines
combinados. [Recibo](../evidence/fyl2xp1-masked-near-zero-20261119.json).

### Límite por precisión y modo de redondeo

La cota usa la unidad desnormal de la precisión seleccionada. Para RC0
exige una magnitud estrictamente inferior a media unidad. RC1, RC2 y
RC3 permiten subir un exponente mientras la magnitud siga siendo
inferior a una unidad. El signo, los bits U/P y la retirada siguen
la misma regla.

| Precisión | Suma máxima de exponentes en RC0 | En RC1, RC2 y RC3 |
| --- | ---: | ---: |
| PC24 | −16.409 | −16.408 |
| PC53 | −16.438 | −16.437 |
| PC64 | −16.449 | −16.448 |

Coinciden 1.728 observaciones de E8087 cerca de las nuevas cotas.
Pasan 6.536 vectores del secuenciador, con testigos de rechazo justo
por encima de cada cota y con U sin máscara. Se repiten las pruebas
de pines con los tres PC y los cuatro RC.
[Recibo conjunto](../evidence/transcendental-precision-20261119.json).
