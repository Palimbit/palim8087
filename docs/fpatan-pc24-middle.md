# FPATAN PC24 entre diferencias de exponente 34–63 — 2026-12-04

`EXPERIMENTAL_FPATAN_PC24_MIDDLE` es independiente de la [división
corta PC24/53](fpatan-reduced-short.md), requiere `EXPERIMENTAL_FPATAN_TINY`
y sigue desactivada por defecto. Admite X, Y positivos y normales en PC24
con diferencia de exponente bruto 34..63. El divisor PC64 truncado ofrece
los bits suficientes para representar `Q=floor(Ysig*2^26/Xsig)`.

En PC24 de esta franja se observó que un Q impar se conserva cuando
`Q<=0x5555555`, pero para `Q>0x5555555` se borra su bit inferior.
El límite es la celda `floor(4*2^26/3)`, no una comparación exacta
contra la razón racional 4/3. El barrido de los vecinos de la celda
rechazó esas dos reglas alternativas. Se normaliza después con el
exponente del cociente PC64 truncado. Los cuatro RC producen la misma
palabra, C1=0 y P. PM/IEM conservan el contrato de precisión posterior al
resultado. El perfil C1 escribe el valor raw solo en POP_METADATA; el
valor no se incorpora a la máscara definida de CC como afirmación sobre
el 8087 físico.

Se contrastaron 2.448 observaciones del primer barrido, 1.668 del corte,
744 archivadas y **3.816 entradas nuevas** con semillas independientes;
192 cruces C1/PM/IEM adicionales, todos correctos. La regla no se extiende
a d=33: 12 de 84 observaciones archivadas contradicen el modelo aunque
el barrido inicial de 76 coincidió. La guarda conserva d>=34 y no sustituye
las rotaciones generales.

## Regresiones y recursos

- 8.869 secuencias de RTL con C1 activo y otras 8.869 con C1 apagado,
  2.670.185 comprobaciones por perfil. El perfil previo sin esta opción
  rechaza el testigo del corte. FNINIT cancela antes de completar el pop.
- Se repiten los 16.181 casos de la división corta con ambas opciones
  habilitadas. Se repite también el corpus histórico de FPATAN de 38.510
  casos: 37.618 expectativas intactas y 892 nuevas admisiones (844
  división corta y 48 franja PC24). 1.773.907 comprobaciones correctas.
- 768 escenarios de pines en ocho perfiles 8086/8088 y 8/10 MHz
  externos, 53.376 ciclos de contexto y 768 retornos RQ/GT T4+1.
  Se conservan cabecera FRSTOR, READY, cadencia sin espera de cuatro
  relojes y ningún acceso numérico anticipado. 71 lint más perfil activo.
- MiSTer, 8087 aislado con ambas opciones y C1, 48 MHz internos:
  **17.459 ALM**, 9.658 registros, 2 M10K. Setup slow +1,808 ns, hold
  +0,257 ns; fast +12,226/+0,120. 97 ALM más que R3 aislado.
  No es el refit final ni una medición de temporización original.

El paquete único PCS86 7C727934DB7EA379 ya incluye otras 72 recetas
(TBI00=24 y APC00=48, 24 PM sin máscara); sumadas a la fase previa,
240 recetas cubren ambas guardas. Pasan contra E8087 1.3 y quedan por
capturar en el equipo original. El RBF R3 del PC1512 sigue intacto;
no hay nuevo RBF de máquina ni validación física de esta ampliación.

Pendientes: PC24 d<=33, FPATAN general PC64/PC53, U reducido y ambos
logaritmos de argumento general. [Recibo](../evidence/fpatan-pc24-middle-20261204.json).

Actualización: la [frontera 33](fpatan-pc24-gap33.md) quedó resuelta
en la fase posterior; se conservan estos datos como historial.
