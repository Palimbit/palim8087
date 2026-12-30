# FPATAN PC24/PC53: división corta inexacta — 2026-12-04

La opción `EXPERIMENTAL_FPATAN_REDUCED_SHORT`, desactivada por defecto y
subordinada a `EXPERIMENTAL_FPATAN_TINY`, amplía el perfil exacto anterior.
Se admiten X e Y positivos y normales, diferencia de exponentes sesgados
`d` de 64 a 16382, y cociente normal (en d=16382 solo Ysig≥Xsig).
Los cocientes pequeños con resultado de rango U y los otros formatos,
signos y diferencias menores mantienen la política anterior.

Sean A y B los significandos de X e Y. En PC24 se calcula
`Q=floor(B*2^26/A)` y en PC53 `Q=floor(B*2^55/A)`. La rejilla está
anclada en el exponente bruto, antes de normalizar. Si B<A se desplaza
la palabra un bit más y se decrementa el exponente. Cuando RC2 y existe
residuo, se añade **un bit del temporal de 64 bits**, no una ULP de
la precisión seleccionada. Los otros RC conservan el truncado y C1=0.
P se observa también en los cocientes exactos. El C1 observado se publica
solo bajo `EXPERIMENTAL_ROUND_C1` en el compromiso final; como antes,
no se afirma una máscara de CC definido para silicio sin contraste físico.

La regla se deriva de E8087 1.3 (10.024 observaciones archivadas),
no de una FPU posterior ni del redondeo IEEE de la división ordinaria.
Pasan 5.900 entradas independientes, incluidos cortes de rejilla,
vecinos, formatos de ambos extremos y todas las RC. Otras 256 recetas
sembradas cruzan C1, PM e IEM, incluidas 128 con P desenmascarada.
Todos los resultados, banderas y pop coinciden. El divisor PC64 de RTL
con truncado provee todo el prefijo y distingue residuo por los bits
inferiores o P de la división. El resultado se registra antes de las
cinco escrituras de ST(1); los acuses y estados de bus no cambian.

- 16.181 vectores RTL cada uno con C1 activo/inactivo (4.871.097
  comprobaciones por perfil). FNINIT aborta antes de retirar el pop.
- 2.392 cocientes exactos siguen pasando con la nueva opción apagada.
  El testigo inexacto inicial falla con el perfil antiguo.
- 1.280 escenarios de pines, ocho perfiles 8086/8088 y 8/10 MHz externos,
  88.960 ciclos de bus y 1.280 devoluciones RQ/GT en T4+1. Ningún FPATAN
  de registro adquiere el bus (solo la restauración de contexto).
- 139 recetas físicas R3 de C1 repetidas en RTL, 21.285 vectores de
  aritmética ordinaria y 71 lint estrictos más la opción activa correctos.
- Fit aislado MiSTer a 48 MHz de servicio: 17.480 ALM, 9.658 registros,
  2 M10K; slow setup +1,281 ns, hold +0,251 ns. No es tiempo nativo.

No se ha modificado el RBF R3 cualificado en la placa ni se ha desplegado
un candidato nuevo. El paquete DOS PCS86 7C727934DB7EA379 ya contiene
168 recetas de esta guarda en TBI00, ATU00 y APC00; todas coinciden en
E8087, incluidas las 40 con PM=0. No se requiere otro paquete original.
El contraste de silicio y calendario sigue pendiente.

La primera investigación PC24 entre diferencias 31–63 halla que en
34–63 la pérdida de un bit de Q para **Q>floor(4*2^26/3)** explica
los residuos del barrido. Se conserva como hipótesis separada de software
hasta el holdout, que posteriormente pasó junto al secuenciador y los
pines en una [opción distinta](fpatan-pc24-middle.md). Las rotaciones
mayores y otros dominios siguen abiertos.

[Recibo](../evidence/fpatan-reduced-short-20261204.json).
