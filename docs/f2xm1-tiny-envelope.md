# F2XM1: primer productor experimental para argumentos diminutos

El [enlace posterior de instruccion](f2xm1-instruction-experimental.md) usa
este productor sin cambiar su perfil. El resto de este documento conserva
los recibos y el alcance de la fase de datos anterior.



Existe ahora un productor RTL **solo de datos**, separado de la instruccion.
Admite PC=3, ambos ceros y normales positivos de exponente no sesgado
-16381..-65. Los resultados no cero son normales: quedan fuera el minimo
normal de entrada, los resultados subnormales, otras precisiones y el resto
del dominio F2XM1. No calcula flags, tags, pila o tiempos originales.

## Dos hipotesis que no pasan la validacion independiente

El primer candidato multiplica por floor67(ln2). Coincide con48 observaciones
anteriores; floor67+1 tambien coincide. Se congela antes de otra captura,
que usa muestras nuevas y entradas que distinguen ambas hipotesis. Falla
en25 de716 casos. Se conserva como hipotesis rechazada, no como RTL elegido.

Una constante floor72(ln2) ajusta los716. Se congela antes de1220 ensayos
nuevos, con inversos modulares que acercan el producto a fronteras enteras
y de mitad de unidad. Falla en37. Reducirla una unidad tampoco resuelve
todos los casos. Esta segunda eleccion tambien queda rechazada.

Recibos: `evidence/f2xm1-tiny67-rejected.json` y
`evidence/f2xm1-tiny72-rejected.json`. Los checks aprobados de esos recibos
son del instrumento/captura; **sus contadores de discrepancias no son cero**.
Se preservan candidatos, fuentes y respuestas para reproducir el descarte.

## Envolvente software, no intervalo de ln2 verdadero

Se propone el intervalo efectivo de coeficientes
`[floor72(ln2)-1, floor72(ln2)] / 2^72`. Ambos extremos estan **por debajo
del ln2 matematico**. Es una envolvente ajustada a las observaciones E8087,
no una prueba del coeficiente del chip, una palabra ROM recuperada ni la
afirmacion de que el8087 tenga un datapath de72 bits.

Se congela esa propuesta antes de otra campana de1236 casos.1160 tienen
un unico resultado redondeado para ambos extremos y coinciden con E8087;
76 son ambiguos. Todos los resultados observados quedan entre los extremos.
Los ambiguos se rechazan como diagnostico del laboratorio: no se elige un
bit arbitrariamente ni se representa una excepcion arquitectonica.

El nuevo recibo es `evidence/f2xm1-tiny-envelope-followup.json`. Mantiene
mascaras/IEM activados, PC3 y las guardas de ejecucion entera, E/S y pila
del entorno. Fuente, lista y predicciones quedan fijadas antes de consultar
el software. No se convierte esa muestra finita en una garantia universal
o nativa. La cautela anterior sobre PC2 y faltas de pila sigue vigente.

## Productor RTL

`rtl/experimental/palim8087_f2xm1_tiny_envelope.sv` reutiliza un producto
serial64x64->128 del proyecto. Los extremos comparten sus64 bits altos;
el ajuste del byte bajo construye los dos productos de136 bits a partir
de ese unico producto. Cada extremo normaliza y redondea con G/R/S y RC
capturado. Se publica un dato solo si ambos paquetes de80 bits coinciden.

Interfaz propia ready/valid: captura de datos y RC, un trabajo activo,
pausas, salida retenida, consumo pausado e INIT que cancela tambien el hijo.
Cero conserva signo. Otras precisiones, especiales/rangos y tags que un
controlador futuro deba validar no se amplian por esta fase.
`response_ambiguous` describe incertidumbre del perfil, no un flag8087.

El camino con producto requiere36 flancos habilitados adicionales a la
captura; ceros/rechazos de dominio responden sin pasos adicionales. No son
los310..630 clocks documentales de F2XM1 ni un calendario ISA implementado.
No se mide area/Fmax. La instruccion D9 F0 sigue sin enlazarse al secuenciador.

## Verificacion

El fixture consume directamente las respuestas software guardadas para los
datos admitidos; el modelo propio solo comprueba coherencia y diagnosticos.
Incluye48 observaciones anteriores,716+1220 de las hipotesis descartadas y
1236 de la validacion nueva. Son3220 observaciones, no3220 entradas distintas.

- 3105 observaciones admitidas, todas coinciden;115 ambiguas se rechazan.
- 1256 vectores propios de rechazo de dominio/PC. Total4476 vectores y
  211992 comprobaciones RTL.
- Ocho fallos deliberados detectados: desplazar coeficiente, aceptar
  ambiguedad, perder signo de cero, ignorar RC, exponente incorrecto,
  entrada viva al producto, perder ajuste bajo y no cancelar el hijo.
- Pausas, solapamiento, sustitucion de salida consumida y cancelacion en
  los37 puntos de0..36, con recuperacion normal posterior.
- Compilacion Icarus y lint estricto pasan; el registro global pasa39 casos.

Recibos `evidence/f2xm1-tiny-envelope-rtl.json` y
`evidence/f2xm1-tiny-envelope-lint.json`. No se modifican los RTL ordinarios
o el perfil FPTAN. El coeficiente y el esquema son codigo propio ajustado
por observacion software; no se traduce un algoritmo Intel ni se declara
un proceso sin exposicion a referencias anteriores.

## Campana PCS86 y siguiente paso

Nueva entrega `palim8087-pruebas-PCS86-20261031-F2XM1-TINY`, suite
**EB410B2A8D3C92B7**,61 modulos y14389 observaciones. Conserva todos los
casos previos y agrega dos F2XM1: un argumento admitido que descarta el
modelo67 y otro ambiguo. Son sondas sin respuesta de chip presupuesta.
El modulo SPC17 queda en240 casos; la ocupacion FAT12 sigue728064 bytes
y cabe en720KB de datos. Las entregas anteriores conservan sus hashes.

El recolector pasa14389 filas con FPU completamente interceptada y ocho
controles de fallos; el batch se modela, no se ejecuta COMMAND.COM. Nueve
pruebas del analizador pasan. No son resultados del PCS86. En la maquina
hay que usar la version nueva completa, sin mezclarla con otras. Recibo
`evidence/dos-campaign-f2xm1-envelope.json`.

Quedan la resolucion de ambiguos, el resto del dominio y precisiones,
excepciones, secuenciador, controles y contraste nativo/temporal. Este
productor experimental no convierte F2XM1 ni el8087 en una candidata completa.
