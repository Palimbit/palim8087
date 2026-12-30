# Analisis de las futuras capturas del PCS86

La [entrega acumulada FFD738B419D954D2](pcs86-transcendental-campaign.md)
contiene 48.481 filas. Conservar RUNxxxx entero, incluidos los TXT y
SUITE.ID. El análisis de aritmética y el de F2XM1 usan la misma captura.

## Análisis de F2XM1

Se revisan 2.377 registros. F2S, F2V y F2W comprueban el C1 sembrado
mediante FLDENV y recogen el C1 posterior en los cuatro modos.
F2V conserva los vecinos de PC64 y F2W los de PC24 y PC53. F2D, F2E y F2R comparan palabras, P y C1
del divisor o el ajuste intermedio. F2Q observa la comparación
del resultado promovido y F2T conserva las muestras brutas de PIT.
F2C, F2U, F2N y F2P aportan sus registros numéricos previos. El analizador verifica la
integridad del paquete y extrae el CW, las banderas y la etiqueta
de la instantánea previa a limpiar excepciones. El payload y el
TOP guardados se leen también de FNSAVE. Los casos PC53 generales
se comparan con la palabra diagnóstica de E8087 y con un intervalo
matemático redondeado una sola vez a 53 bits. Para U enmascarada el
analizador informa de la palabra, banderas y etiquetas bajo el formato
subnormal de 64 bits de Intel S-32, la hipótesis E8087 con PC aplicado
y los perfiles experimentales acotados de PC64 y truncamiento reducido donde corresponden. Se indican los
timeouts y las instantáneas sin escribir.

    python tools/analyze_f2xm1_campaign.py RUTA/RUN0001 --manifest RUTA/manifest.json --origin PCS86 --output RUTA/f2xm1-review.json

La revisión inicial del analizador pasa los 647 registros sintéticos, 459
casos construidos a partir de observaciones E8087 y cinco controles
de fallo. El resultado conserva el origen declarado y deja la
calificación física pendiente. [Recibo](../evidence/f2xm1-campaign-review-check.json).

La revisión actual repite los 647 registros sintéticos y ejecuta las
647 recetas F2C/F2U en E8087. En PC53 general, las 100 palabras coinciden
con el diagnóstico E8087 y 30 coinciden con el redondeo matemático a
53 bits. En U enmascarada, el modelo de la referencia software explica
los 72 casos y el perfil experimental acotado coincide en los 12 que
admite. La ampliación de truncamiento añade 12 comparaciones
coincidentes con E8087, seis en PC24 y seis en PC53. Se conserva
el historial de los casos DOS anteriores.
[Recibo de comparaciones](../evidence/f2xm1-masked-underflow-20261118.json).

F2N añade testigos que separan el redondeo directo, el corte intermedio
y el límite hacia el mínimo normal. F2P conserva los tres valores
de estado en orden. El primero observa C1 antes de que FXAM o FCOM
lo sustituyan o dejen otros códigos de condición. El analizador
también guarda las etiquetas y la palabra de 80 bits de FNSAVE.
La revisión con E8087 pasó las 288 recetas nuevas.
[Recibo de la batería DOS](../evidence/pcs86-nearest-dos-campaign.json).

## Análisis de aritmética y FPREM
No se necesita preparar otra vez la maquina para cada caso nuevo analizado.

El analizador tools/analyze_numeric_campaign.py valida primero toda la coleccion
con su manifiesto y clasifica 6.384 observaciones. Hay 3.072 RDN,
1.008 RMP, 1.536 UAD, 384 UMQ y 384 LGX. LGX contrasta el cero
con signo, el pop, las etiquetas y P de FYL2XP1. RDN, RMP y UAD
contrastan FPREM y suma/resta exacta;
los productos y dominios excluidos conservan solo invariantes de registros
ajenos/TOP/tags. Nunca convierte unsupported en un resultado supuesto del chip.

Ejemplo con el manifiesto histórico 30FB409E9289F8D1. Para el paquete vigente, usar el manifiesto de la entrega enlazada arriba.

    python tools/analyze_numeric_campaign.py RUTA/RUN0001 --manifest build/unnormal-dominant-suite-final/manifest.json --origin PCS86 --output build/pcs86-numeric-primera.json

El colector guarda env_le ANTES de FNSTENV/FNCLEX/FLDCW de recuperacion, mientras
save_le contiene los payloads DESPUES de limpiar flags y cargar CW por defecto.
Por eso los flags y el CW originales se leen de env_le y los datos de save_le.
El analizador comprueba ademas la limpieza separadamente; compara los CC solo
bajo su mascara conocida y conserva las diferencias de bits brutos sin darles
validez. Los bucles RMP ejecutan exactamente el CX registrado, aunque C2 ya se
hubiera limpiado; no se cambia LOOP por una terminacion condicional al analizar.

Timeout, recuperacion fallida y sentinelas sin escribir no se clasifican como
respuestas numericas. BUSY/IR, punteros originales y relojes no se califican con
este comparador. El origen PCS86 es una declaracion, no una certificacion;
hardware_origin_verified permanece false y numerical_pass permanece null.
Coincidir con un perfil inferido no certifica todo el8087.

Diez capturas literales independientes de la implementacion del analizador
cubren PC24/53, D previa, D+U, exponente envuelto, unnormal diminuto, bucle tras
C2=0 y CC desconocidos.38 comprobaciones y25 corrupciones validan separacion
pre/post limpieza, parser, registros ajenos y recetas. La coleccion sintetica
completa se usa como control negativo: el stub no se transforma en una captura
fisica ni en una aprobacion numerica.
