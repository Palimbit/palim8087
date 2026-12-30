# F2XM1: PC/RC de los residuos y cota sin fijar la semilla

Las21 discrepancias PC3/RC0 permanecen abiertas. Esta fase contrasta los
residuos externos de los28 argumentos estudiados antes, sin atribuir a esas
llamadas el estado interno del chip ni cambiar RTL.

## Captura y perfiles anteriores

Se congela un plan de336 peticiones:28 residuos por PC0/2/3 y cuatro RC.
Los112 resultados PC3 repiten sin cambios la captura emparejada anterior.
Las224 combinaciones PC0/2 difieren de PC3 con el mismo RC. No son336
argumentos independientes ni nuevas observaciones fisicas.

| Dominio externo | Residuos | Variacion RC por PC | Resultados PC2 sin bit entero, con exponente no cero |
| --- | ---: | --- | ---: |
| Ordinario | 22 | Ninguno de los22, en cada PC | 88/88 observaciones |
| Diminuto | 6 | Los seis, en cada PC | 0/24 observaciones |

Las72 respuestas diminutas coinciden con el perfil previo PC/RC inalterado.
Las88 ordinarias PC3 coinciden con la semilla corta anterior. No se ajustan
coeficientes o anchuras usando estas capturas. Las representaciones PC2 se
registran como datos del software, sin convertirlas en requisitos del8087.

Los28 argumentos originales no variaban con RC, mientras sus seis residuos
diminutos si lo hacen. Esto no prueba por si solo que el estado interno sea
distinto: una pequena diferencia de semilla puede desaparecer al redondear
un resultado mayor. La equivalencia externa/interna sigue sin demostrarse.

## Una cota independiente de cualquier valor positivo de semilla

Se estudia exclusivamente la familia propia de reconstruccion:

`y' = (1 + 2^-i)*y + 2^-i`, con semilla inicial `y >= 0`.

Para cualquier redondeo positivo correcto a p>=24 bits, el resultado es al
menos gamma veces el valor exacto, con `gamma=1-2^-23`. Se admite un redondeo
despues de cada actualizacion compuesta de factor y otro al final, cualquiera
de los modos habituales y precision variable >=24. No se incluyen recortes
intermedios adicionales, cancelaciones u otra aritmetica. El cuantizador es
normalizado y sin limites de exponente; no cubre underflow/overflow.

Si P es el producto de los factores `(1+2^-i)` y se usan k factores, entonces
el resultado final no puede ser menor que:

`gamma^(k+1) * (P-1)`.

La induccion usa que cada termino agregado es positivo. Tras j pasos, el
estado es al menos `gamma^j*(P_j-1)`; el paso siguiente conserva esa desigualdad
porque gamma<=1. El ultimo redondeo aporta otro gamma. La formula cubre
cualquier orden de los factores. Tambien vale para N/D, D positivo, con
reescalados comunes exactos arbitrarios: el cociente y la cota relativa se
conservan. No se presupone el D corto o la celda de una semilla externa.

| PC de la observacion original RC0 | Resultados normales por debajo de la cota | Resultados originales no normales, separados |
| --- | ---: | ---: |
| 0 | 0 | 0 |
| 2 | 10 | 2 |
| 3 | 0 | 0 |

Ejemplo:3FF1B8A8C9D8BE9AE98F tiene factores15 y16 bajo el reductor propio.
Su contribucion exacta desde cero es `(1+2^-15)*(1+2^-16)-1`. Incluso tras
aplicar los tres factores gamma de la cota, excede el valor software PC2
3FF08FFFFFFFFFFFFFFF. Ninguna semilla no negativa puede arreglar ese caso
manteniendo esta familia. El recibo conserva todos los limites racionales.

Esto excluye explicar esos diez datos PC2 solo cambiando la semilla dentro
de la familia descrita. No demuestra que el8087 cambie los factores con PC:
pueden intervenir otra reduccion, escala, operaciones, perdidas intermedias
o particularidades de E8087. Los ceros de la tabla no validan los otros PC.
Las21 discrepancias PC3/RC0 siguen siendo un problema independiente.

## Verificacion y continuidad

La herramienta tools/check_f2xm1_residual_controls.py ejecuta5376 recorridos
con semillas no negativas, tres ordenes, cuatro precisiones y cuatro modos,
floor/nearest/ceil/odd (chop positivo coincide con floor), variando las escalas
comunes N/D. Contrasta21120 desigualdades locales y5376
finales. Los ejemplos verifican la implementacion; la derivacion sustenta la
extension a todas las semillas no negativas y ordenes.

tools/probe_f2xm1_residual_controls.py permanece congelado despues de capturar;
el plan y resultado originales quedan en build/. Los recibos publicos son
evidence/f2xm1-residual-controls.json y f2xm1-residual-control-analysis.json.
Se verifican sus fuentes LF, entradas, plan y los perfiles anteriores.
No se consulta ni adapta aritmetica privada: se usa el cargador protegido
anterior y E8087 1.3 bajo ejecucion entera, sin x87 del anfitrion.

Los672 casos de originales/residuos por PC/RC ya estan en la campana DOS
CFB3D7025E502433. Sus seis archivos actuales conservan los hashes; no hay
nueva entrega, solicitud de hardware, fuentes externas, limpieza o sintesis.
Tampoco se modifican RTL/ISA, tiempos o recibos historicos.

Siguiente foco: estado de reduccion y escala sensible a PC, distinguiendo
las anomalias del software de controles originales suficientes. No se adopta
un algoritmo para imitar PC2 ni se elige un cambio para ocultar los21 fallos.
