# Base documental de las trascendentes

El [productor diminuto experimental](f2xm1-tiny-envelope.md) ya contrasta
resultados unicos de una envolvente software y rechaza bits ambiguos. No
completa el dominio, las excepciones ni la instruccion F2XM1 del secuenciador.

[Rafi Nave, Intel Israel, 1983, pp. 221-225](https://ethw-images.s3.us-east-va.perf.cloud.ovh.us/ieee/8/8b/Nave_implenent_transcendental_algos_1983.pdf)
describe CORDIC: reduccion, aproximacion del residuo y reconstruccion. Para
tangente usa un pseudocociente de 16 bits y un camino de 67 bits; devuelve
coordenadas X/Y, no exige X=1. Declara error relativo inferior a 3*2^-64.
Esto no determina todos los redondeos internos ni certifica bits del chip.

| Dominio | Manual Intel 1981, S-37/S-38 | Nave 1983, tabla 1 |
| --- | --- | --- |
| FPATAN | 0 < Y < X < infinito | 0 <= Y <= X < infinito |
| FYL2XP1 | 0 < abs(X) < 1-sqrt(2)/2 | sqrt(2)/2-1 < X < 1-sqrt(2)/2 |

Se conserva el conflicto en cero e igualdad. P87ALL prepara esos extremos,
ademas de los ceros de F2XM1. Ninguno lleva una respuesta de FPU posterior.

Consulta visual en memoria de pp. 222-225; PDF sin texto extraible, SHA-256
`1bf32980bd8989c3e0ad77bd23f2822150ed32386e2b05b306a8227eca88b2f5`,
423925 bytes. Referencia solo enlazada: no se conserva ni redistribuye el PDF.
No se ha traducido microcodigo ni importado una ROM. Existe ahora un
[nucleo matematico CORDIC experimental](tangent-kernel.md) con perfil Q128,
separado del calculo ISA hasta cualificar el perfil original de 64+GRS.
La [revision del redondeo y las excepciones](rounding-tangent.md) corrige la
interpretacion de 67 bits y documenta la admision parcial de faltas de pila.

La [fase F2XM1](f2xm1-reference.md) agrega un oraculo matematico independiente
y1488 observaciones E8087, separadas por PC/RC. Las palabras unnormal de PC2
impiden adoptar ese software como un perfil nativo sin contraste. Hay24
sondas adicionales en la campana DOS; el productor RTL sigue pendiente.
