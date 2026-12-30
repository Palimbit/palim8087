# FPATAN PC64: frontera normalizada 32 — 2026-12-06

La opción `EXPERIMENTAL_FPATAN_PC64_TABLE` (por defecto desactivada)
amplía el perfil tiny para operandos normales positivos en PC64:
diferencia de exponentes brutos d=32 y B>=A, o d=31 y B<A.
En ambos casos el cociente normalizado tiene exponente −32.
Las otras guardas permanecen intactas.

## Contrato de palabra

Sean A y B los significandos de 64 bits, s=(B<A),
Q67=floor(B*2^(66+s)/A), Q64=Q67>>3 y t=Q67&7.
Los primeros cocientes Q64 que restan una unidad, en hex,
son los obtenidos en el [estudio anterior](fpatan-sub33.md):

| Cola t | d=32, B>=A | d=31, B<A |
| ---: | --- | --- |
| 0 | C000000000000001 | C000000000000001 |
| 1 | CA62C1D6E5B52921 | C000000000000001 |
| 2 | DDB3D742C4CAA73B | CCCCCCCCCCCCCCCE |
| 3 | DDB3D742C4CAA73B | CCCCCCCCCCCCCCCE |
| 4 | EF77508B43F49205 | EF77508B80000000 |
| 5 | EF77508B43F49205 | EF77508B80000000 |
| 6 | 9CC470A05212E7D0 | nunca |
| 7 | AAAAAAAAAAAAAAAB | nunca |

En d=32, el ajuste es +1 cuando t>=6, menos uno cuando Q64
alcanza el umbral de t. En d=31 B<A solo existe el decremento.
El resultado conserva el exponente normalizado, etiqueta VALID,
C1 raw=0 y P posterior al pop, sin depender del RC original.
La tabla es un contrato empírico contra E8087 1.3, no una
reconstrucción confirmada del microcódigo de silicio Intel.

## Implementación

La aritmética expone `response_divide_tail=quotient[2:0]`
para respuestas de división normal, conservando independientemente
`response_grs=magnitude[2:0]` (sticky incorporado). No se vuelve
a dividir ni se añade almacenamiento para la cola.
Los 137 testigos del corpus que cambian de palabra al confundir
ambas salidas permiten un control negativo específico.

La nueva guarda solicita truncado PC64. Se reutiliza
`fpatan_residue_pending` para registrar el resultado del comparador
en un flanco habilitado antes de ajustar el significando. El sumador
PC64 comparte la corrección anterior y el delta −1/0/+1.
El secuenciador registra la palabra final antes de escribir ST(1),
sin admitir ninguna operación de memoria de FPATAN ni adelantar
TOP, P o el acuse. La inicialización cancela antes de la escritura.
El PC64 d=32 diádico conserva su palabra previamente calificada.

## Contraste software y campaña física

Se reutilizan las 4.389 observaciones verificadas previamente.
Se añaden 960 pruebas E8087 de PM/IEM/C1, cubriendo los 120 grupos
de d, cola, región y RC, con cero discrepancias.
Las 24 recetas que ya existen en APC00 de P87ALL
(12 P enmascarada y 12 desenmascarada) coinciden con el oráculo;
no se regenera el medio. Son 404 recetas acumuladas de las
ampliaciones recientes. El 8087 original sigue pendiente.


## Investigación de la siguiente región PC64 (solo software)

Para d=31 con B>=A, las ocho colas crudas tienen entre cuatro
y cinco transiciones monotónicas. El barrido anterior identifica
36 cambios dentro del significando normalizado; los 36 quedan
resueltos a precisión de una celda Q64, con cuatro RC y nuevos
denominadores en sus dos lados. La [referencia candidata](../verification/fpatan_pc64_gap31_reference.py)
aplica una resta inicial en colas 0 y 1, más una unidad por cada
corte alcanzado. A=B conserva el caso diádico validado previamente.
El nuevo modelo reproduce 1.236 registros del barrido, 2.314
observaciones de búsqueda y 1.010 de una muestra independiente,
4.560 en total, sin discrepancias de palabra, tag, TOP, P o C1.
No se integra aún esta región en RTL. La próxima fase debe
compartir el comparador de residuo entre varios cortes para
evitar multiplicar recursos, confirmar excepciones y repetir
la validación de pines. Las rotaciones generales, d menores
y precisión reducida fuera de las guardas siguen pendientes.


## Regresiones y ajuste aislado

- 5.351 vectores del secuenciador en cada variante de C1,
  1.621.973 comprobaciones por variante. Los dos testigos con
  la opción apagada fallan; también falla por palabra de destino
  el control que sustituye la cola cruda por GRS con sticky.
- Comprobaciones específicas d=31 y d=32 de FNINIT durante
  la corrección, tras cinco flancos de servicio deshabilitado y antes
  de escribir ST(1): 926 comprobaciones por testigo, pasan.
- Se repiten los bancos anteriores de 8.312, 3.743, 3.724, 8.869,
  16.181 vectores, los 38.510 históricos (1.774.355 comprobaciones),
  21.285 de aritmética ordinaria y 139 C1 de P87NEXT. Todos pasan.
- Pines: 3.584 escenarios d31 y 4.096 d32, en dieciséis perfiles
  8086/8088 externos 8/10 MHz y servicio 48/50 MHz: 533.760
  ciclos y 7.680 retornos RQ/GT a T4+1. Cadencia de cuatro relojes
  sin espera; no se adelantan acuses ni se lee contexto no admitido.
- 71 lint más perfil activo. Fit aislado Cyclone V 5CSEBA6U23I7
  a 48 MHz internos: 17.731 ALM, 9.658 registros, dos M10K;
  slow setup/hold +1,187/+0,253 ns, fast +11,931/+0,120 ns.
  +203 ALM frente a sub33. Sin CPU ni refit de placa.
- R3 físico se conserva; sin RBF nuevo, sin captura PCS86 original.

[Recibo de validación](../evidence/fpatan-pc64-table-20261206.json).

**Continuación:** [PC64 d=31 B>=A](fpatan-pc64-gap31.md) integra los
36 cortes mediante ROM y comparador compartido con esta tabla.
