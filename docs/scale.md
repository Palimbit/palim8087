# FSCALE del 8087: dominio implementado

`D9 FD` toma ST1 como factor de escala y sustituye ST0 por ST0 multiplicado
por la potencia de dos correspondiente. Conserva TOP, ST1 y sus bits originales.
No trunca el registro ST1 al convertir una fraccion en factor entero.

El secuenciador comprueba primero las etiquetas: si ST0 o ST1 tiene etiqueta
cero, termina sin leer ni escribir RAM numerica y conserva los ocho payloads,
TOP, etiquetas, CW y flags. Se aplica incluso con etiquetas vacias, especiales
o inconsistentes en el otro operando. No agrega I, D ni P; actualiza IP/opcode
y conserva DP. Los valores de CC quedan intactos, con su cualificacion
invalidada porque FSCALE los deja indefinidos. El atajo procede del flujo
publicado de ingenieria inversa; la campana DOS ya contiene cuatro contextos
FRSTOR para contrastarlo. No es una observacion nueva del PCS86.

Intel agosto de 1981, S-34, limita el factor a **-32768 <= x < 32768**.
Los factores fraccionarios de magnitud al menos uno se truncan hacia cero.
Factores no nulos de magnitud menor que uno, o fuera de intervalo, tienen
resultado indefinido sin excepcion documentada. El laboratorio los declara
fuera de cobertura sin inventar I ni una instruccion ilegal de silicio.

La unidad original `palim8087_scale.sv` admite ST0 normal finito o cero verdadero
y ST1 normal finito en el dominio anterior, o cero verdadero de cualquier signo.
Si el resultado es normal, conserva exactamente los 64 bits del significando y
el signo de ST0 y modifica solo el exponente. El cero conserva su signo. PC y
RC no afectan estas transformaciones exactas.

Para O/U sin mascara se aplica la correccion de exponente de S-19/S-20: restar
o sumar 24576 y publicar el resultado corregido junto con O/U. En el
[extremo con entrada normal](scale-normal-extreme-20261214.md) se guarda la
palabra de 16 bits ajustada junto con el signo original por OR. La salida
conserva el significando y la etiqueta válida. E8087 1.3 no añade P por
este ajuste.

Las respuestas enmascaradas de rango ya usan la politica general de Intel
S-75/S-81 seleccionada por el proyecto. Overflow devuelve infinito para nearest
**y chop**; los modos dirigidos eligen infinito o el mayor normal de 64 bits
segun el signo. En modos dirigidos se senala P sin O; en nearest/chop, O y P.
El [subdesbordamiento gradual con entrada normal](scale-masked-normal-20261214.md)
redondea a PC24/53/64 según RC. El exponente queda en cero y la etiqueta
es especial cuando el significando es distinto de cero, incluso con J=1.
E8087 1.3 señala U en cercano o truncado y P si se pierden bits. La
excepción P sin máscara espera los acuses de escritura. PC, RC y
máscaras se capturan al aceptar FSCALE.

Los [NaN canonicos de FSCALE](nan-c2.md) ya admiten el dominio no denormal
acotado, con propagacion de la mayor magnitud e I previa si no hay mascara.
ZERO/EMPTY conservan prioridad; empates opuestos y fronteras D siguen fuera.

Los [infinitos documentados de FSCALE](scale-infinity.md) ya conservan el signo
con factor finito valido, producen I con factor infinito y ST0 no nulo, o
propagan el NaN canonico de la pareja. Se preservan las guardas cero/EMPTY.

La [ruta acotada con desnormal canónico](scale-denormal-finite-20261214.md)
cambia el exponente de ST(0) cuando D está enmascarada y el exponente de
trabajo queda dentro de rango. Si D está sin máscara, una pareja coherente
desnormal/normal conserva registros, etiquetas y TOP y señala D previa en
el dominio documentado. Los 1.200 casos admitidos coinciden con E8087 1.3.

La [salida de rango con D enmascarada](scale-denormal-range-20261214.md)
cubre U gradual en PC24/53/64, O enmascarada y los ajustes de exponente
de O/U sin máscara. La [palabra extrema de exponente](scale-exponent-word-20261214.md)
cubre también −32.768 a −24.577 con U sin máscara para ST(0) desnormal canónico.
Con ST(0) normal, la ruta extrema de U y O se contrasta por separado.

S-54 solo lista I/O/U para FSCALE, mientras S-75 describe P en overflow
dirigido. La politica implementada aplica la regla general, coherente con
las preguntas de precision ya preparadas; sigue siendo una seleccion documental
que necesita confirmar el chip. No es una nueva observacion del PCS86 ni una
traduccion de microcodigo. La referencia usa cuantizacion racional independiente.

Sin etiqueta cero, siguen fuera las entradas no normalizadas, desnormales fuera de la ruta acotada, pseudoceros, infinitos fuera del dominio anterior, NaN fuera del dominio anterior y etiquetas
vacias con pareja SPECIAL o inconsistentes fuera del subconjunto
[EMPTY admitido](scale-empty.md). La respuesta interna fuera de cobertura
no representa una instruccion ilegal del8087. En las parejas EMPTY/SPECIAL
excluidas se conservan payloads, TOP, tags, CW y flags; IP/opcode avanzan,
DP se conserva y CC queda sin calificar, conservando sus bits brutos.
Esta distincion entre datos y metadatos de seguimiento se comprueba en la
matriz nueva; no es una respuesta de silicio para esos casos excluidos.
Los atajos por etiqueta cero necesitan contraste fisico.

El [fallo EMPTY acotado](scale-empty.md) ya produce I/indefinido para
EMPTY/VALID y EMPTY/EMPTY, conservando ZERO primero y sin leer operandos.

En la ruta numerica ordinaria se capturan ambos operandos y las mascaras al comenzar. El secuenciador lee
ST0 y ST1 por la RAM serie, publica exclusivamente ST0 y completa una sola vez.
Consultas CU, cambios de RC durante el trabajo, pausas con respuesta de RAM
pendiente y contrapresion no pierden los datos. FNINIT cancela lecturas o
escrituras parciales sin completar despues una instruccion antigua. Estas
reglas internas no califican el protocolo ni los tiempos de una placa real.

El oraculo usa fracciones exactas y multiplicacion por potencias de dos,
independientemente del sumador de exponentes del RTL. Se prueban todos los
65.536 factores enteros de 16 bits y bordes de rango, signo, fracciones, ceros,
mascaras y clases fuera de cobertura: 77.856 entradas primitivas y 12.320
secuencias integradas. Se comprueban ambos registros y todas las etiquetas,
TOP circular, PC/RC, excepciones sin mascara, pausas, CU y cancelacion.
Reproducir con `tools/check_scale.py` y `tools/check_lint.py`.

La compactacion conserva los bits y los ciclos: siete etapas de desplazamiento
con sticky sustituyen 67 etapas unitarias. Para cada distancia, la red solo
desplaza y combina mediante OR: comprobar cero y los 67 vectores base para las
128 distancias cubre cualquier palabra de 67 bits (8704 comprobaciones).
No es un resultado de un demostrador formal. Otros 28672 contextos restaurados
recorren siete pares de etiquetas y todos los PC/RC/mascaras/IEM/IC; comprueban
los ocho payloads, metadata, pausas, consultas CU, respuesta retenida e INIT.

Son expectativas matematicas y de documentacion, no resultados del PCS86.
Los 32-38 relojes (tipico 35) de S-54 son solo un dato documental: el contador
del laboratorio mide trabajo del secuenciador, no relojes originales. No hay
nueva medida de area, fmax ni resultados en placa, ni candidata completa.

La [combinacion canonica desnormal/NaN](scale-denormal-nan.md) ya distingue
D previa, D enmascarada seguida de I y publicacion del NaN exacto. Su prioridad
se infiere de investigacion del chip original y conserva cualificacion fisica
pendiente; no amplifica el dominio general de desnormals o unnormal de FSCALE.
