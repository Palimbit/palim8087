# Controles originales y escala de salida de FPTAN

La escala de salida tiene ahora un contrato de campos respaldado por la
lectura de fuentes, probado en RTL y etiquetado como **inferencia**. Los
controles originales de redondeo de los productores siguen sin descifrado
suficiente. No se elige un perfil por ser preciso matematicamente ni se
habilita FPTAN numerico en el secuenciador.

## Que permiten afirmar las fuentes

La [patente Intel US4338675A, apartado de redondeo](https://patents.google.com/patent/US4338675A/en)
separa generar fraccion/GRS de decidir el incremento. Explica RC en general;
no situa esa decision en cada transferencia de FPTAN.

La [nota de controles de Granite, revision fijada](https://github.com/a-mcego/granite/blob/745f0a9c6d4fdfc1b5d6c41b6ae0d2a98a4be03d/tools/8087mc/bin/8087.md)
declara aun incompletas las operaciones relacionadas con redondeo. Se comprobo
por la API de GitHub que esa sigue siendo la ultima revision de ese documento:
commit del 12 de agosto de 2026. La etiqueta roundmode no identifica por si
sola uno de nuestros cuatro RC uniformes. No se lee ni importa codigo GPL
del decodificador; se reconsulta la documentacion ya expuesta, sin ROM nueva.

El [analisis de FPTAN de Shirriff](https://www.righto.com/2026/09/8087-tangent-cordic.html)
permite seguir las asignaciones finales de exponentes y copias de campos.
Su tabla de valores internos y las asignaciones de salida deben interpretarse
en escalas distintas. La consulta del analisis de suma/resta aporta contexto
de normalizacion, sin convertir la ausencia de una llamada mostrada a ajuste
de precision en prueba de que FPTAN ignore PC/RC.

Se mantienen autoria, revision, exposicion y limites en sources.json y en el
registro estructurado fptan-control-evidence.json. No se conserva ni traduce
una secuencia de palabras de ROM; el codigo nuevo implementa un contrato de
empaquetado numerico de campos, con esqueleto propio GPL-3.0-or-later.

## Derivacion de la escala

Sea e el exponente de entrada, k=-e-1 el primer indice de la reduccion y f el
evento de que ese primer angulo se utilice. Para las entradas de nuestro
frontend, si hay decisiones, sea j el menor indice usado. Se obtiene:

    -j = e + f

Si se usa el primer angulo, j=k. Si no se usa y queda otra etapa, el siguiente
angulo atan(2^e) es menor que la entrada normal, que es al menos 2^e, por lo
que esa etapa se toma y j=k+1. Si k=15 y no se toma, la mascara es cero y el
caso del frontend tiene e=-16. Esto es una derivacion del algoritmo y constantes
matematicas actuales; no una comprobacion de todas las palabras de la ROM real.

En la escala interna descrita, X tiene ancla 1 y Y llega a ancla 1-j. Al
guardar, X recibe exponente 0; si necesita una izquierda de normalizacion,
el exponente -1 compensa esa izquierda. Y recibe e+f=-j; el posible overflow
agrega una derecha y un incremento compensatorios. Asi ambas coordenadas
externas tienen la mitad de la escala interna, antes de considerar los bits
perdidos por la copia. El cociente no revela ese factor comun.

La tabla trabajada usa 0.95, fuera del dominio documentado. Sus valores
internos rotulados como finales no se usan como vectores dorados. La relacion
de escala anterior es coherente con las asignaciones mostradas, pero todavia
necesita contrastarse sobre los bytes de ambas coordenadas del chip.

## Empaquetador de campos y camino experimental

`experimental/palim8087_tangent_finalize` recibe fraccion X64, palabra Y68,
exponente original y el evento del primer angulo. No tiene entrada RC ni realiza
otro redondeo IEEE: copia los campos que recibe. Eso no afirma que el productor
no haya redondeado ya. Normaliza X una posicion si procede; Y usa sus 64 bits
superiores utiles, con el ajuste de overflow indicado. Rechaza marcos fuera
de su contrato positivo normal y exponentes fuera de rango; no implementa
excepciones arquitectonicas o instrucciones fuera del dominio.

`experimental/palim8087_tangent_copy_exit` conecta ese finalizador al frontend
y al reconstruidor experimental. Los modos de almacenamiento X siguen siendo
hipotesis explicitas. Se conserva el top anterior tangent64, para comparar
las familias sin reescribir evidencia historica ni hacer pasar una por original.

El certificado comprueba 7808 marcos de frontend, 1952 por hipotesis X. En
cada una hay 85 eventos de primer angulo tomado. La ancla Y del modelo coincide
con e+f y la escala X es constante en esos marcos. Se verifican los extremos
de cola posibles de Y y la perdida inferior a un ulp de copia; no se transforma
esto en una prueba universal de silicio.

| Hipotesis del productor X + copia final Y | Maximo error del cociente observado, unidades 2^-64, redondeado hacia arriba | Pasa el punto de control 3*2^-64 en estos vectores |
| --- | --- | --- |
| nearest/even | 2.621227 | Si |
| menos infinito | 2.209580 | Si |
| mas infinito | 3.786537 | No |
| hacia cero | 2.209580 | Si |

El tercer resultado descarta esta combinacion concreta para el punto de control
del proyecto. No demuestra que el 8087 no use redondeo hacia arriba: las
operaciones internas, la propagacion GRS y las constantes aun no estan
cualificadas. Pasar la cota tampoco acredita los bits o controles originales.
Las pruebas RTL aprueban su contrato, incluido el perfil cuyo error matematico
excede la cota; no se oculta esa diferencia entre fidelidad de implementacion
del modelo y aptitud numerica como candidato.

La regresion final pasa 5495088 comprobaciones RTL: 9454 marcos individuales
y 8572 angulo/perfil del camino integrado. Detecta 16 fallos deliberados.
Una prueba adicional altera ambos exponentes para duplicar X e Y: conserva
exactamente el cociente, pero falla la comparacion de coordenadas en el vector
422. Se registran 17 mutaciones detectadas en total, sin volver a sumar los
tests preliminares. Verilator estricto de todos los casos tambien pasa.

## Contraste fisico preparado, sin repetir la campana

El nuevo plan conserva doce predicciones etiquetadas: cuatro perfiles uniformes
anteriores, cuatro con copia final y cuatro controles negativos de escala doble.
Estos ultimos tienen el mismo cociente y prueban por que hay que capturar X/Y.
Son predicciones del proyecto, no respuestas esperadas acreditadas del chip.

Entre 110 casos ya preparados, de 52 angulos, uno distingue los 59 pares de
predicciones distinguibles de este conjunto: angulo `3FF6FFFFAAAADDDDB94B`,
TRN02, ID `31EA`, CRC16 `D6F0`, CW `03FF`. Persisten equivalencias, como menos
infinito/hacia cero en numeros positivos. El plan no asume correspondencia
entre RC de las hipotesis y CW. Una coincidencia puntual no es cualificacion
general; una discrepancia puede proceder de mas partes que el redondeo.

No se modifica P87ALL ni la entrega al PCS86. Faltan el estado real de GRS
producido por cuadrado/sumas/restas/desplazamientos, significado de roundmode,
carry, momento del incremento y dependencia PC/RC. Ese es el trabajo que
separa el contrato de escala de activar FPTAN fiel en la ISA. Los caminos
pequenos, especiales, excepciones y tiempos originales continuan pendientes.

## Comprobacion posterior del cuadrado y de PC/RC

La consulta posterior del listado publicado, a la revision y hash fijados en
sources.json, acota el cuadrado J15 a 13 operaciones decodificadas. En esa
ventana no hay otra llamada ni salto externo. La ventana principal de FPTAN
solo llama explicitamente a J15, no al ajuste de precision J11. Se conserva
unicamente un resumen de aristas y selectores en
`evidence/fptan-square-controls.json`; no palabras de ROM ni una traduccion
del microprograma. El analizador propio `tools/audit_fptan_control_flow.py`
verifica primero los bytes publicados en RAM y reproduce ese resumen.

**Esto no demuestra independencia de PC/RC.** Quedan sin cualificar cuatro
controles del productor del cuadrado, su condicion de entrada y el estado
de redondeo transportado. El analisis es de ventanas, no una prueba completa
de alcanzabilidad de salidas compartidas o de la nanomaquina.

Ademas, no se deben mezclar numeros de condiciones de distintas anotaciones.
El [analisis de ajuste de precision](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html)
identifica un retorno dependiente del incremento; el listado fijado muestra
alli el selector 0x1d, mientras la
[tabla anterior, declarada provisional](https://www.righto.com/2025/12/8087-microcode-conditions.html)
rotula round-up/down como 0x2d. Se registra la discrepancia, sin elegir una
equivalencia. Tampoco se adopta la etiqueta provisional de 0x25 para decidir
la rama inicial del cuadrado.

Las paginas 102 y 109 de
[Palmer y Morse, The 8087 Primer, capitulo 6](https://ethw.org/w/images/d/d2/Palmer_Morse_Elementary_Functions_Chapter.pdf)
se inspeccionaron visualmente: respaldan las dos coordenadas y el algoritmo
reducido, pero no resuelven esos controles. Las paginas consultadas no son
un oraculo de bits ni justifican imponer redondeo correcto a una aproximacion.

El [manual Intel de la Support Library, 121725-001, transcripcion de 1981](https://studylib.net/doc/25764014/121725-001-8087-support-library-reference-aug81),
2-1 y 4-6, distingue el emulador E8087 de CEL87. Esta ultima biblioteca elige
sus propios controles durante TAN; su interfaz no determina el PC/RC de la
instruccion FPTAN. La afirmacion del fabricante sobre el emulador queda como
pista documental: no se ha adquirido, ejecutado ni contrastado ese software.

## Analisis de la campana ya preparada

`tools/analyze_fptan_cw.py` trabaja sin modelos numericos ni predicciones del
chip. El manifiesto retenido ofrece 156 casos elegibles, 69 grupos de entrada,
seis matrices completas de tres PC por cuatro RC, 72 comparaciones de PC y
146 de RC: **218 pares que cambian un solo campo de control**. Incluye entradas
pequenas que nuestro frontend experimental aun no admite. Se excluyen PC
reservado, tiempos, entradas fuera del dominio normal positivo, otras
instrucciones y cambios simultaneos de ambos campos.

El plan en `evidence/fptan-cw-observation-plan.json` contiene identificadores y
CRC de los casos existentes. Al llegar la captura se usa, desde el repositorio:

```powershell
python tools/analyze_fptan_cw.py --manifest <downloads>/palim8087-pruebas-PCS86-20261029/manifest.json --collection <P87RUN> --origin "PCS86, 8087 sin identificar" --output build/fptan-cw-observado.json
```

Primero se valida la integridad de la coleccion con el lector existente. Se
comparan los bytes X/Y, seis flags de excepcion y etiquetas de los resultados;
se ignoran condiciones indefinidas y punteros diferentes entre casos. Timeout,
recuperacion fallida, TOP inesperado, resultado ausente, PC/RC no aplicado o
capturas incoherentes impiden atribuir una diferencia al control. Si las
repeticiones con el mismo CW discrepan, esa celda tampoco sirve para atribuir
dependencia de PC/RC. Coincidir en estos casos no prueba independencia universal.

La verificacion sintetica pasa 19 controles del analizador, incluida la ruta
CSV completa y un cambio de escala comun en X/Y que conserva el cociente.
Es una prueba de la herramienta, **no del 8087 ni de su RTL**. No hay capturas
fisicas nuevas; no se cambia P87ALL, su entrega ni el secuenciador numerico.

La [investigacion posterior del cuadrado y GRS](square-grs-investigation.md)
ya demuestra una recurrencia entera que conserva G/R/S incluso con parciales
negativos de Booth y separa la correccion terminal del incremento de redondeo.
Su contraste de 87423 productos no acredita los controles de la nanomaquina.
La consulta ampliada a FMUL confirma diferencias de realimentacion y la
llamada a J11 que no aparece en SQUARE; las ramas cortas solo tienen por ahora
una identidad numerica condicional, sin predicado original seleccionado.

## Contraste software posterior

Las consultas anteriores se conservan con su alcance temporal. El
[banco E8087](e8087-reference-runner.md) ya ejecuta la pareja 1.3 en privado.
El [contraste de reconstruccion](e8087-reconstruction-comparison.md)
registra 66 hipotesis, 792 entradas nuevas y 147 desacuerdos conservados.
Las salidas pequenas distinguen truncado de RNE en 47 casos retenidos.
Esto no identifica por si solo campos carry/GRS o el perfil del chip, y
no habilita FPTAN numerico en la ISA.

El [aislamiento de constantes posterior](e8087-software-candidate.md)
produce un perfil numerico concordante con 3888 pares anteriores y 2066
nuevos de E8087. La coincidencia software no identifica los campos internos
originales. La ROM, las excepciones y los tiempos siguen sin cualificar.
