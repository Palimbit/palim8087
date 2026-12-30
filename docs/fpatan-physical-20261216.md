# FPATAN según el 8087 original, 2026-12-16

La [captura del PCS 86](pcs86-capture-20261216.md) desmiente las rutas
PC24 y PC53 que se habían tomado de E8087 1.3. Se retiran del RTL.
`d` es la diferencia de exponentes brutos entre X (ST0) e Y (ST1).

| Dominio, con 0<\|Y\|<=\|X\| | Comportamiento medido en el Intel D8087-2 |
| --- | --- |
| d<64 | Arcotangente de 64 bits al más cercano. Ignora PC y RC. Signo de Y |
| d>=64 | Cociente Y/X con PC y RC. Signo XOR |
| d>=64, U enmascarada | Redondea en la rejilla desnormal con el ancho de PC. Los empates suben |
| Bandera U enmascarada | Solo con RC al más cercano o truncado, y si el exponente final es cero. Incluye el resultado cero |
| U sin máscara | Exponente envuelto y U. Si redondea al menor normal, se guarda sin envolver y sin U |
| P | Siempre activa |

La frontera de PC está medida a ambos lados, en d=63 y d=64. El signo con
operandos mixtos y d<64 solo está medido en d=1 y d=63. PC=01 no se midió
y sigue rechazado.

## Contraste del secuenciador con el chip

Cada caso exige palabra, etiqueta, banderas, TOP y C1.

| Grupo | Antes | Ahora |
| --- | ---: | ---: |
| 0<Y<X normales | 776/1.399 | 1.399/1.399 |
| Con signo | 39/128 | 128/128 |
| Resultado por debajo del rango normal | 123/334 | 334/334 |
| Y=X | 48/48 | 48/48 |
| Y>X, no admitido | 0/32 | 0/32 |
| Etiqueta falseada, no admitido | 0/5 | 0/5 |
| Formatos especiales | 61/699 | 116/699 |

Ningún caso que coincidía deja de hacerlo. Pasan también 50.519 vectores
PC64 distintos de las fases anteriores, en el rango normal, y las 3.471.099
comprobaciones de la aritmética común. Es simulación del secuenciador. No
se han repetido los escenarios de pines ni se ha probado en placa.

Ajuste aislado a 48 MHz: 20.533 ALM, 668 menos que antes.
[Recibo](../evidence/fpatan-physical-20261216.json).

    python tools/check_fpatan_pcs86.py --texts TEXTOS --iverilog-bin BIN --output SALIDA

## Opciones retiradas

PC53_FIXED, REDUCED_SHORT, PC24_MIDDLE, REDUCED_VECTORING y
REDUCED_UNDERFLOW desaparecen. NO_ROTATION conserva solo la igualdad y
SUB33 solo la ruta PC64. Los informes y comprobadores de PC24/53 describen
E8087, no el chip. Para reproducirlos hay que usar la revisión 7be1d4d.
