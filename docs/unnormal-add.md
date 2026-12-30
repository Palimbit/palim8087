# Sumas y restas con normal dominante

Seguimiento: [unnormal no nulo con cero, PC64](unnormal-zero.md) agrega la copia
exacta conservando normalizacion en el rango matematico normal. Los otros
dominios excluidos abajo siguen acotados; la fase original no los cualificaba.

Intel agosto de 1981, S-70, tabla S-25: la normalizacion del operando de mayor
valor absoluto determina la del resultado de suma/resta. Se implementa el
dominio con un normal finito de valor absoluto estrictamente mayor que un
unnormal finito no nulo. La comparacion usa el valor, no el orden de los bits
crudos de exponente/significando. Los signos y el orden de la resta son libres.

El nucleo cuenta ceros iniciales y construye significandos de trabajo exactos
de 64 bits y exponentes con signo, sin alterar los registros fuente. El
exponente de trabajo puede quedar por debajo del minimo temporal; normalizar
una entrada no genera U por si solo. Se alinean los valores y se aplica el
camino comun de suma/resta, PC/RC y rango al resultado. Cancelaciones cercanas
pueden producir U, denormal gradual, cero con signo o resultado corregido sin
mascara. El control conserva el pop de las variantes de registro.

Tambien quedan habilitadas sumas/restas de memoria cuyo denormal corto/largo
se convierte a un unnormal menor que el normal dominante: D enmascarada se
conserva junto a las banderas del resultado. D sin mascara detiene la operacion
antes de escribir; no se pierde el operando original ni se produce pop.

Siguen fuera los empates de magnitud normal/unnormal, el unnormal dominante,
dos unnormals, pseudo-ceros y denormales temporales crudos. Multiplicacion y
division no se habilitan por normalizar sus entradas. No se supone que el
comportamiento de un x87 posterior sea una referencia del 8087.

La referencia compara fracciones exactas y cuantiza el resultado matematico;
no reproduce el contador de ceros del RTL. Hay casos para los 63 posibles
ceros iniciales, inversion entre orden de exponentes crudos y valor, magnitudes
iguales de codificacion distinta, cancelacion minima, precision, signos,
redondeo y mascaras. El banco integrado comprueba destinos, resta inversa,
TOP circular, pop despues del resultado, punteros, ambos registros, CU durante
lecturas, pausas, respuesta retenida y FNINIT durante lecturas/escrituras.

Regla arquitectonica documentada y resultados de simulacion; la cualificacion
fisica y los tiempos originales siguen pendientes. Reproducir con
`tools/check_unnormal_add.py`, `tools/check_memory.py` y `tools/check_lint.py`.

La regla S-25 tambien se ha cotejado visualmente con S-70 del complemento
Intel de julio de 1980 (121586-001 Rev. A), referencia solo enlazada en
`sources.json`. No se ha conservado una copia del PDF.
