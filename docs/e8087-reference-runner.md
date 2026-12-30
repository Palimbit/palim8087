# E8087: enlace y primeros resultados numericos

Se ejecuta la pareja archivada **E8087 1.3 + E8087.LIB 1.3** como referencia
software. El recibo `evidence/e8087-numerics.json` conserva entradas, controles,
X/Y de 80 bits, estado y etiquetas. No son capturas de un 8087 fisico y no se
habilita FPTAN numerico en la ISA.

## Fuentes, custodia y seguridad

Los tres objetos identificados en la [auditoria pasiva](e8087-object-audit.md)
se conservan ahora en `private/e8087/originals/`, excluidos de Git y marcados
de solo lectura. Sus URLs, tamanos y SHA completos estan en `docs/sources.json`.
En esta fase inicial, E8087 1.1 quedó reservado para el análisis pasivo.
El contraste posterior de ambas revisiones consta al final de esta página.
Los objetos permanecen custodiados fuera de Git. Las imágenes de
ejecución se generan en memoria.

Estas referencias de desarrollo quedan fuera del repositorio, con un
registro de su custodia.

Antes de ejecutar se analizaron los tres originales con Microsoft Defender,
motor `1.1.26100.4`, firmas `1.463.34.0`, mediante analisis personalizado sin
reparacion/cuarentena (`-DisableRemediation`). Resultado observado: salida 0,
sin amenazas detectadas. Los hashes anteriores y posteriores coinciden.
`evidence/e8087-reference-intake.json` registra la comprobacion; no autentica
la procedencia Intel ni garantiza que todo defecto haya sido detectado.

Para el enlace se consultaron las pp. 14-21 y 70-73 de
[Intel 121748-001, OMF86 version 4.0](https://archive.decromancer.ca/bitsavers.org/pdf/intel/ISIS_II/121748-001_8086_Relocatable_Object_Module_Formats_Nov81.pdf).
Para el arranque y sustitucion de WAIT/ESC se consultaron 2-1 a 2-3 y el
apendice B de la [transcripcion del manual Intel 121725-001](https://studylib.net/doc/25764014/121725-001-8087-support-library-reference-aug81).
No se usa CEL87/TAN, que es otra interfaz con sus propios controles.

## Enlace y entorno

`tools/link_omf16.py` es codigo GPL-3.0-or-later original del proyecto. Expande LIDATA en
RAM, conserva la correspondencia entre posiciones codificadas y repeticiones,
resuelve segmentos/publicos/externos y aplica FIXUPP aditivos con hilos de
marco y destino. Incluye los cinco tipos de localizacion de 16 bits; el
perfil de objetos ejecutado usa OFFSET y BASE. No copia un parser externo ni
el algoritmo aritmetico de Intel.

Se seleccionan el runtime y los modulos EPUB/ENIT de la interfaz. INIT87 se
invoca mediante llamada lejana y debe instalar los doce vectores INT20..INT31
y devolver CW=03FF. Hay **759 parches: 689 OFFSET y 70 BASE**. Tras aplicarlos,
los **360 eventos de escritura solapada son identicos**; no se necesita
resolver conflictos de valores en esta pareja. El cargador declara orden de
escritura para su perfil, sin atribuirle equivalencia completa a LINK86.
Tipos, seleccion general por indices de biblioteca, segmentos combinados de
otras entradas y formatos no admitidos siguen fuera de esta cualificacion.

`tools/run_e8087_reference.py` ejecuta solo instrucciones enteras en Unicorn
2.1.4, en modo de 16 bits y RAM de 1 MiB, sin puente DOS/BIOS, ficheros o red.
Las instrucciones del banco llaman a los vectores software y dejan sus
operandos para que E8087 los decodifique. La funcion de interrupcion construye
el marco FLAGS/CS/IP real; no calcula resultados flotantes.

El banco rechaza x87/WAIT nativos, E/S, interrupciones inesperadas, instrucciones
fuera de su perfil, PUSH SP y desplazamientos por CL>=32 cuyos detalles de
8086 no estan cualificados en este motor. Comprueba limites/balance de la
pila y aplica un vigilante de instrucciones. Estos rechazos se prueban con
codigo propio. No se afirma equivalencia completa del motor con un 8086.
Se usan excepciones enmascaradas y PC definidos; no se ejercita INT16 de error.

Configuracion principal: CS=1000, DS=ES=2000, segmentos de la referencia a
partir de 40000h, alineados a parrafo, y SS:SP en su STACK declarado de 360
bytes. La repeticion cambia el inicio a 60010h y agrega huecos de 64 bytes
entre segmentos, por lo que tambien cambia sus desplazamientos relativos.
La ocupacion maxima observada de la pila de ese programa es 252 bytes.
Los contadores de instrucciones del invitado **no son ciclos del 8087**.

## Comprobaciones y observaciones

- 32 pruebas sinteticas propias del enlace: tipos de parche, marcos/destinos,
  hilos, direcciones relativas, repeticion anidada y rechazo de referencias
  invalidas. Ademas pasan otra vez las 256 pruebas del inspector anterior.
- 2360 combinaciones distintas de angulo/CW en FPTAN, incluidos los 1952
  angulos admitidos del frontal experimental y 264 angulos pequenos.
- 13 rejillas completas de tres PC por cuatro RC. No cambia la firma definida
  de X/Y, excepciones, TOP y etiquetas entre sus doce perfiles. Se excluyen
  los CC indefinidos de la comparacion; se conservan los estados brutos.
- 156 repeticiones de esas rejillas con la distribucion de memoria alternativa,
  con las mismas firmas.
- 44 comprobaciones aritmeticas/de carga: incluyen 36 sumas contrastadas con
  fracciones exactas y redondeo independiente. Demuestran que PC/RC tienen
  efecto; no se deduce la invariancia de FPTAN de un control ignorado.
- 14774 comprobaciones del banco software y siete guardas verificadas. No se
  suman a contadores RTL ni a las pruebas historicas.

Para angulo `3FE18000000000000000` (2^-30), los doce CW devuelven:

| Campo | Observacion E8087 1.3 |
| --- | --- |
| X | `3FFFBFFFFFFFFFFFFFFB` |
| Y | `3FE1C000000000000000` |
| Estado antes de extraer X/Y | `3020` |
| Etiquetas fisicas | `0FFF` |

Es la alternativa inferior de las [predicciones condicionales del cuadrado](square-x-fields.md):
`C-Q-1`, frente a `C-Q`, con C=3*2^62 y Q=floor(sig^2/2^(64+2k)).
En los cuatro significandos estudiados por exponente, k=17..63 produce
188 coincidencias con esa alternativa y ninguna con la superior. Para
k=64..82, los otros 76 casos devuelven X=1. El recibo conserva tambien Y;
en esos 76 casos es el angulo de entrada. La separacion observada delimita
otra ruta pequena: no permite extender la misma semilla a cualquier exponente.
No se demuestra el umbral para todos los significandos posibles.

El cociente Y/X se contrasta con intervalos de Taylor independientes. La
cota superior maxima medida del error relativo, en unidades de 2^-64, es
**1.7493029999151364**, en `3FFCF700000000000000`. Es una medida del conjunto,
no un limite universal ni una cualificacion del redondeo por instruccion.
La prueba aplica un umbral de cordura de 1e-12, deliberadamente mas amplio.

## Reproduccion y siguiente contraste

Requiere los originales privados con hashes fijados y su recibo de analisis
limpio, Python 3.13 y la dependencia local Unicorn 2.1.4 ya registrada. El
runner no descarga ni ejecuta automaticamente objetos sin ese recibo.

```text
python tools/run_e8087_reference.py --angle 3FE18000000000000000 --cw 03FF --output build/e8087-example.json
python tools/check_e8087_reference.py --output build/e8087-reference-repeat/result.json
```

Las salidas deben ser nuevas y quedar bajo build. Hashes de fuentes y motor,
configuracion e imagen enlazada estan en el recibo de la prueba completa.
Los objetos y la imagen ejecutable quedan fuera del recibo publicado.

El siguiente trabajo es contrastar mas semillas y la reconstruccion contra
esta referencia, manteniendo explicitos los perfiles. Un X final coincidente
no identifica por si solo carry, mascaras o GRS internos ni prueba que una
revision fisica concreta haga lo mismo. No se eligen aun esos controles en
RTL. P87ALL y los cuatro ficheros entregados para PCS86 conservan sus hashes;
el contraste fisico queda preparado para cuando la maquina este disponible.

## Contraste de E8087 1.1 y 1.3, 2026-11-18

El runtime 1.1 ya escaneado se enlazó en memoria con los módulos EPUB
y ENIT de la interfaz 1.3. Ambos runtimes exponen los doce vectores
esperados y declaran la pila de 360 bytes. El banco verificó el
arranque, el balance de pila y 24 controles de división exactos en
dos distribuciones de memoria. El valor inicial observado de CW fue
03BF en 1.1 y 03FF en 1.3. El contraste enmascara solamente ese bit
reservado al verificar las palabras de control.

Las 624 combinaciones de F2XM1 dan las mismas palabras, estados y
etiquetas en ambos runtimes. En los 96 casos PC53 generales sin
factores, ambos presentan el bit entero a cero. El contraste de
1.1 corresponde a la combinación de interfaces descrita y
sigue identificado como software. [Recibo del contraste](../evidence/e8087-f2xm1-revision-controls-20261118.json).
