# Unnormal no nulo con infinito y cero verdadero

Base `4dfdac5551c5b7cc0aae95f51d2407a2211b4a2d`. Se amplian los resultados
especiales de suma/resta/producto/division con un unnormal finito no nulo y
un infinito o cero verdadero. Se admiten ambos signos, ordenes y cierres IC.
Incluye unnormals diminutos: estas filas no necesitan normalizar o redondear
un resultado finito. No se amplian pseudo-ceros, denormales crudos ni la
aritmetica general de significancia reducida.

## Fuente y reglas

El [Intel iAPX86/88 User's Manual de agosto de 1981](https://bitsavers.trailing-edge.com/components/intel/8086/)
se consulta en su original ya registrado: S-69/S-72/S-73, PDF752/755/756,
renderizados y revisados visualmente; S-70/S-71, PDF753/754, reconsultados en
sus renders anteriores. No se incorpora el original ni sus imagenes a Git.
S-24 convierte un denormal de memoria en unnormal; S-25 prescribe I para un
divisor unnormal; S-26 define cero y signos; S-27 define infinito y declara X
cero o no cero e Y no cero. La aplicacion de estas filas a unnormal no nulo
es una implementacion derivada de documentacion, no una observacion de silicio.

| Operandos/operacion | Resultado seleccionado |
| --- | --- |
| unnormal +/- infinito, o infinito +/- unnormal | Infinito con el signo de la fila de suma/resta |
| unnormal * infinito, ambos ordenes | Infinito, XOR de signos |
| unnormal / infinito | Cero verdadero, XOR de signos |
| infinito / unnormal | I por divisor unnormal, antes de aplicar la fila generica |
| unnormal * cero verdadero, ambos ordenes | Cero verdadero, XOR de signos |
| unnormal / cero verdadero | Z e infinito, XOR de signos |
| cero verdadero / unnormal | I por divisor unnormal |

Las filas add/sub con cero siguen al nucleo finito existente, incluido el
dominio PC64 exacto ya implementado. No se inventa otra normalizacion ni PC.
Con I/Z sin mascara no se escribe ni se hace pop; con mascara se publica la
respuesta especial y el pop correspondiente. No se genera P/U/O por el hecho
de usar un unnormal diminuto con un infinito o producir un cero exacto.

Un denormal short/long de memoria conserva su marcador D separado al
convertirse en unnormal. D sin mascara detiene la ejecucion/publicacion antes
del nuevo camino; con D enmascarada, una respuesta especial sin I/Z conserva D.
La politica anterior de I por divisor denormal conserva sus banderas.
Dividendo denormal de memoria / cero con D enmascarada sigue fuera de
cobertura: la acumulacion D/Z necesita observacion original. No se publica
resultado ni se inventan banderas en ese caso; D sin mascara conserva su trap.
No se amplian denormales temporales crudos como si fueran unnormals valid.

## Implementacion y evidencia

Cambian dos RTL: `palim8087_arithmetic_special.sv` admite un dominio acotado
usando las filas especiales existentes, y `palim8087_numeric_slice.sv` conserva
D de memoria en las respuestas especiales exitosas. No cambian estados,
retardos, RAM, transporte, arbitraje, pines o acuses. La excepcion previa sigue
suprimiendo la escritura completa, metadata y pop bajo el contrato existente.

La referencia focalizada usa una tabla de operacion/signo con entradas de
clase conocida, independiente de los detectores y de la relajacion del guard
del RTL. Comprueba su concordancia con el modelo general. Se verifican:

- 100864 vectores de politica, incluidos todos los 63 numeros de ceros
  iniciales, exponentes1/16383/32766, dos significandos, signos, orden, IC/DM y
  la matriz anterior completa de clases/NaN/denormal/pseudo-cero.
- 6912 secuencias de registro con las18 formas add/sub/reversa/mul/div/indexada/pop,
  TOP circular, PC/RC capturados, mascaras I/Z, pausas, respuesta retenida y
  FNINIT durante lectura/escritura parcial del nuevo resultado especial.
- 8640 secuencias de memoria con cuatro formatos, operaciones/reversas,
  etiquetas y signos, mascaras I/D/Z, D retenida y D previa.
- Unidad exacta anterior rechazada y diez defectos deliberados detectados
  por assertion: admision, pseudo-cero, denormal crudo, prioridad del divisor,
  signo de cero, Z, signo de resta, perdida de D, admision D/Z sin cualificar
  y publicacion de excepcion previa.

El perfil de bytes reutiliza las8640 secuencias a traves del backend real del
proyecto: ultimo byte detenido y despues aceptado con retirada pausada,
esperas variadas y bases pares/impares con wrap20 bits. Comprueba banderas,
etiquetas, payload y TOP,18 fallos de lectura y22 cancelaciones en los cuatro
formatos. Cinco mutaciones y la politica anterior deben fallar; el modo
original del banco se conserva por defecto.

El auditor compara las referencias propias de la base con las actuales:
60640 entradas de politica antes no atendidas y172 diferencias en las12480
secuencias anteriores de memoria, exclusivamente del dominio nuevo. No es
un oraculo de chip; se mantiene intacto el inventario anterior de memoria y el
modelo racional de aritmetica finita. Regresiones complementarias, fuentes
congeladas, herramientas, logs y resultados se conservan bajo
`evidence/unnormal-special-*.json`. No hay nueva medida de area/MHz ni fit/STA
de una placa final, aun sin identificar.

## Campana DOS acumulativa

UZS agrega1536 entradas: LZ1/32/63, exponente1/16383, signos, orden,
infinito/cero, FADD/FSUB/FMUL/FDIV, IC y mascaras completas o I/Z sin mascara.
IEM queda puesto; cuerpo de dos bytes, sin WAIT, con captura/recuperacion
acotada del recolector existente. PC0/2/3 y RC se distribuyen por el inventario;
no se presenta como matriz cartesiana completa de todos los modos.
UZD agrega32 sondas de denormal short/long de memoria / ST0 cero con
mascaras D/Z variadas, signos e IEM1; recoge la combinacion aun excluida.
El plan comprueba los cuerpos compilados y rechaza once corrupciones.

Version `895BAAE52AB240DF`:23807 genericas mas1072 BCD,60 modulos/24879 filas. Se
preservan las22239 entradas anteriores y sus IDs/codigo/CRC/hash, y el BCD.
`build/unnormal-special-suite-final/P87DOS.zip` queda fuera de Git. No se ejecuta en
DOS real ni en el PCS86; el arnes sintetico intercepta toda FPU y prueba el
recolector, nunca resultados numericos originales. No se deducen relojes de las
demoras del arnes.

    python tools/check_unnormal_special.py --iverilog-bin PATH --output build/NEW
    python tools/audit_unnormal_special_delta.py --output build/NEW.json

Quedan aritmetica general unnormal, fronteras de PC/rango, trascendentes,
controles nativos pendientes e interfaz/tiempos originales. Esta ampliacion
no completa una candidata fiel del 8087.

Seguimiento: el auditor v2 fija la misma aritmetica finita original a ambos
lados para aislar estas172 diferencias de ampliaciones PC posteriores. Los
recibos v1 se conservan intactos.
