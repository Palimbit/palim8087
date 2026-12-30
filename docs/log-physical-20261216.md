# FYL2X y FYL2XP1 según el 8087 original, 2026-12-16

La [captura del PCS 86](pcs86-capture-20261216.md) contiene 2.064 casos de
ambos logaritmos. El RTL deja de seguir a E8087 1.3 y usa un módulo nuevo,
`palim8087_logarithm`. El [modelo entero](../verification/log_physical_reference.py)
describe la regla completa.

| Paso | Comportamiento medido en el Intel D8087-2 |
| --- | --- |
| Divisiones internas | Siempre 67 bits de cociente. E8087 las acorta con PC24 y PC53 |
| Productos | Se recortan sin sticky |
| Coeficiente final | Se normaliza a 67 bits antes de multiplicar por Y |
| Redondeo | Solo el producto final usa PC y RC. El empate sube. Una cola nula no sube |
| X=√2·2^k redondeada | El logaritmo es exactamente k+1/2. P queda inactiva si el producto es exacto |
| P en los demás casos | Siempre activa, aunque la cola sea nula |
| U y O | Se deciden después de redondear. Un acarreo hasta el menor normal evita U |
| C1 en desnormales | Compara con la palabra ya redondeada a longitud completa |

Las constantes de reducción y la escala son las ya usadas para E8087.

## Contraste del secuenciador con el chip

Cada caso exige palabra, etiqueta, banderas, TOP y C1.

| Grupo | Coinciden |
| --- | ---: |
| FYL2X, dominio documentado | 805/811 |
| FYL2XP1, dominio documentado | 890/893 |
| Multiplicador o argumento cero | 23/23 |
| Etiqueta falseada, no admitido | 0/26 |
| Formatos especiales, no admitido | 0/311 |

E8087 1.3, al que seguía el RTL anterior, difiere del chip en 272 de esos
1.704 casos documentados. Las nueve diferencias actuales ya existían.

## Sin explicar

- X=2^k·(1+2^-63) con PC24 o PC53: CDE8, CDEC, CDFA, CE0C, CE98 y CEAE. Con
  k=0 el chip devuelve Y·1,25·2^-126 en lugar de Y·1,44·2^-63. Con otro k la
  fracción parece perderse. El RTL da el valor matemático.
- FYL2XP1 con X de exponente −64 o −65 y RC dirigido: D2C5 y D2D7 difieren en
  una unidad final, D2CD solo en C1.
- X=2^k en FYL2X no se midió. Se trata como √2, es decir, producto exacto y P
  según la cola. E8087 activa P siempre. Para X=1 se conserva P activa.

## Circuito

Un sumador de 70 bits y los registros A, B y Q hacen las divisiones, los
productos, la reducción y el redondeo, un bit por paso. El caso más largo
probado tarda 693 pasos de servicio. A 48 MHz equivalen a 145 ciclos de un
8087 a 10 MHz. Intel documenta 900 ciclos como mínimo para FYL2X y 700 para
FYL2XP1. El calendario original no se reproduce.

| Ajuste a 48 MHz | Antes | Ahora |
| --- | ---: | ---: |
| ALM del perfil completo | 20.533 | 17.581 |
| Registros | 10.512 | 9.020 |
| ALM del logaritmo | 3.741 | 635 |

La cifra anterior del logaritmo suma dos módulos en el ajuste del 14 de
diciembre. Pasan también 120.000 vectores aleatorios contra el modelo,
10.000 con pausas, 3.000 en el secuenciador con cancelación por FNINIT y la
comprobación física de FPATAN. No se han repetido los escenarios de pines ni
se ha probado en placa. [Recibo](../evidence/log-physical-20261216.json).

    python tools/check_log_pcs86.py --texts TEXTOS --iverilog-bin BIN --output SALIDA
    python tools/check_logarithm.py --iverilog-bin BIN --output SALIDA [--slice] [--stall]

## Opciones retiradas

`EXPERIMENTAL_LOGARITHM` sustituye a FYL2X_POWER_TWO, LOG_ZERO_MULTIPLIER,
LOG_PC53, LOG_PRECISIONS, LOG_TINY_FULL y LOG_FACTORS. Los dos productores
antiguos quedan en `rtl/experimental` sin uso. Sus informes y comprobadores
describen E8087 y se reproducen con la revisión f52743f.
