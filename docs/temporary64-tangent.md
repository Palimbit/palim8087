# Transferencias a temporales de 64 bits y camino CORDIC integrado

`palim8087_temporary64` decide el dato/tag de una suma o resta al almacenarlo
como temporal de 64 bits de significando. Se conecta en
`experimental/palim8087_cordic_rotate64_step` y en el top experimental
`experimental/palim8087_tangent64`: angulo -> frontend existente -> X inicial
de 64 bits -> reconstruccion con almacenamiento X64 -> almacenamiento Y64.
Esta es una integracion aritmetica experimental, **no** la instruccion FPTAN
del secuenciador ni una seleccion cualificada de los controles originales.

La distincion entre los temporales de 64 bits y la ruta GRS ya estaba
documentada. Se reconsulto el [analisis del sumador de Shirriff](https://www.righto.com/2026/06/intel-8087-adder-reverse-engineered.html):
la explicacion no determina todos los modos de tratamiento de esos bits.
Por ello RC se suministra explicitamente; no se conecta automaticamente al
RC/PC del CW ni se afirma que el chip redondee en cada punto elegido aqui.
Se conserva la exposicion previa registrada a los analisis/listados. El
codigo nuevo es propio GPL-3.0-or-later, sin importar microprogramas, ROM ni implementaciones
externas. El esqueleto de la rotacion se adapta del propio modulo GRS GPL-3.0-or-later.

## Decidir el dato sin inventar una palabra intermedia

Las magnitudes comparten ancla: bit 66 tiene el exponente suministrado. Cada
S=1 significa la cola independiente abierta (0,2) del contrato anterior.
Con P=word&~1, los extremos de A+B son:

    L=P_A+P_B
    U=L+2*S_A+2*S_B

Para A-B:

    L=P_A-P_B-2*S_B
    U=P_A-P_B+2*S_A

Sin colas el intervalo es un punto. Con alguna cola, ambos extremos son
abiertos. El signo se decide antes de cuantizar; si cruza cero, o un extremo
abierto llega a cero y el otro no, no existe un unico dato normal y se rechaza.
Si es negativo se reflejan e intercambian los extremos de magnitud. RC dirigido
se transforma segun ese signo, sin confundir redondeo a menos infinito con
truncamiento de una magnitud negativa. El cero exacto tiene signo matematico
positivo; su politica arquitectonica sigue en el llamador.

Se cuantizan los limites por el lado interior del intervalo. La monotonia
del redondeo permite aceptar un dato si ambos dan el mismo temporal. Esto
admite casos con dos colas que el sumador GRS estricto rechaza: una palabra
intermedia exacta puede no existir, pero el destino de 64 bits puede ser unico.

Los extremos enteros se convierten al empaquetador GRS propio conservando
la informacion que decide su cuantizacion a 64 bits. Las sumas pueden necesitar
un extremo 2^69; se retiene antes de normalizar. Los pequenos se desplazan
una posicion a izquierda y bajan su ancla para dejar el LSB literal encima
de S; los grandes conservan los bits decisivos mediante OR y ajuste de ancla.

Los extremos abiertos requieren reglas adicionales. En nearest/even, un
empate exacto se resuelve hacia arriba por el limite inferior interior y hacia
abajo por el superior. En modos dirigidos, si el extremo es exactamente
representable, se elige su sucesor o predecesor cuando el lado interior lo
exige. Al retroceder desde una potencia de dos se cambia de binada: decrementar
solamente el significando daria un resultado incorrecto. Se prueban ambos signos,
empates y cambios de exponente. Los extremos se calculan con 71 bits con signo;
es un ancho propio para este instrumento, no una atribucion al chip.

El contrato admite resultados normales o cero exacto. Mantiene una guarda
conservadora de rango sobre cada extremo: puede rechazar un intervalo junto
a un limite de normalidad aunque su limite unilateral pudiera redondearse
al ultimo normal. Denormales, infinitos y excepciones de instruccion quedan
fuera. No publica flags numericos: un dato unico no implica que inexact o
magnitude_increased sean unicos para todos los miembros del intervalo. No se
deriva P de FPTAN a partir de los flags de un extremo.

El servicio incluye analisis, dos llamadas al empaquetador y comparacion.
La ejecucion actual observa hasta 137 flancos; no son ciclos originales.
Pausas, contrapresion, drenaje pausado y captura/drenaje simultaneos conservan
el contrato. INIT cancela ambos extremos, tambien con una respuesta hija pendiente.

## Perfiles de reconstruccion comprobados

El nuevo top integra el RTL del frontend y no solo sus fixtures. Guarda X a
64 bits al comienzo y despues de cada rotacion; Y mantiene su representacion
GRS hasta el almacenamiento final de 64 bits. Cada rotacion usa los X/Y
anteriores en las dos expresiones. Se conserva el perfil de anclas maximas
anterior y el redondeo RNE64 del residuo del frontend.

Se exploran cuatro perfiles: el mismo RC explicito en cada uno de esos
almacenamientos. **No son cuatro modos originales acreditados**. Para las
1952 entradas validas del frontend (normales positivos, exponentes -16..-1,
hasta el ultimo temporal por debajo de pi/4), cada perfil admite todas:

| Perfil uniforme | Admitidas | Maximo error relativo observado, en unidades de 2^-64, redondeado hacia arriba |
| --- | --- | --- |
| nearest/even | 1952 | 1.756818 |
| menos infinito | 1952 | 2.209580 |
| mas infinito | 1952 | 1.859489 |
| hacia cero | 1952 | 2.209580 |

Se contrasta el cociente Y/X con cotas racionales independientes de seno/coseno.
Todos quedan por debajo de 3*2^-64 **en esos vectores**, sin prueba universal.
Los perfiles producen bits diferentes: cumplir el objetivo de error no permite
elegir el original. Menos infinito y hacia cero coinciden para este dominio
positivo. No se modifica ni se suma la antigua admision estricta de 77 copias;
corresponde a otra interfaz, aun conservada.
El cociente tampoco acredita la escala absoluta de las dos coordenadas;
el plan de contraste conserva X e Y por separado.

La simulacion recorre 8572 angulo/perfil (7808 validos y 764 fuera de dominio),
mas protocolos y cancelaciones del camino integrado. El resultado no cubre
los caminos pequenos de exponente <-16, cero, especiales, faltas de pila,
PC/RC originales, excepciones, punteros o calendario historico. FPTAN numerico
sigue sin habilitarse en la ISA.

## Contraste fisico ya preparado

`plan_tangent64_observations.py` encuentra 110 casos existentes, 52 angulos,
en la campana DOS 8F0D8258CF1CD9F6. Un angulo ya incluido distingue las tres
clases de hipotesis numericas: `3FEFFFFFFFFEAAAAAAAE`, TRN02, caso 3200,
CRC16 807A, CW 03FF. Menos infinito y hacia cero no se distinguen aqui.

El plan guarda predicciones etiquetadas como **hipotesis, no respuestas
esperadas del 8087**. No asume que el RC uniforme siga el CW del caso. Una
coincidencia puntual tampoco acredita todas las transferencias, constantes
o revisiones del chip. Se necesitan los resultados del conjunto preparado y
mas cualificacion de controles antes de activar la ISA. La campana DOS no
cambia.

Ejecucion reproducible, usando carpetas nuevas bajo build:

    python tools/check_temporary64.py --iverilog-bin <bin> --output build/<temporales>
    python tools/check_tangent64.py --iverilog-bin <bin> --output build/<camino>
    python tools/plan_tangent64_observations.py --manifest <manifest-P87ALL> --output build/<plan>.json

Se conservan certificados, snapshots, hashes y logs. Icarus mantiene sus
avisos de sensibilidad ampliada de always_comb; no se ocultan. Verilator
estricto comprueba los nuevos bloques y todos los casos previos. No se ha
medido sintesis, ocupacion ni frecuencia, ni ejecutado CI remoto o la maquina.

Continuacion: [controles originales y escala de salida](fptan-original-controls.md).
La familia de copia final separa el empaquetado de los controles del productor.
Su perfil X-arriba supera la cota del modelo; no se mezcla esa conclusion con
los resultados de la familia uniforme registrada aqui.
