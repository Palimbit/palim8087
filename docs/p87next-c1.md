# C1 tras P87NEXT: contraste preliminar — 2026-12-03

El [análisis de la captura](mister-p87next-fixes.md) deja 30 diferencias
en los códigos de condición, todas en el bit 9 (C1). La captura de
MiSTer tenía C1=0 y E8087 1.3 C1=1. Se ha comprobado la hipótesis de que
C1 refleja el incremento de magnitud del último redondeo.

Se restauraron contextos con C1 inicial alternado entre 0 y 1, y se
comprobó su conservación por FRSTOR/FNSAVE antes de ejecutar el
opcode de prueba. Se congelaron los resultados y el incremento
esperado con los oráculos racionales ya utilizados en el proyecto.
Los casos tienen excepciones enmascaradas, incluyen ambos signos,
empates, casos exactos y recurrentes y RC0..3. La aritmética usa
PC24/53/64. FRNDINT y las conversiones enteras se evalúan de forma
independiente del PC.

| Operación | Palabra y excepciones | C1 esperado | C1=1 observado |
| --- | ---: | ---: | ---: |
| FADD/FSUB/FMUL/FDIV | 576/576 | 576/576 | 132 |
| FRNDINT | 128/128 | 128/128 | 36 |
| FIST/FISTP entero 16/32/64 | 384/384 | 384/384 | 108 |
| Total | 1088/1088 | 1088/1088 | 276 |

En esta muestra, la palabra de estado final de E8087 se ajusta al
incremento de magnitud del redondeo, independiente de C1 inicial.
Esto explica la causa probable de varias diferencias de la captura,
aunque no cualifica el bit de condición de todos los opcodes. No se
han probado aquí O/U, P desenmascarada, NaN, pseudoformatos ni los
redondeos internos de los trascendentales (especialmente FYL2XP1).
Esta observación preliminar no cambió el RTL del RBF R2.
La [implementación posterior](round-c1-retirement.md) conserva el perfil
original de R2 y ofrece C1 opcional para dominios calificados en simulación.

La siguiente fase debe comprobar esas fronteras y propagar C1 de forma
selectiva junto a la escritura/pop final, sin alterar acuses. El manual
Intel 1981 S-10/S-82 documenta otros usos de los CC, no establece por sí
solo el contrato general aquí inferido. El PCS86 original continúa
siendo la referencia física pendiente.

[Recibo del experimento](../evidence/p87next-c1-software-20261203.json).
Reproducción: `tools/probe_p87next_c1.py --output <directorio_nuevo_de_build>`,
con `BLUMACH_BUILD_ROOT` configurado y los objetos E8087 1.3 escaneados y
fijados localmente.
