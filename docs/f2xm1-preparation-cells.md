# F2XM1: restricciones sobre preparacion y transferencias N/D

La division restauradora queda fija en esta fase. Se investiga por que el
perfil general aun discrepa en 72 argumentos: 51 sin factores y 21 con
factores segun nuestro reductor. **No se cambia RTL ni se habilita ISA.**
Estos son limites sobre modelos de las observaciones E8087; no pruebas
directas del silicio ni identificacion de controles originales.

## Un divisor mas ancho no basta en este modelo

Para cada una de 1370 entradas sin factores se invierte exactamente la
celda de salida RNE64 y se obtienen todos los enteros D admitidos. Se
examinan 36 familias: divisor normalizado de 64..72 bits, con floor,
nearest-even, ceil y round-to-odd. El numerador se mantiene igual a la
entrada y el cuadratico exacto. A puede ser cualquier real global y B se
amplia sobre todo el intervalo de las dos palabras vecinas del modelo.

En 64 bits hay una entrada que no admite ningun divisor de esa rejilla.
En las restantes familias, los intervalos necesarios de A no se cortan.
Por tanto ninguna de estas familias explica todas las observaciones,
incluso permitiendo A de precision arbitraria. No se excluyen cambios
conjuntos de N/D, otros intervalos B o preparaciones del cuadratico.

Las celdas respetan los extremos abiertos/cerrados de nearest-even y
round-to-odd, incluidos intervalos que solo admiten un punto. Se comprueba
ademas que el resultado exige D en [1,2), justificando la rejilla utilizada.
7680 casos racionales validan las reglas de celdas. Total del instrumento:
62907 comprobaciones. Cada exclusion conserva sus testigos y fracciones.
Recibo `evidence/f2xm1-denominator-cells.json`.

## Tampoco basta un sesgo global de N

Con A y el denominador ceil67 fijados, se examinan dos familias completas:

```text
N = x + delta*2^(exponente_x-66)   (delta real global)
N = alpha*x                     (alpha real global)
```

Se construyen los puntos medios entre el resultado y sus vecinos reales
de 80 bits. Esto respeta la distinta separacion entre vecinos cuando se
cruza una potencia de dos. La paridad del significando determina si cada
extremo de la celda pertenece al resultado o a su vecino. Los dos extremos
de D amplian las restricciones de N hacia fuera.

Ambas intersecciones son vacias. Los testigos estan en el tramo de exponente
-16; el incremento normalizado necesita a la vez valores incompatibles,
y ocurre lo mismo con el factor multiplicativo. Hay 2740 verificaciones de
empates de los vecinos. No es una exclusion de transferencias condicionales,
de sesgos dependientes del argumento o de ajustes simultaneos de A y N.
Recibo `evidence/f2xm1-numerator-cells.json`.

## Fuentes y coordenadas alternativas

Se reconsulta el inventario publicado por Shirriff: enumera 3*log2(e),
catorce constantes logaritmicas y 64 bits fisicos para las doce primeras
constantes no CORDIC. El autor indica que los exponentes y significados
son interpretaciones. Esto no especifica la secuencia de F2XM1 ni autoriza
tratar los coeficientes matematicos de 67 bits ajustados a software como
palabras nativas. [Inventario de constantes](https://www.righto.com/2020/05/extracting-rom-constants-from-8087-math.html).

La distincion publicada entre fracciones temporales de 64 bits y tmpC de
68 bits aporta contexto para estudiar transferencias acopladas; tampoco
determina los controles particulares de esta instruccion.
[Analisis del sumador](https://www.righto.com/2026/06/intel-8087-adder-reverse-engineered.html).

Como hipotesis propia se estudia la identidad de coordenadas escaladas:
N=3*r y D=3*A-3*r/2+3*B*r*r/4. Las palabras de 3*log2(e) se generan y
certifican desde las cotas racionales propias de ln(2), a 64 y 67 bits;
no se copian valores de la tabla, ROM o codigo externo. Se prueban 540
combinaciones de transferencias/precisiones sobre 1810 argumentos. La
mejor obtiene 1693 coincidencias (1588 entre las variantes de constante
64); ninguna ajusta todas las respuestas.

Tambien se comparan factores 1..16, 2..16 y 2..15. Obtienen respectivamente
1738, 1738 y 1739 coincidencias. Esa pequena mejora de una variante no
identifica un lazo nativo: el numero de entradas del inventario no dice si
el microprograma reutiliza constantes ni como prepara el residuo. Todas
las topologias conservan fallos y se mantienen como experimentos negativos.
Recibo `evidence/f2xm1-preparation-coordinates.json`.

Las consultas son link-only. Se registra exposicion a fragmentos de otras
paginas de microcodigo y una pista de terceros, sin abrir/importar su
implementacion. No se adquieren originales, imagenes o palabras ROM.
No se afirma un proceso sin exposicion. Recibo de consulta:
`evidence/f2xm1-preparation-source-review.json`.

## Testigos originales preparados

Las exclusiones aportan trece argumentos testigo. Cinco no estaban en la
campana para PC3/RC0. Se agregan las combinaciones ausentes de PC0/2/3 y
RC0..3: 126 observaciones nuevas, con las 156 combinaciones de esos trece
argumentos cubiertas. No se incorpora una respuesta esperada del chip.

Suite **573CA94973D030F8**: **15323 observaciones, 34 modulos**, 660480 bytes
FAT12 incluida carpeta. Conserva campo a campo los 14125 casos genericos
anteriores y BCD1072, con mismo binario. COM maximo 52821 <65280. Pasan la
simulacion completa del recolector, ocho controles de fallos y nueve tests
del analizador. Es ejecucion sintetica con batch modelado, no DOS/PCS86.
Las nueve entregas anteriores siguen intactas.

Version completa: `palim8087-pruebas-PCS86-20261101-F2XM1-CELDAS`. No
deben mezclarse versiones. El perfil general vigente sigue con 72
discrepancias. Falta identificar las transferencias acopladas y la
preparacion efectiva del kernel; los controles originales, excepciones/PC
y retiro general no se deducen de estas exclusiones.
