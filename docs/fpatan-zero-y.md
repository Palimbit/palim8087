# FPATAN con Y=±0 — 2026-12-08

Se integra `EXPERIMENTAL_FPATAN_ZERO_Y`, desactivada por defecto y
subordinada a `EXPERIMENTAL_FPATAN_TINY`. Es una ruta interna de FPATAN,
no una instrucción adicional. La guarda exige X normal positivo, Y
exactamente ±0, sus etiquetas VALID/ZERO coherentes y PC24/53/64.
No generaliza a X=0, X negativo, formatos no canónicos, Y no nulo
negativo ni Y>X.

## Modelo de E8087 1.3

Para el exponente sesgado eX:

- eX<16: `3FEE:0000000000000000`, signo positivo.
- 16≤eX<64: exponente `16381−eX`, signo positivo, fracción cero.
- 64≤eX<16382: exponente `16382−eX`, signo de Y, fracción cero.
- eX≥16382: cero con signo de Y.

P=1, C1 raw=0, tag VALID si exponente no cero, ZERO si cero. La palabra
con exponente no cero y fracción cero no debe normalizarse ni sustituirse
por un resultado IEEE atan2. Se conserva la hipótesis anterior rechazada
por 432 testigos de la primera reserva independiente, y el
[modelo revisado](../verification/fpatan_zero_v2_reference.py): 384
exploratorios, 1.824 de contraste, 432 nuevos. Se añaden 384 casos
sembrados con PM, IEM y C1, verificando palabra, etiqueta, TOP, P/C1 y
la existencia de evento software. 3.024 observaciones concordantes en
total. Aun sin PM, P se retira junto con el destino y el pop; el
perfil de control decide la interrupción según IEM. No se afirma
verificación del chip ni de su reloj original.

## Integración y guardas

El secuenciador captura explícitamente la etiqueta de ST(1) para FPATAN.
La ruta de cero se ejecuta en ARITH_START empleando una resta de
exponente de 15 bits y el resultado especial existente, sin iniciar
ninguno de los dos divisores. El destino se escribe en cinco palabras
mediante la secuencia normal; P/C1, TOP, tag y respuesta se retiran de
forma atómica. Se propaga la opción hasta los pines. Las opciones
anteriores mantienen su prioridad en las ramas normales.

El primer banco principal dio 3.024 coincidencias; un contraejemplo
independiente reveló que una etiqueta ZERO con palabra normal, admitida
por el nuevo decodificador, podía entrar en la ruta normal. Se reproduce
el fallo y se exige etiqueta VALID en dicha ruta. El RTL final rechaza
seis entradas excluidas o contradictorias (incluidas X=0, X negativo,
pseudodesnormal/infinito y etiquetas inconsistentes), conservando
operandos, TOP, etiquetas y flags. No se atribuye el rechazo diagnóstico
al silicio original. FNINIT se ejerce antes del cálculo, tras una
escritura parcial y antes de METADATA, con PM=1/0 y parada de servicio;
ninguna retirada tardía. Se abortó el primer fit antes de completar y
se repite con la guarda final.

## Regresiones

- 3.024 casos de secuenciador, 478.144 comprobaciones por C1 habilitado
  y deshabilitado; cada perfil incluye cancelación y conservación de
  flags/CC excepto el C1 cualificado. Se comprueba que no hay petición
  ni respuesta de ambos divisores en la rama cero.
- 13.808 casos U, 448 fronteras normales, 2.048 mezcla de perfiles
  anteriores y 1.024 mezcla cero/U; siete controles negativos
  (clamp de exponente, signo temprano/tardío, tag de cero, C1,
  opción y perfil padre desactivados). Contraejemplo de guarda aparte.
- Banco específico de guarda: 204 comprobaciones; seis cancelaciones
  FNINIT en tres fases, 1.902 comprobaciones.

## Campaña física

El [plan cero Y](../evidence/fpatan-zero-y-physical-plan-20261208.json)
reserva 336 recetas adicionales en las tres PC y cuatro RC, con ramas de
exponente/signo y máscaras PM/IEM/C1. No duplica ninguna receta exacta
existente ni de los planes pendientes; ahora son 2.056 pendientes de
consolidar en el único P87ALL. No necesitan una campaña DOS aparte.

## Cierre de simulación y ajuste aislado MiSTer

38.510 históricos, 1.100 admisiones anteriores conservadas (ninguna
receta de cero nueva en ese corpus), 21.285 aritméticos ordinarios,
72 lint estrictos y lint activo. 4.624 escenarios de pines (184, 190
y 204 por perfil para PC24, PC53 y PC64), 321.368 ciclos y 19.811.508
comprobaciones; 24 combinaciones PC/bus/reloj, todas las devoluciones
RQ/GT en T4+1 y cuatro relojes externos sin espera.

Cyclone V 5CSEBA6U23I7, Quartus 21.1, servicio interno 48 MHz.

| Servicio | ALM | Registros | M10K | Slow setup / hold ns | Fast setup / hold ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| 48 MHz | 19.808 | 10.364 | 2 | +1,979 / +0,257 | +12,301 / +0,120 |

-39 ALM, +0 registros frente al perfil anterior, tablas PC53
y vías rápidas d14/d15 apagadas. No incluye CPU ni placa y no certifica
los relojes físicos del 8087 (objetivos de bus 8/10 MHz).

## Próximo paso: operandos normales con signo (solo software)

Un sondeo de 816 casos E8087 1.3 incluye 624 de orden de magnitud
normal y 192 invertidos. Para normales de magnitud 0<|Y|≤|X|, la
[regla candidata](../verification/fpatan_signed_normal_reference.py)
ignora ambos signos si la diferencia bruta de exponentes es menor
de 64; desde 64 usa XOR y, si negativo, intercambia RC1/RC2 antes
del cálculo positivo, restituyendo el signo al resultado. Coinciden
los 624 iniciales y 1.536 nuevos con significandos, igualdad y U
enmascarada de frontera y extremos. 768/768 controles sembrados coinciden.
Se conservan las observaciones de orden invertido como diagnóstico
y no se extrapola la regla a ese caso. Sin RTL ni chip físico.

[Recibo](../evidence/fpatan-zero-y-20261208.json).

La integración posterior de signos, C1 PC64 y formatos especiales está en [cierre de FPATAN](fpatan-completion.md).
