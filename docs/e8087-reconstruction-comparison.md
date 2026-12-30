# FPTAN: contraste de semillas y reconstruccion con E8087

Estado de la fase del 30 de octubre. El [aislamiento posterior y candidato
software](e8087-software-candidate.md) conserva estos desacuerdos como
historia y los contrasta con otro perfil; no se reescriben los recibos previos.

La reconstruccion ya tiene un modelo de campos explicitos contrastado con
E8087 1.3. **Sigue siendo una hipotesis incompleta**: coincide en 1917 de
1952 casos retenidos y en 245 de 256 entradas aleatorias nuevas. Se conservan
todas las diferencias; no se habilita FPTAN numerico en la ISA ni se cambian
los controles o constantes del RTL.

El recibo completo es `evidence/e8087-reconstruction-comparison.json`. La
lista de trabajo separada, `evidence/e8087-reconstruction-gaps.json`, contiene
147 entradas distintas con diferencias de bits y sus trayectorias del
modelo. Esas trayectorias son **calculadas por nosotros**, no trazas internas
del programa Intel o del chip.

## Modelo propio y variantes

`verification/fptan_reconstruction_reference.py` reutiliza los intervalos
racionales propios para generar atan(2^-i), i=0..15. No se leen palabras
ROM, instrucciones Intel o algoritmos del binario para generar las constantes.
Se comparan 66 combinaciones delimitadas de precision/criterio de constantes,
igualdad en la reduccion, extremo de X inicial, desplazamientos con o sin
OR de cola, decremento, copias Y a 64 bits y redondeo final.
No es una busqueda exhaustiva de todos los controles posibles.

En el perfil fijado para las entradas nuevas:

- Las constantes matematicas se redondean al mas cercano a 66 bits y se
  colocan en el campo de 67 bits. Es una **eleccion experimental**, no la
  anchura identificada de la ROM original.
- La reduccion admite la igualdad. R queda en unidades 2^-82; s=floor(R/8).
- X inicial es C-floor(s^2/2^96)-1, C=3*2^62; Y inicial tiene campos 12*s
  y exponente de referencia -16.
- Los giros seleccionados se recorren de i=15 a 0. Ambos resultados usan
  los valores anteriores de X e Y, sin actualizacion secuencial de X hacia Y.
- Las alineaciones son desplazamientos enteros truncados, sin OR de cola.
  X se copia a su fraccion de 64 bits tras cada resta. Y conserva los campos
  de 67 bits, con ajuste del exponente al desbordar, hasta la copia final
  truncada a temporal de 64 bits. No se agrega un decremento en cada giro.

El modelo conserva decisiones, residuo, fraccion copiada y, para cada
contraejemplo, las coordenadas de cada giro. El comparador calcula la
diferencia en unidades de la ULP del resultado software mediante Fraction;
no usa una tolerancia para declarar coincidencia.

## Resultados separados por procedencia

El perfil FOLLOWUP y los hashes de fuentes quedan fijados **antes** de
solicitar las respuestas nuevas. Las entradas son distintas de todo el
recibo anterior y entre cohortes. Solo se ejecuta la pareja 1.3, previamente
analizada por seguridad y fijada por hash, con el mismo
[banco entero de 16 bits](e8087-reference-runner.md). No interviene x87 nativa.

| Conjunto | Casos | Coinciden X e Y | Difieren |
| --- | ---: | ---: | ---: |
| Retenido, usado para explorar perfiles | 1952 | 1917 | 35 |
| Nuevos aleatorios, 16 por exponente | 256 | 245 | 11 |
| Nuevos vecinos de contraejemplos | 272 | 171 | 101 |
| Semillas pequenas nuevas | 264 | 264 | 0 |

La cohorte de vecinos busca fallos deliberadamente: no es una estimacion
aleatoria de exactitud. Tampoco debe mezclarse con la aleatoria para
atribuir un porcentaje general al 8087 o al modelo.

En los 147 desacuerdos de reconstruccion retenidos/nuevos, la diferencia
medida por coordenada es de cero o una ULP. El signo no es uniforme:
hay diferencias de Y tanto hacia arriba como hacia abajo. No corresponde
arreglarlas sumando o restando una unidad a todos los resultados. Esto es
una observacion del conjunto, no una cota universal.

En los 35 desacuerdos retenidos, 33 afectan solo Y, uno X e Y y otro solo X.
Los dos que afectan X son `3FFDA300000000000000` y
`3FFDD400000000000000`. La lista separada incluye tambien sus vecinos
problematicos, entradas, CW=03FF, resultados software/modelo, decisiones y
diferencias exactas. Permite contrastar otra hipotesis con los datos ya
capturados sin ejecutar otra vez la referencia.

Pasan 3825 comprobaciones de integridad/metodologia del instrumento,
incluidas las 1952 identidades con la reduccion racional anterior para el
perfil floor67 estricto, la aplicacion de CW y el bloqueo de fuentes durante
la prueba. **Que el instrumento termine correctamente no significa que el
modelo coincida en todos los casos**: `full_reconstruction_match` es falso.

## Igualdad y copias pequenas

Con las constantes matematicas nearest66, admitir la igualdad mejora el
contraste en dos entradas retenidas:

| Entrada | X/Y observados con E8087 | Decisiones del modelo con igualdad / estrictas |
| --- | --- | --- |
| `3FF7FFFEAAADDDD4B968` | `3FFFBFFFFFFFFFFFFFFF` / `3FF8BFFFFFFFFFFFFFFF` | `0100` / `00FF` |
| `3FF8FFFAAADDDB94D5BC` | `3FFFBFFFFFFFFFFFFFFF` / `3FF9BFFFFFFFFFFFFFFF` | `0200` / `01FF` |

Esto distingue ambas hipotesis **bajo esas constantes**. No prueba por si
solo el comparador original, porque una constante distinta tambien puede
desplazar el punto de decision. Por ello no se modifica el reductor RTL
floor67/estricto que ya estaba comprobado bajo su contrato matematico.

Las semillas pequenas coinciden en los 264 casos anteriores y los 264
nuevos, cuatro significandos nuevos por cada k=17..82. Para k=17..63 se
contrasta X=C-floor(sig^2/2^(64+2k))-1 e Y=trunc64(3*angulo/2); para k>=64,
X=1 e Y=entrada. Es una hipotesis de salida del software en esos dominios,
no una demostracion para todos los significandos ni del umbral del chip.

En los 188 casos pequenos anteriores sin X unitario, trunc64 de Y coincide
en 188; RNE64 en 141. Hay 47 entradas que distinguen ambos. Por ejemplo,
`3FC08000000000000001` devuelve Y=`3FC0C000000000000001`, frente a
`3FC0C000000000000002` con RNE64. Esto permite descartar imponer RNE64
uniforme en esa salida software. No predice las excepciones originales.

## Reproduccion y pendiente inmediato

Desde el repositorio, con una salida nueva bajo build:

```text
python tools/compare_e8087_reconstruction.py --output build/e8087-model-comparison/result.json
python tools/compare_e8087_reconstruction.py --fresh --output build/e8087-followup-repeat/result.json
```

El primer comando solo compara el conjunto anterior conservado. El segundo
ademas ejecuta los 792 casos nuevos; requiere los originales privados y su
recibo de seguridad. La semilla de generacion es 0x8087E130A y el plan exacto
con hash queda en el recibo. CW=03FF, misma configuracion de segmentos,
STACK y vigilante del banco anterior. La identidad de Unicorn/Python se
verifica al publicar el recibo. No son mediciones de ciclos del 8087.

Ahora se pueden estudiar los 147 desacuerdos como problemas de ultimos bits,
separando cambios en constantes/reduccion de los de transferencia y giro.
La coincidencia de una salida no localiza un campo GRS/carry. Quedan por
cerrar esas decisiones, dominios especiales, excepciones y tiempos antes
de integrar una FPTAN fiel. No hay capturas fisicas nuevas. P87ALL y sus
cuatro ficheros de entrega conservan sus hashes.
