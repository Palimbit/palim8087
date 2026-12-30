# FXTRACT del 8087 original

Se ha conectado `D9 F4` a la ejecucion normalizada, con dos resultados exactos:
el exponente sustituye al antiguo ST0 y el significando pasa al nuevo ST0.
La pila baja una posicion. PC y RC no reducen ni redondean los resultados.

Intel, suplemento numerico de agosto de 1981, S-35, describe explicitamente
que **un cero produce dos ceros del mismo signo que la entrada**. Se conserva
esa regla original. Para un numero normal finito se devuelve el significando
original, con signo original y exponente sesgado 3FFF, y el exponente verdadero
como entero exacto en temporal de 80 bits. Por ejemplo, +16 produce +1 y +4;
-1 produce -1 y +0. Cero negativo produce -0 y -0.

La unidad combinacional original `palim8087_extract.sv` cubre normales de todo
el rango temporal y ceros verdaderos. Unnormals, denormals, pseudo-ceros,
pseudo-denormals, infinitos y NaN quedan explicitamente fuera de cobertura:
respuesta de laboratorio 1, sin modificar datos, TOP ni etiquetas, ni inventar
banderas de silicio. No se heredan reglas de coprocesadores posteriores.
La descripcion S-35 y la tabla S-57 (excepcion I) no resuelven suficientemente
todos esos efectos especiales; la campana fisica ya preparada incluye FXTRACT.

Una fuente vacia o destino de push ocupado, con I sin mascara, produce la
respuesta previa I sin publicar resultados. Con destino ocupado e I
enmascarada se publica un unico indefinido en el destino de push y se conserva
el antiguo ST0 como ST1, incluso si estaba vacio. Es la salida comun de
overflow descrita en `rounding-tangent.md`; no se fabrican dos indefinidos.
La fuente vacia con destino libre e I enmascarada sigue fuera de cobertura.
Estas reglas documentales y de ingenieria inversa esperan contraste fisico.

Se reutiliza el camino de dos destinos del intercambio: primero se escribe y
publica el nuevo significando y su TOP; despues se sustituye el antiguo ST0 por
el exponente, con su propia etiqueta y sin otro movimiento de TOP. BUSY se
mantiene hasta terminar ambos destinos. CU puede consultar o cambiar CW entre
etapas; los resultados ya capturados no cambian. FNINIT cancela las escrituras
pendientes y vacia las etiquetas incluso despues de la primera publicacion.
Las observaciones CU durante etapas internas siguen siendo una eleccion del
protocolo de laboratorio pendiente de contraste con el chip.

El oraculo Python calcula con fracciones exactas el exponente binario y
reconstruye el valor, independientemente del codificador entero del RTL.
65.662 entradas comprueban todos los exponentes normales y ambos signos, mas
bordes y clases fuera de cobertura. Otras 2.048 secuencias integradas incluyen
PC/RC, ceros de ambos signos, pila circular, etiquetas, pausas, contrapresion,
consultas CU, cambio de CW y cancelacion entre publicaciones. El modelo de
transferencias comprueba ademas 5.088 secuencias y los 65.536 pares de bytes del
decodificador. Son expectativas matematicas y de especificacion, no vectores
obtenidos de un 8087 fisico.

Reproduccion: `tools/check_extended.py`; comprobacion estricta con
`tools/check_lint.py`. El suplemento cita 27-55 relojes, tipico 50, en S-57.
Se conserva como dato documental, no se programa ese intervalo como una demora
fija: los ciclos actuales cuentan trabajo del secuenciador, no relojes originales.
No se ha medido area, velocidad FPGA ni comportamiento en placa. El proyecto
todavia no constituye una candidata completa.
