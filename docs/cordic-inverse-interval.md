# Reconstruccion inversa con intervalos conservadores

`rtl/experimental/palim8087_cordic_inverse_interval.sv` es un instrumento RTL
para cualificar la informacion numerica conservada. **No es el datapath de
produccion ni una implementacion de los redondeos internos del 8087.** No se
conecta al secuenciador ni cambia la cobertura ISA de FPTAN.

Las fuentes algoritmicas ya registradas son Nave 1983 pp. 222-223 y el analisis
de FPTAN de Shirriff 2026; no se incorpora una nueva fuente externa. El codigo,
modelo racional, pruebas y mutaciones son originales del proyecto GPL-3.0-or-later. El
ancho del instrumento es una eleccion de verificacion, no una atribucion de
microarquitectura historica.

Se suministran cuatro extremos enteros con signo en una unidad binaria comun,
por defecto 192 bits. Los intervalos cerrados contienen X e Y. Se recorren
los indices 15..0, usando decision[15-i], y se aplica simultaneamente:

    X' = X - Y/2^i
    Y' = Y + X/2^i

Con signo, los limites inferiores requieren floor y los superiores ceil.
Para X inferior se resta ceil(Y superior/2^i); para X superior se resta
floor(Y inferior/2^i). Para Y se suman respectivamente floor(X inferior/2^i)
y ceil(X superior/2^i). Todas las expresiones usan los extremos anteriores.
La monotonia de suma/resta y el redondeo hacia fuera prueban por induccion
la inclusion de las rotaciones exactas. Se pierde correlacion entre X e Y:
el rectangulo puede contener puntos que no pertenecen a la trayectoria real.

Un bit adicional en cada suma detecta desbordamientos, incluida la negacion
del minimo negativo al calcular ceil. Un intervalo invertido se rechaza al
capturarlo, con extremos cero y contador cero. Un desbordamiento tomado termina
con unsupported y extremos cero; una etapa no seleccionada no puede provocarlo.
Sin desbordamiento hay 16 flancos de servicio, independientemente de la mascara.
No son ciclos originales. Se admiten pausa, contrapresion, drenaje durante
pausa, drenaje/captura simultaneos e INIT con prioridad y cancelacion.

El enlace de verificacion convierte la pareja GRS a intervalos de unidad
2^-180. Si S=0 el valor es exacto; si S=1 se usa el cierre conservador del
intervalo abierto (word&~1, (word&~1)+2), con la escala de cada coordenada.
**No se trata S como una cifra literal.** La amplitud de 192 bits permite
representar ambos extremos sin perder las cifras del dominio actual de la
pareja; no se propone ese ancho para el coprocesador final.

En las 1952 entradas validas del frontend, el modelo comprueba la inclusion
de la pareja racional exacta despues de todas las rotaciones. Tras nearest64
en ambos extremos, el cociente completo conservador queda a menos de
3*2^-64 relativos de las cotas independientes de seno/coseno: maximo observado
2.010989*2^-64, redondeado hacia arriba. Es una comprobacion sobre estos
vectores, no una cota universal ni una confirmacion del chip.

Hay 445 entradas ambiguas al redondear X y 620 al redondear Y; el certificado
conserva tambien ejemplos y cuenta la union. La ambiguedad indica que este
rectangulo no decide una unica salida nearest64. No prueba por si sola que
el chip necesite mas bits: parte procede del cierre y la perdida de correlacion.
Ni siquiera un resultado unico prueba equivalencia con el 8087: el instrumento
encierra rotaciones exactas, no transferencias intermedias originales aun
desconocidas. El proximo paso es cualificar esos controles y escalas; alimentar
el instrumento con una aproximacion puntual no resuelve esa diferencia.

La regresion incluye todas las 65536 mascaras, entradas del frontend,
signos, limites, divisiones negativas no enteras, intervalos invertidos y
desbordamientos. Usa Fraction para la transformacion y cuantizacion de cada
rectangulo, y una trayectoria racional independiente para la inclusion final.
Las mutaciones deliberadas verifican sensibilidad a signos, seleccion,
extremos, redondeo, desbordamiento y protocolo. No se ha sintetizado este
instrumento; no cambia ninguna medida publicada de ocupacion del 8087.

Ejecutar desde la raiz, eligiendo una carpeta build nueva:

    python tools/check_cordic_inverse_interval.py --iverilog-bin <bin> --output build/<nombre>

P87ALL no cambia: no se genera un resultado esperado de hardware a partir
de este modelo.
