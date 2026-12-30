# FPATAN para cocientes diminutos

En PC64, la opción `EXPERIMENTAL_FPATAN_TINY=1` admite X e Y normales
positivas. Se admite una diferencia de exponentes desde 34 y también
una diferencia de 33 cuando el significando de Y es menor que el de X.
En este último caso, el cociente se normaliza a exponente −34.
El cociente diminuto admite U sin máscara. Con U enmascarada,
el perfil admite resultados desnormales no nulos que coinciden con
la regla de redondeo gradual y con las respuestas de E8087. El código de instrucción es
`D9 F3`, con X en ST(0) e Y en ST(1). El resultado sustituye Y y la
pila hace pop. Son el orden y el efecto documentados para `0 < Y < X` en S-37.
Intel enumera U y P y da 250 a 800 relojes originales en S-53.
[Manual Intel Numerics Supplement de julio de 1980](https://www.pcjs.org/documents/manuals/intel/8087/).

## Cociente diádico en la frontera PC64 (2026-12-03)

La [regresión P87NEXT](mister-p87next-fixes.md) amplía la misma opción
experimental a las diferencias de exponente 26–33 cuando los significandos
normales positivos de X e Y son exactamente iguales. La serie alternada
del arcotangente acota la palabra nearest: para 26–31 se restan
`floor(2^(64−2d)/3)` unidades de la cuadrícula inmediatamente inferior
al cociente exacto y se decrementa el exponente. Para 32 y 33 el cociente
exacto es ya la palabra nearest. Se conservan las demás guardas, PC53,
P posterior al pop y el rechazo de cocientes generales de esa franja.
Los resultados de E8087 1.3 y las cotas racionales coinciden en los
257 casos nuevos de esta familia. La prueba R2/R3B ya confirma la corrección en MiSTer; falta el
8087 original.

## Contraste con E8087

Se congelaron 3.660 observaciones con los cuatro RC, exponentes desde
el límite normal hasta la transición de ruta, cocientes diádicos
exactos y significandos simétricos o adyacentes. En las 2.844 entradas
con diferencia de exponentes desde 64, E8087 publica el cociente Y/X
redondeado con el RC capturado. P se observa en toda esa muestra,
incluidas las 1.456 divisiones exactas. Se observó C1 igual al incremento
de magnitud. El perfil conserva las máscaras de definición de CC
del proyecto hasta contrastar el 8087 físico.
[Resumen y cadena de custodia](../evidence/fpatan-tiny-software-summary.json).

En la franja de diferencias 60 a 63, 153 de 816 resultados divergen
de la división directa, incluso para algunos cocientes cuyo exponente
normalizado baja a −64. En las 5.296 observaciones independientes con
diferencias de 34 a 63, coincide en cambio con redondeo nearest para
todos los RC. Incluyen 3.376 cocientes adyacentes a un empate. Un empate
exacto no es posible para esta división de significandos de 64 bits.
El dividendo normalizado contiene al menos 63 factores de dos adicionales,
y el divisor a lo sumo 63. Los ocho desacuerdos del grupo con diferencia
33 conservan el límite inferior de admisión.
[Resumen de la transición](../evidence/fpatan-ratio-transition-summary.json).

El contraste adicional de la diferencia 33 ensaya 2.506 pares admitidos,
entre ellos 940 cocientes próximos a empate y 1.260 comparaciones de
significandos casi iguales. Coinciden palabra, TOP, tags y P en E8087.
Dos pares con significando de Y mayor conservan su desacuerdo en los
cuatro RC. La selección de esta revisión los excluía; [la ampliación PC64 d=33](fpatan-pc64-gap33.md) los admite bajo una opción adicional. [Captura y testigos](../evidence/fpatan-normalized-boundary-software.json).

El secuenciador ampliado pasa 10.766 vectores y 470.658 comprobaciones.
Se conservan los 48 controles con la opción desactivada. El banco
conjunto de pines completa 1.824 escenarios, 192 nuevos para la
transición normalizada, y 126.768 ciclos de transferencia. Cada
concesión vuelve un reloj externo después del último T4.
[Secuenciador](../evidence/fpatan-normalized-boundary-sequencer.json) ·
[Pines](../evidence/fpatan-normalized-boundary-pins.json).

El banco anterior llegó a 8.196 vectores, 358.484 comprobaciones
y 48 controles con la opción desactivada.
[Secuenciador](../evidence/fpatan-ratio-transition-sequencer.json).
El camino con polinomio y rotaciones y los calendarios originales
siguen pendientes.

## Subdesbordamiento sin máscara

Para PC64 se reutilizan el divisor y el ajuste de exponente del
resultado diminuto. Con UM=0 se suman 24.576 al exponente no
sesgado, se conserva RC y se escribe el resultado normal en ST(1).
El pop retira ST(0) y publica U/P y el estado pendiente. Este orden
sigue la respuesta de destino registro de Intel S-19/S-20 y S-68.
[Suplemento original de Intel](https://www.pcjs.org/documents/manuals/intel/8087/).

La muestra aporta 1.012 cocientes diminutos con UM=0 que coinciden
con E8087 en palabra, tag y U/P. Otros 264 casos simultáneos sobre
el límite conservan P y resultado normal. Con UM=1 se conservan
1.012 datos para contraste. En seis hay divergencias respecto al
redondeo gradual exacto y en 468 E8087 devuelve cero con P y U
limpia. Esas seis palabras y la política de U al redondear a cero quedan para contraste físico.
[Captura y casos discrepantes](../evidence/fpatan-underflow-software.json).

El secuenciador pasa 12.790 vectores activos y 554.194 comprobaciones.
El banco de pines pasa 1.920 escenarios, 96 nuevos de U, y 133.440
ciclos de transferencia. U/P se comprueban después de escribir el
resultado y hacer el pop. READY, la validación previa de FRSTOR y
las 1.920 devoluciones de RQ/GT después de T4 pasan también.
[Secuenciador](../evidence/fpatan-underflow-sequencer.json) ·
[Pines](../evidence/fpatan-underflow-pins.json).

## Subdesbordamiento gradual

Con UM=1 se admite el resultado que queda en desnormal canónico no
nulo y cuyo redondeo concuerda con los resultados observados. El
divisor reporta si un empate exacto en RC0 seleccionaría el par
inferior. Se conserva el rechazo para ese caso, el cero redondeado
y el ascenso al mínimo normal. Los tres corresponden a diferencias
de palabra, etiqueta o banderas en E8087. El resultado admitido
tiene etiqueta especial y publica U/P al hacer pop.

En el banco se admiten las 538 palabras concordantes de U
enmascarada y se conservan 474 rechazos de esa ruta. Los 12.782
vectores del secuenciador pasan 556.647 comprobaciones. En pines
se repasan 2.016 escenarios y 140.112 ciclos de transferencia
con los mismos acuses. La batería aritmética ordinaria vuelve a
pasar sus 21.285 vectores. [Secuenciador](../evidence/fpatan-gradual-sequencer.json) ·
[Pines](../evidence/fpatan-gradual-pins.json).

El ajuste con las demás opciones experimentales pasa a 48 y
50 MHz internos en MiSTer. [Mediciones del 8087 aislado](current-resources.md).

## Cero con subdesbordamiento enmascarado

El camino PC64 admite también el resultado cero si el divisor lo determina
fuera de un empate al más cercano. E8087 produce cero positivo, etiqueta
ZERO y P; U queda limpia. El caso `Y/X` igual a medio desnormal mínimo
entrega la menor palabra desnormal en E8087. La fase siguiente integra ese empate y la promoción al mínimo normal. [Fronteras de FPATAN y FYL2X](transcendental-boundaries-20261119.md).

Se contrastan 2.135 ceros y 14 empates nuevos en E8087. La opción pasa
17.663 vectores y 802.501 comprobaciones en el secuenciador, además
de 48 controles con la opción inactiva. En pines se prueban 4.080
escenarios con 283.560 ciclos de bus, conservando cabecera de FRSTOR,
READY y retorno de RQ/GT un reloj después de T4. [Recibo](../evidence/fpatan-masked-zero-20261119.json).

## Cociente exacto en PC24 y PC53

FPATAN se admite también en PC24 y PC53 cuando X e Y son normales
positivos, la diferencia de exponentes sesgados es al menos 64, el
cociente es normal y el divisor confirma que se representa exactamente
con el PC seleccionado. En el límite de diferencia 16.382, el
significando de Y debe ser mayor o igual al de X. La precisión
reservada y las divisiones inexactas conservan el diagnóstico.
P se publica después de escribir ST(1) y retirar ST(0), también
cuando P está sin máscara.

En 10.448 ejecuciones de E8087, las 1.944 admisiones exactas
coinciden en palabra, TOP, etiqueta y P. Un segundo banco
desplaza los mismos cocientes a Y mínimo normal y al exponente
máximo de X. Coinciden las 448 admisiones adicionales. Los
cocientes inexactos producen discrepancias entre E8087 y la
división redondeada directamente al PC elegido.

El listado de Granite muestra la bifurcación por diferencia de
exponente y una rama que llama a J3 (división) y a J16
condicionalmente. El umbral aplicado, la exactitud y la política
de P se contrastan aquí con E8087. Quedan por confirmar la
selección original de precisión, C1, los tiempos y las
fronteras en el 8087 físico.
[Listado de Granite](https://github.com/a-mcego/granite/blob/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt) ·
[Recibo](../evidence/fpatan-reduced-exact-20261118.json).

Las pruebas DOS de TBI y ATU ya recogen cocientes exactos e
inexactos en los tres PC, con las diferencias de exponente
63, 64, 65 y 16.382 representadas entre ellas.
[Campaña única del PCS 86](pcs86-transcendental-campaign.md).

La [ventana de escala fija en PC53](fpatan-pc53-fixed.md) añade
bajo opción propia las diferencias de exponente 31–63 observadas en
E8087. El perfil de cocientes exactos conserva su ámbito fuera de
esa opción.

## Integración y verificación

El secuenciador reutiliza el divisor de registros. Admite ambos
operandos, guarda PC, RC y máscaras, sustituye ST(1), marca vacío el
antiguo ST(0) y publica P en el pop. La precisión sin máscara conserva
la palabra escrita y el pop. IEM se aplica al pin digital de interrupción.
Se comprueban la cancelación con FNINIT, los punteros de instrucción
y datos, y el cambio de FLDCW durante la lectura.

- 2.900 vectores de secuenciador activos y 126.662 comprobaciones.
  Los 56 vectores de rechazo cubren exponente, signos, orden, precisión
  y resultado diminuto. Los 48 vectores con la opción desactivada pasan.
  [Recibo de secuenciador](../evidence/fpatan-tiny-sequencer.json).
- 960 escenarios combinados de pines con FPATAN, FPTAN y FYL2X, de los
  cuales 288 son de FPATAN. Se prueban 66.720 ciclos de transferencia
  y 960 devoluciones un reloj externo después de T4. FRSTOR conserva
  la validación previa al payload.
  [Recibo de pines](../evidence/fpatan-tiny-pins.json).
- Pasa el ajuste del coprocesador aislado en MiSTer a 48 y 50 MHz
  internos. Los modelos de bus cubren objetivos de 8 y 10 MHz externos.
  [Ocupación y márgenes internos](current-resources.md).

El perfil está desactivado en la configuración ordinaria. La campaña
DOS acumula los límites de FPATAN y casos de P sin máscara para contrastar
la ruta con un 8087 físico. [Campaña única del PCS 86](pcs86-transcendental-campaign.md).

## Ampliación de cocientes reducidos inexactos (2026-12-04)

La [ruta adicional](fpatan-reduced-short.md) admite PC24/PC53 con
cociente positivo normal y d=64..16382 bajo opción independiente.
El perfil exacto anterior permanece intacto cuando se desactiva.

La [ventana PC24 34–63](fpatan-pc24-middle.md) se cualifica por separado
con las cuatro RC y conserva el perfil corto al habilitar ambos.

## Frontera PC64 d=33 completa (2026-12-04)

La [ruta experimental PC64 gap33](fpatan-pc64-gap33.md) admite también
B>=A, usando el corte en el cociente truncado y el redondeo condicionado
por los GRS originales del divisor RTL. Conserva la ruta B<A y las
guardas restantes; el dominio no diádico de d<33 sigue pendiente.

## Ampliación por debajo de la diferencia 33 (2026-12-04)

[Sub33](fpatan-sub33.md) admite PC24 d=24–32 y PC64 d=32 con
B<A bajo una opción adicional por defecto apagada. El perfil PC64
para d=32 B>=A y d=31 B<A tiene tabla numérica independiente aún
no enlazada.

## Frontera normalizada 32 (2026-12-06)

La [tabla PC64](fpatan-pc64-table.md) admite d=32 B>=A y d=31 B<A
mediante cortes de 64 bits y cola Q67 sin sticky; se habilita
con una opción adicional por defecto apagada.

## Frontera d=31, PC64 (2026-12-06)

[El barrido de 36 cortes](fpatan-pc64-gap31.md) admite d=31 con
B>A y conserva el extremo A=B; reutiliza el comparador anterior.

## Productor común PC64 normalizado 16–32 (2026-12-06)

[El productor serial](fpatan-pc64-general-rtl.md) amplía d=16–30
y d=15 B<A, y puede sustituir los perfiles d31/d32. D=15 B>=A
no se admite por esta ruta, pues requiere vectorizado.
