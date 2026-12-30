# Investigación del rango general de los logaritmos

Notas del 2026-12-01. Se estudiaron FYL2X alrededor de 1 y FYL2XP1
con desplazamientos de exponente −15 a −3, argumentos y productos
normales. Cuando 1+X es representable se ensayaron las dos instrucciones
con desplazamiento idéntico. La comparación usa E8087 1.3. La regla a la
que se llegó después está en [log-factor-reduction.md](log-factor-reduction.md).

La pseudodivisión sigue la estructura de Nave y la recurrencia de
Kahan. Para un residuo positivo r y un factor 1+2^-k, el ensayo
calcula r más r·2^-k menos 2^-k y conserva el factor si el nuevo
residuo es no negativo. Se evalúa la fórmula acotada en el último
residuo y se acumulan los logaritmos de los factores retenidos.
Se compararon constantes generadas con intervalos racionales y
la tabla que ya usa el modelo de F2XM1.
[Implementation of transcendental functions on a numerics processor](https://www.sciencedirect.com/science/article/abs/pii/0165607483901515) ·
[Pseudo-Division Algorithms for Floating-Point Logarithms and Exponentials](https://www.arithmazium.org/library/aaalibrary_toc.html).

- El modelo acotado coincide en 430/2184 observaciones. La primera
  pseudodivisión sube a 2127/2184 en ese banco y a
  595/864 con multiplicadores dirigidos a nuevas fronteras.
- Las variantes que prueban la escala de salida del segundo cociente
  y la tabla de F2XM1 se evaluaron sobre 936 entradas nuevas.
  Coincidieron con E8087 688 palabras frente
  a 672 de la hipótesis inicial de pseudodivisión.
- Se acotaron seis coeficientes con 240 observaciones
  adaptativas. Los testigos PC64 BFF0A50291FF5534C001 y
  3FF1D8EEB8CE73658001 aíslan un punto de 67 bits por intervalo.
  Variar solo el cociente, la tabla y la suma en el modelo acotado por
  la reducción inicial dejó uno de los dos casos sin solución en las
  combinaciones ensayadas.
- Se compararon 756 variantes de alineamiento del residuo PC64.
  Entre los perfiles compatibles con ambos testigos, se evaluaron
  en 312 nuevas observaciones el término desplazado de 68 bits
  y el residuo escalado de 67 bits, ambos con retención a impar del
  bit descartado. Coinciden en 175 y 173 casos. La hipótesis previa
  coincide en 211, de modo que las dos variantes quedan como
  explicación local de los testigos.

La comprobación final verificó 216 casos en −16 contra E8087 y en
el secuenciador. Se barrió la frontera del factor 2^-15 y los vecinos
representables de ambos logaritmos. El secuenciador completó 9.907
comprobaciones con los mismos valores de entrada y salida. Los bancos
reservados se ejecutaron después de fijar sus predicciones.

Las recetas y los bancos quedaron fuera del repositorio, en
`<builds>/palim8087-log-precision-exception-20261201/build`. El
[recibo](../evidence/log-pseudodivision-research-20261201.json) registra
las rutas de captura y reproducción, las huellas y las semillas.
