# Preparacion T4 de rafagas impares8086,2026-11-04

La siguiente transferencia impar ya puede anunciarse durante T4 y comenzar al
terminarlo: **4 CLK entre T1 consecutivos**, en lectura y escritura sin pausas
ni esperas. El empaquetado byte/palabras/byte permanece igual. Los acuses de la
transferencia actual siguen esperando al final de T4. Es una medida digital del
proyecto, no una cualificacion de latencia de instrucciones del8087 fisico.

Base de comparacion:9f52a67ff4630e770dd2fb0ff33f00979110b0d1. La
[fase de empaquetado](odd-burst-packing.md) conserva sus recibos anteriores.
Las fuentes Intel ya registradas no cambian; el circuito nuevo y sus bancos son
propios GPL-3.0-or-later. No se importa codigo, microprograma ni traza ajena.

## Reserva fisica y publicacion logica

El bridge reserva el siguiente descriptor (direccion, ancho byte/palabra,
sentido, datos, ultimo ciclo y metadatos logicos) antes del anuncio. El maestro
captura tambien prepare_byte; no cambia los datos del ciclo actual hasta su
final T4. Una reserva aceptada conserva disponible la ranura de respuesta actual
hasta ese final, salvo cancelacion. El anuncio posterior debe completarse aun
si despues llega cancelacion o se retira permiso para nuevos anuncios.

Se cubren cabeza->cuerpo, cuerpo->cuerpo, cuerpo->cola y la nueva cabeza despues
de una barrera validada. Al adoptar el descriptor preparado se comprueban base,
sentido, ultimo, continuidad del byte retenido y datos de escritura conocidos.
No se repite el ciclo ya emitido. El cliente puede conservar una palabra logica
mientras la siguiente respuesta fisica queda retenida; los datos anteriores no
se sobrescriben. Adoptar una cola ya terminada no vuelve a solicitar el bus.

El byte bajo de escritura conserva su contrato de staging. El acuse alto solo
se produce con la respuesta fisica tras T4. Lectura, pop, restauracion e INIT
posterior a FNSAVE conservan su confirmacion normal; reservar no adelanta esas
acciones. Las excepciones locales preparadas siguen retenidas hasta que se
retira la palabra anterior. Los datos indefinidos no gobiernan ready/valid.

## Productor y frontera de cabecera

El frontend proporciona metadatos de la segunda palabra futura, sin avanzar su
indice. Para operandos numericos se obtienen de la imagen ya capturada. FNSAVE
prepara lecturas internas de registros en dos ranuras, con una sola peticion RAM
pendiente. La segunda respuesta puede coincidir con la retirada actual o llegar
despues: se conserva con la nueva posicion correspondiente, sin perderla ni
pedir el mismo dato dos veces. Se inicia el primer lookahead durante la palabra5
del entorno para disponer del primer payload al preparar la palabra6.

FRSTOR conserva dos segmentos fisicos. Los metadatos de lectura hacen que el
ultimo byte de cabecera no incluya un byte de payload. Preparar la cabeza de
payload exige el veredicto registrado sobre la cabecera completa capturada.
No basta con que exista un preview. La retirada logica de HEADER sigue esperando
sus acuses. Una cabecera rechazada no autoriza esa reserva y retorna como antes.

Si el productor no dispone del dato, hay pausa o RQGT impide anuncio, se usa el
camino retenido/fallback. No se garantiza cuatro relojes bajo esas condiciones
ni se fuerza READY. El flanco original de aborto FNINIT sigue sin determinar.

## Comparacion de ondas

`check_odd_cadence.py` usa exactamente el mismo banco propio para ambas
revisiones:74 comandos congelados de la base mas una extension comun de INIT,
FRSTOR impar y FNSAVE impar. Son77 comandos/ancho, con fixtures identicos.
La extension es necesaria: los74 originales no incluian un FNSAVE94 impar.

El decoder usa pines publicos y marcadores del estimulo, sin estado del DUT.
Pausas de servicio y READY se clasifican aparte; conserva filas individuales y
hashes de VCD/decodificacion. Se comprueba misma secuencia de direcciones,
bancos, sentido, comandos y retornos.

| Medida del banco comun | Base9f52a67 | Actual |
| --- | --- | --- |
| Transiciones impares sin pausa/READY,8086 |101 a5 CLK,146 a6 CLK |247 a4 CLK |
| Lecturas dentro de esas transiciones |20 a5,146 a6 |166 a4 |
| Escrituras dentro de esas transiciones |81 a5 |81 a4 |
| Frontera FRSTOR impar sin pausa |6 CLK |4 CLK |
| Ciclos fisicos / leases8086 |509 /54 |509 /54 |
| Ciclos fisicos / leases8088 |958 /54 |958 /54 |

8088 conserva exactamente sus intervalos decodificados; los retornos tambien
coinciden por comando. La frontera FRSTOR pausada mide14 en ambas revisiones:
se conserva la pausa deliberada. El resultado5 de la fase anterior procedia del
banco directo; la comparacion integrada muestra tambien los intervalos6 que
introducia el secuenciador anterior. Ambos quedan a4 en los casos no pausados.

Cuatro variantes mas lentas pasan el banco funcional y preservan accesos y
retornos, pero el decoder detecta perdida de preparacion total, solo lecturas,
solo escrituras o la segunda reserva RAM. Esta ultima pierde39 intervalos de
FNSAVE; no se oculta bajo un caso que carezca de ese camino.

## Regresiones y limites

- Banco impar:784 casos a8/12 flancos de servicio por CLK,557142 checks y560
  reinicios de stream tras cancelar. Doce mutaciones fallan. Incluye cancelacion
  despues del anuncio de cabeza/cuerpo, retencion de dos resultados, cola ya
  terminada y retirada tardia de permiso de anuncio.
- Productor RAM:66881 checks, ocho TOP, productor rapido,624 coincidencias o
  cruces de segunda respuesta/retirada, error local0/7/39, pausas y cancelacion.
  Dos mutaciones especificas de esos cruces se agregan al banco de pines.
- Pines:74 comandos/ancho,58877/84151 checks,40 mutaciones,17 rechazos/ancho a1
  CLK tras T4, predicado completo de cabecera y lint8088.
- FNINIT/WAIT/RQGT:152 casos,283468 checks,10 mutaciones. FNSAVE pendiente y
  retirada final conservan BUSY/IRQ/CW hasta el acuse;80 casos RQGT y9 mutaciones.
- Regresiones de memoria, seguimiento CPU, contexto numerico y contexto por
  bytes pasan; las interfaces de laboratorio conservan valores por defecto y
  atan/observan las salidas nuevas. Lint estricto69 tops, sin nuevos waivers.
- Los comparadores historicos con PACK_ODD_BURSTS=0 siguen aprobados,143
  intervalos a4/ancho y17 rechazos a1/ancho,6 variantes lentas y una de retorno.
  La comparacion nueva anterior usa el empaquetado activado en ambas revisiones.

    python tools/check_odd_cadence.py --iverilog-bin PATH --output build/NEW

Recibos `evidence/odd-t4-*.json`; snapshots/logs/ondas en build. CI incorpora el
comparador, sin afirmar ejecucion remota. No nueva sintesis, area, MHz, CPU/chip
independiente ni prueba electrica. Quedan la cualificacion nativa de tiempos,
FNINIT, FNDISI/BUSY, reset/host y los pendientes ISA/numericos del estado global.
