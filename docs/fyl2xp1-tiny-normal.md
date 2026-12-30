# FYL2XP1 con desplazamientos diminutos y producto normal

Perfil opcional `EXPERIMENTAL_LOG_TINY_FULL=1` junto con las precisiones
PC24, PC53 y PC64 del productor experimental. Admite ST(0) y ST(1)
canónicos normales de ambos signos cuando el exponente de X está entre
−16382 y −79 y la suma del exponente de X y el exponente sesgado de Y
satisface la guarda de producto normal. Cubre los cuatro RC y la
excepción posterior de precisión, con ambos valores de PM e IEM.
El resultado sustituye ST(1) y se retira ST(0) al publicar los metadatos.

Por debajo de −78 las correcciones alineadas del cuadrado, numerador y
divisor se descartan. El recíproco del desplazamiento positivo conserva
el bit pegajoso en el denominador interno `2^66+1`. Se limita la
distancia interna a 70 (71 tras renormalizar el recíproco); el producto
usa la escala completa. Así se reutilizan el divisor, el multiplicador,
el redondeo por precisión y las señales de retirada del secuenciador.

## Validación reproducible

- El modelo entero y el RTL coinciden con 2.592 observaciones de E8087 1.3,
  864 por precisión. Hay 288 casos con P desenmascarada y cruces de IEM.
  El secuenciador comprueba palabra exacta, etiquetas, TOP, P y C1 con la
  publicación empírica de C1 activa y desactivada. Incluye la cancelación
  FNINIT después de dos escrituras y antes de publicar metadatos.
- El control con la ampliación apagada falla en el testigo de C1. El
  control sin saturación de distancia falla en la palabra de −128.
  Las 960 referencias del intervalo anterior pasan con la ampliación
  activa y desactivada. Se repiten 29.346 vectores históricos, incluidas
  cuatro nuevas admisiones de −79 y 30 rechazos de guarda, más 64
  testigos con el productor desactivado.
- Pasan 2.016 escenarios de pines 8086/8088, a 8/10 MHz externos y
  48/50 MHz internos, 140.112 ciclos de bus y 2.016 devoluciones RQ/GT
  en T4+1. Se ejercitan FRSTOR par e impar con READY, las señales de
  excepción y el resultado exacto del logaritmo. El logaritmo de
  registros no solicita una segunda adquisición de bus.
- Pasan 73 configuraciones de lint, incluida la ruta de pines con el
  perfil habilitado. Los bancos y capturas se identifican en el
  [recibo](../evidence/log-tiny-normal-20261212.json).

La ampliación está desactivada por defecto. El cálculo general de
FYL2X y la reducción por múltiples factores de FYL2XP1 con
desplazamientos mayores que la guarda actual siguen pendientes.
También quedan la franja de transición normal/U fuera de la guarda,
los casos especiales y el contraste de palabras y tiempos con el chip.
El [plan de campaña](../evidence/log-tiny-normal-physical-plan-20261212.json)
reserva 168 recetas para la próxima recogida conjunta del PCS 86.

## Ajuste aislado en MiSTer

Quartus Prime Lite 21.1.0 Build 842, Cyclone V 5CSEBA6U23I7.
A 48 MHz de servicio, el componente y su interfaz digital usan
19.768 ALM, 10.366 registros y dos M10K. Las cuatro esquinas
pasan: slow setup/hold +1,931/+0,256 ns y fast +12,101/+0,119 ns.
La medida corresponde a puertos virtuales del componente aislado.
El refit del core PC1512 y la validación del reloj de la placa
pertenecen a la integración final.

## Frontera de la primera versión

La [fase de subdesbordamiento](fyl2xp1-tiny-boundary.md) integra la frontera descrita aquí para X de −16382 a −79.

En el primer escalón fuera de la guarda, donde el exponente sesgado de
Y más el exponente de X suma 1, E8087 1.3 coincide en 960 resultados
normales con las tres precisiones, cuatro RC y PM enmascarada.
Con suma 0, se observan 712 normales concordantes, 125 subnormales con
P y 123 subnormales con U y P. Estos datos de software identifican
dónde ampliar la guarda y dónde investigar la retirada subnormal.
