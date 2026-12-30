# FPREM: cocientes especiales y D previa

Fecha 2026-12-16. Investigación exploratoria sobre la revisión e0f29ff.

El banco de software ejecutó 1.440 casos de cociente en E8087 1.3.
Incluye 320 casos de 64^N+1 y 64^N+2, con N de 1 a 10, y vecinos.
El modelo devolvió el resto exacto y los bits matemáticos del cociente.
En 131 repeticiones, el runtime 1.1 con la interfaz 1.3 coincidió con
1.3 para el mismo contexto ajustado. Intel advierte que los bits del
cociente son incorrectos en el 8087 para esos dos casos, sin identificar
los valores que devuelve cada chip. La simulación de E8087 no determina
los bits originales. [Manual de programación de Intel, sección 17.17.7.4](https://www.intel.com/content/dam/support/us/en/documents/processors/pentium4/sb/25366821.pdf).

Con D sin máscara y señal externa de interrupción enmascarada, se
observaron los 16 patrones de CC mediante FNSTSW antes y después de
FPREM, seguidos de FNSTENV y FNSAVE. E8087 1.3 borró C1/C2 y conservó
C0/C3. El runtime 1.1 ya borra C1/C2 al restaurar el contexto. Al poner
el desnormal en ST(1), el runtime 1.1 observó I en lugar de D y alteró
el resultado guardado. Son observaciones de software y no establecen
el comportamiento del chip original. El intento con interrupción externa
habilitada agotó el límite de instrucciones de la máquina de prueba.

La captura de cocientes conserva los signos, cocientes vecinos, restos
cero y no cero, y la selección del contexto anterior. La prueba directa
de D incluyó controles de FADD, FCOM y FXAM. Los datos y las sondas
están fijados por tamaño y SHA-256 en el [recibo](../evidence/fprem-quotient-dpre-scout-20261216.json).

El RTL sigue excluyendo los cocientes de la errata. Están pendientes la
publicación del resto y C2 con la política de CC elegida, su prueba de
acuses, y una captura en el PCS 86 que resuelva los bits originales.
También queda confirmar los CC de D previa en el chip. La colección DOS
debe consolidar las recetas pendientes antes de la sesión física.
