# FBSTP con cociente exacto en los semienteros de exponentes 52–59

FBSTP admite los semienteros cuyo cociente binario es exacto después
del ajuste de media unidad. La ampliación pertenece al perfil
`EXPERIMENTAL_FBSTP_FRACTIONAL`. El conversor comprueba el resto del
último paso de la división ya en curso y continúa con la extracción
decimal cuando vale cero. Los semienteros de resto no nulo del primer
1/32 de la celda siguen siendo diagnósticos.

## Condición de exactitud

Sea `n = |ST(0)| + 1/2` para un semientero. El conversor calcula
`q = floor(n × 2^79 / 10^18)`. Como `10^18 = 2^18 × 5^18`, el
resto vale cero exactamente cuando `n` es múltiplo de `5^18`.
En ese caso `q = (n / 5^18) × 2^61`. Las dos posiciones bajas son
cero, por lo que el primer paso decimal que usa `floor(q/4)`
conserva todos los bits útiles. Las 18 cifras recuperan `n`.
La enumeración entera verifica 260.963 magnitudes, 521.926 operandos
con ambos signos. `n = 10^18` sigue teniendo prioridad de inválida.

Intel describe en S-31 el ajuste de 1/2, truncamiento, escritura y
pop. La errata iRMX 6.5 documenta que la aproximación puede almacenar
11 para 11,5. En el listado publicado, FBSTP comparte el divisor J3,
cuya llamada al ajuste de precisión se omite para FBLD/FBSTP. Se
consultó el flujo de control en memoria y se tomó el cálculo exacto
como soporte para esta familia. El listado y la errata dejan abierta
la decisión del chip cuando el divisor descarta bits.
[Suplemento original de Intel](https://www.pcjs.org/documents/manuals/intel/8087/) ·
[Notas Intel iRMX II](https://www.bitsavers.org/pdf/intel/iRMX/iRMX_II/) ·
[Predicados del 8087](https://www.righto.com/2025/12/8087-microcode-conditions.html) ·
[Listado Granite fijado](https://github.com/a-mcego/granite/blob/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt).

## Contrastes

- Las 544 observaciones de cociente exacto en E8087 1.3 coinciden
  en los ocho exponentes. Se cruzan los dos signos y los controles
  de PC y RC. Hay otras 187 observaciones de control, incluido el
  desbordamiento de 18 dígitos. Se repiten 379 observaciones con el
  runtime E8087 1.1 enlazado a la misma interfaz 1.3, sin discrepancias.
- En 810 observaciones adicionales de resto no nulo, 468 incrementan
  la magnitud frente al modelo base. A igualdad de exponente y bits
  bajos del cociente, 26 celdas cambian de decisión al variar la fase.
  Once tienen dos o más transiciones. Los 375 pares que cruzan el
  exponente de normalización del cociente conservan la decisión.
- Pasan 14.829 vectores en el conversor y otros tantos en el
  secuenciador. Se detectan siete fallos deliberados, incluidos
  recuperar el rechazo del cociente exacto y adelantar el pop antes del
  acuse del destino. Pasan 74 configuraciones de Verilator.
- En pines pasan 768 escenarios, 57.348 ciclos y 1.280 devoluciones
  RQ/GT un reloj después de T4. Se comprueban los diez bytes, TOP
  y etiquetas en destinos pares e impares y pausas del último T4.
  Los perfiles combinan 8086/8088 a 8/10 MHz externos y 48/50 MHz internos.

El ajuste aislado del 8087 en MiSTer da 21.154 ALM, 10.527 registros
y dos M10K a 48 MHz internos, con +1,628 ns de setup y +0,248 ns de
hold en la esquina slow. El ajuste completo del PC1512 sigue pendiente.

Las 126 recetas nuevas para el PCS 86 incluyen los ocho exponentes,
restos mínimos no nulos, 33 observaciones de transiciones de fase y
pares que cambian el exponente de normalización. Se guardarán junto
con el resto de la campaña DOS. El comportamiento de los semienteros
de resto no nulo dentro de la guarda y el calendario original de
la instrucción siguen pendientes de contraste en el 8087.

## Reproducción

`tools/probe_fbstp_exact_midpoints.py` y `tools/probe_fbstp_midpoint_phases.py`
generan las dos capturas de software. Pasar `--exact-midpoints` a los
bancos de conversión y pines para añadir los testigos de esta fase.
El recibo fija el plan, los resultados y las ondas archivadas.

[Recibo técnico](../evidence/fbstp-midpoint-exact-20261213.json) ·
[Plan físico](../evidence/fbstp-midpoint-exact-physical-plan-20261213.json).
