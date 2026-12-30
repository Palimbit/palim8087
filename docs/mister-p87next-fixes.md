# Correcciones de P87NEXT en PC1512/MiSTer, 2026-12-03

La captura física procede del candidato PC1512
`10dcb265a1aa82a76f5186e94e2dd15ed7e4058a`, con el pin del 8087
`d57eebe62e6391ac0093a358c88bc97e3727bf8c`, RBF SHA-256
`704bda540d0481c7907b4ae67d76cd6cf6b52dbfaf87ccf84c72089ff6b747a1`.
P87NEXT recogió las 308 filas; 302 coincidieron en los campos
comparados con E8087 1.3, 4 con el perfil documentado de constantes
y 2 mostraron dominios no implementados. Pasaron 173/173 controles
matemáticos independientes. No se han modificado los bytes de la captura
ni la versión instalada.

## Caso 3284 — FADD con desnormal temporal canónico

La prueba hizo D8 C1 con CW=03FF, ST(0)=`3FFF8000000000000000`
y ST(1)=`00000000000000000001`. La versión instalada conserva la
palabra y el TOP pero no señala D/P. E8087 1.3 devuelve la misma palabra
con SW=3022h.

Para la suma/resta se admite ahora un operando normal con exponente
sesgado 70..32765 y un desnormal temporal canónico (exponente cero,
bit entero cero, fracción no nula). El desnormal tiene el mismo valor
que el unnormal con exponente sesgado uno. La diferencia de magnitudes
supera los 67 bits de alineación; el campo sticky representa la
contribución descartada. El exponente efectivo se prepara sin un sumador
adicional. El redondeo de destino utiliza PC24/53/64 y los cuatro RC.
D se acumula con P solo en la ruta admitida; D sin máscara sigue
deteniendo la instrucción antes de modificar el destino o hacer pop.
P sin máscara mantiene el comportamiento posterior a la escritura.
Se conservan las exclusiones para pseudo-denormales, productos,
divisiones, exponentes adyacentes a los límites y otros dominios.

Intel 1981, S-18/S-19 y S-80/S-81, describe las excepciones antes/después
y la respuesta enmascarada equivalente. S-43 indica una penalización
original de 33 relojes para D enmascarada. El servicio RTL de esta fase
no reproduce un calendario por instrucción y esa penalización no se
da por implementada. [Manual original de Intel, agosto de 1981](https://manuals.plus/m/4f47d7ff57d4906deb323c86d1672e0670c9e45e7570680c5282bcc4fba27c90),
transcripción HTML, sin nueva lectura visual del original.

## Caso 3118 — FPATAN PC64

D9 F3, CW=03FF, X=`40008000000000000000` e
Y=`3FE18000000000000000`. La etiqueta del diagnóstico denomina la
entrada Y como 2^-30; el cociente Y/X es 2^-31. En el RBF anterior
los operandos y TOP permanecen intactos; E8087 da
`3FDFFFFFFFFFFFFFFFFF`, TOP=7, tag válido y P.

La opción existente EXPERIMENTAL_FPATAN_TINY admite ahora los pares
de significandos normales positivos iguales y diferencia de exponentes
d=26..33. Para z=2^-d, se certifica el redondeo de arctan(z) con cotas
racionales z−z³/3 y z−z³/3+z⁵/5. En d=26..31 la palabra corresponde
a `2^64−floor(2^(64−2d)/3)` en el exponente inmediatamente inferior.
En d=32..33 el resultado es el propio cociente exacto. No se asume
que el cociente directo resuelve los pares de significandos desiguales.
La división, la escritura de cinco palabras, el pop y P siguen
la ruta existente. La opción permanece deshabilitada de forma
predeterminada. PC53 no se cambia.

## Resultados reproducibles

| Nivel | Resultado |
| --- | --- |
| E8087 1.3 en VM 8086 acotada | 601/601 sumas/restas, 257/257 FPATAN |
| Motor aritmético | 1.452 vectores focalizados |
| Secuenciador de suma/resta | 9.723 secuencias, incluye D/P sin máscara y pop |
| FPATAN | 267 vectores, 194 controles con opción desactivada |
| Sensibilidad al RTL previo | Tres controles negativos fallan exactamente en el vector inicial |
| Aritmética ordinaria | 21.285 vectores, 3.471.099 comprobaciones |
| Memoria | 3.468 casos, 18 fallos de lectura y 22 cancelaciones FNINIT comprobados |
| Repetición FPATAN histórica | 38.510 casos; 38.502 expectativas conservadas y 8 admisiones diádicas justificadas |
| Pines | 712 escenarios, 49.480 ciclos, ocho perfiles 8086/8088 a 8/10 MHz externos |
| RQ/GT | 712/712 retornos un reloj externo después de T4 |

Se preservan READY, cabecera completa de FRSTOR, acuse del último byte
de memoria y metadatos posteriores al resultado. El banco estricto de
Verilator pasa 63/71 módulos. Los ocho restantes producen únicamente
dos advertencias VARHIDDEN por nombres locales del productor de
logaritmos que ya estaban presentes en la base: se reprodujeron las
ocho sobre esa base sin cambios en el conjunto de avisos. No se
alteró ni se silenció la comprobación.

Quartus 21.1, 5CSEBA6U23I7, 8087 aislado con las opciones
experimentales activas y servicio de 48 MHz: 17.309 ALM, 9.650 registros,
dos M10K, slow setup +1,240 ns y hold +0,257 ns; fast setup +11,963 ns
y hold +0,120 ns. Son 109 ALM más que el último perfil documentado
de 48 MHz. Es ajuste con puertos virtuales, no una nueva compilación
completa del PC1512 ni una medida del reloj o tiempos originales.

## Códigos de condición y siguiente fase

Las 30 diferencias de CC de la captura previa son exclusivamente C1=0
en el candidato frente a C1=1 en E8087; C0/C2/C3 no difieren.
Se distribuyen entre conversiones enteras (6), aritmética (7),
FRNDINT (6), FYL2XP1 (1), excepciones (2) y mediciones FDIV/FRNDINT (8).
La hipótesis del incremento de magnitud debe contrastarse por instrucción,
estado anterior, RC, PC y excepción. No se propaga aún globalmente el
indicador de redondeo, ni se cambia la máscara de CC definida sin
evidencia suficiente. Esta fase corrige los dos resultados funcionales
y deja C1 y tiempos explícitamente pendientes.

La repetición del mismo P87NEXT en un nuevo RBF es la comprobación
física apropiada. Posteriormente se completó el ajuste del PC1512 con
el componente bce8b90 y se instaló R2 en la MiSTer con un disquete
P87NEXT-R2.IMG limpio y los mismos 308 casos. El recibo de integración
está fijado en PC1512-dev, rama research/mister-8087-p87next-20261203,
commit c5fb4cc8a344987658ec0143f37d213fb1c98b2a. La nueva ejecución R2 se ha recuperado: 308 filas válidas, 304
coincidencias E8087 y cuatro constantes del perfil seleccionado.
Solo cambian 3118 y 3284, ahora con SW3820h y SW3022h.
Las otras 306 filas conservan sus campos, y 175/175 controles racionales
pasan. Las mismas 30 diferencias C1 se mantienen. Recibo físico
en PC1512-dev, rama research/mister-8087-p87next-20261203,
commit 58e8141d64a3e25b1d9b0ee5df8ae4063aa20b2c.
No se cualifica la fidelidad completa ni el calendario original.

El [contraste preliminar de C1](p87next-c1.md) posterior a la corrección
confirma la hipótesis del incremento en 1.088 casos de E8087 1.3
enmascarados. No modifica la revisión RTL que se integra.

## Evidencia y reproducción

[Recibo con los hashes, el perfil, los casos y los resultados](../evidence/mister-p87next-fixes-20261203.json).
Herramientas propias: `check_mister_p87next.py`,
`probe_mister_p87next.py`, `check_p87next_memory.py` y
`replay_fpatan_p87next_prior.py`. Hay que usar directorios de salida nuevos; ejecutar los comprobadores con `--help` para sus argumentos. El contraste E8087
utiliza únicamente los objetos 1.3 locales escaneados y fijados por
SHA-256. No se incorpora código de Intel ni se confunde el runtime
con observaciones del silicio.
