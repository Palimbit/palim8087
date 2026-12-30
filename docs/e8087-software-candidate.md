# FPTAN: aislamiento de constantes y candidato numerico software

Esta fase separa las constantes angulares de las transferencias de la
reconstruccion. Se mantienen fijos sus controles experimentales y se ajustan
solo constantes generadas matematicamente. No se leen ROM o instrucciones
Intel para obtenerlas. **No es una candidata completa del coprocesador ni
identifica los controles de un 8087 fisico.** La ISA y el RTL no cambian.

## Pruebas aisladas

Se generan entradas por encima de atan(2^-i), i=1..15, con residuo pequeno.
Antes de ejecutar E8087 se comprueba que cada candidato matematico produce
exactamente un giro. Se perturba la constante floor67 en -8..8 unidades,
manteniendo la comparacion inclusiva, semilla inferior, alineaciones truncadas,
copia X de 64 bits y campos Y de 67 bits del modelo anterior.

La campana se divide en 240 entradas de calibracion, 240 de validacion de
un giro y 256 mixtas nuevas. El plan entero se guarda antes de ejecutar;
el conjunto de candidatos y su representante se guardan **antes** de obtener
las respuestas de validacion. Los originales 1.3, hashes, analisis de
seguridad y entorno entero de Unicorn son los del banco ya documentado.

Las quince constantes admiten candidatos que coinciden en sus dieciseis
casos de calibracion y dieciseis nuevos. Ninguna queda identificada de
manera unica: sus conjuntos contienen entre tres y ocho alternativas.
Elegir el candidato mas proximo a nearest67 es solo una regla reproducible,
no la identificacion de palabras ROM.

El representante asi elegido coincide en 2439/2480 pares anteriores, frente
a los 2333/2480 del perfil anterior. Resuelve sus 147 desacuerdos, pero
introduce otros 41 en entradas antes coincidentes. Coincide tambien en
254/256 casos mixtos nuevos. No se oculta esa sustitucion de errores.

Recibo: `evidence/e8087-constant-isolation.json`. La extraccion de la funcion
comun de reconstruccion mantiene identicas las predicciones anteriores de
1952 entradas retenidas y 528 de seguimiento. El instrumento comprueba
esta regresion antes de consultar respuestas nuevas. La reproduccion sin
ejecutar los originales devuelve la misma calibracion y resultados.

## Ajuste global posterior

Las respuestas mixtas anteriores pasan entonces a ser **datos de ajuste**,
sin seguir denominandolas validacion independiente de este nuevo candidato.
Se exploran cambios globales entre los alias admitidos; no hay correcciones
por entrada ni una lista de excepciones numericas.

Una sola mejora de coordenada resuelve los 190 contraejemplos iniciales de
trabajo y coincide despues en las 2736 entradas mixtas disponibles. Cambia
una unidad en el coeficiente i=1, asociado a atan(1/2), respecto al
representante anterior. Los desplazamientos finales respecto a floor67 son:

```text
indice:  0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15
offset:  0 1 0 0 0 1 0 0 1 1  1  1  1  1  1  1
```

El indice 0 conserva su generacion matematica; no se calibra como los otros
quince. Las semillas pequenas reutilizan el perfil de salida ya contrastado:
X=C-Q-1 e Y truncada en k=17..63; X=1,Y=entrada en k=64..82. +0 tiene la
salida previamente observada X=1,Y=0. No se amplian los dominios a negativos,
denormales, otros especiales o exponentes fuera de -82..-1.

`verification/fptan_software_candidate_reference.py` conserva esta hipotesis
congelada. La busqueda es local y acotada, no exhaustiva. Su exito ajustando
respuestas software no autentica constantes o nanocontroles originales.

## Validacion posterior al ajuste

Se comprueban primero los 3888 pares numericos anteriores y se congelan
fuentes, candidato y un plan adicional antes de obtener sus respuestas.
El plan nuevo, sin angulos anteriores, contiene:

| Cohorte | Casos |
| --- | ---: |
| Aleatorios, 64 por exponente | 1024 |
| Vecinos de fronteras angulares | 426 |
| Semillas pequenas nuevas | 528 |
| PC/RC adicionales en ocho angulos nuevos | 88 |

Los angulos de las rejillas comparten su entrada con un caso nuevo CW=03FF;
los 2066 pares angulo/CW son distintos. Las otras palabras de control son
las once combinaciones restantes de PC=0/2/3 y RC=0..3 con base 00FF.
Las cohortes principales usan CW=03FF. Son excepciones enmascaradas.

Los 2066 pares nuevos coinciden exactamente en X/Y, sin desacuerdos: 1024
aleatorios, 426 de frontera, 528 pequenos y 88 PC/RC adicionales. Los
3888 pares anteriores tambien coinciden. No se usa tolerancia numerica.
El instrumento pasa 4165 comprobaciones de integridad, dominio y protocolo.

El recibo final es `evidence/e8087-software-candidate.json`; distingue la
integridad del instrumento, las coincidencias de pares y los desacuerdos
del modelo. Sus booleanos nativos, ROM, excepciones y habilitacion ISA se
mantienen falsos aunque coincidan todos los valores numericos. Los estados
se conservan, pero este candidato **predice solo X/Y**, no los flags.

## Reproduccion

Desde el repositorio, eligiendo salidas nuevas bajo build:

```text
python tools/isolate_e8087_constants.py --observations evidence/e8087-constant-isolation.json --output build/isolation-offline-repeat
python tools/search_e8087_constant_aliases.py --isolation evidence/e8087-constant-isolation.json --output build/alias-repeat.json
python tools/check_e8087_software_candidate.py --isolation evidence/e8087-constant-isolation.json --search evidence/e8087-constant-alias-search.json --output build/software-candidate-repeat
```

Los dos primeros son offline. El ultimo ejecuta los originales privados
fijados y escaneados; requiere la dependencia local Unicorn 2.1.4. Para
repetir tambien la captura aislada se sustituye --observations por --capture.
Fuentes, motor, imagen enlazada, entradas y planes se fijan por SHA-256.
No se redistribuyen los objetos o la imagen; no se mide tiempo del 8087.

El [traslado posterior a RTL experimental](fptan-software-profile-rtl.md) ya
coincide en los 5954 pares registrados. Quedan las excepciones, dominios y
la integracion ISA hasta cerrar sus requisitos. Sigue pendiente contrastar
el comportamiento con el chip fisico. P87ALL no cambia.
