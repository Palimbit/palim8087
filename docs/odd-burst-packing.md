# Rafagas impares8086,2026-11-04

Seguimiento actual: [preparacion T4](odd-t4-preparation.md) reduce la cadencia
impar normal a4 CLK, con reservas y acuses separados. Las cifras5 y los recibos
de esta entrada describen la base de empaquetado previa a esa preparacion.

El camino normal de pines ya empaqueta los segmentos impares como **byte inicial,
palabras alineadas y byte final**. Por ejemplo, un store10 bytes ocupa6 ciclos
fisicos en lugar de10.8088 conserva su camino por bytes y8086 alineado conserva
el camino de preparacion en T4. No cambia el secuenciador numerico.

La fuente es Intel AP-113, febrero1981, p11, scan revisado en la fase anterior:
[original consultado](https://www.ardent-tool.com/CPU/docs/Intel/808x/8087/appnotes/AP-113.pdf).
Origen/custodia/SHA256: `docs/sources.json`, `evidence/fninit-edge-source-review.json`.
No se incorpora otra copia del manual ni codigo externo. El empaquetado esta
documentado; los resultados y cadencias siguientes son observaciones del RTL.

## Contrato y acuses

`pin_burst_bridge` selecciona y conserva el recorrido al empezar la sesion.
`pin_odd_bridge` conserva un byte de enlace entre palabras logicas. El maestro
acepta ahora descriptores de un byte ademas de su interfaz de palabras; una
palabra aislada impar del interfaz anterior sigue funcionando como dos ciclos.

Para escritura, el byte bajo puede aceptarse en staging como antes. Una palabra
fisica alineada contiene el byte alto actual y el byte bajo siguiente, este
ultimo autorizado por el preview del productor. Su final T4 permite el acuse
alto actual. El siguiente byte bajo se conserva con su direccion y se contrasta
con el productor; no se emite por segunda vez. No hay acuse alto por preparar,
anunciar, comenzar o capturar anticipadamente una transferencia.

Para lectura, el byte alto del ciclo alineado queda como byte bajo siguiente.
Cada palabra logica se entrega solo despues de completar el T4 que contiene su
byte alto. El preview de cabecera ensambla el bajo ya capturado y el alto actual;
autoriza validacion, nunca constituye un acuse. No se usa AD vivo para validar.

Los valores indefinidos de registros vacios no deben condicionar ready/valid:
FNSAVE puede transferir esos datos sin convertirlos en una decision desconocida
de control. Se conserva la comprobacion de discrepancias conocidas en staging.
Direccion y protocolo siguen siendo deterministas. No se afirma un valor
nativo determinado para el contenido de un registro vacio.

El ultimo ciclo fisico libera la necesidad de bus aunque el cliente retenga el
ultimo dato. Pop, restauracion e INIT posterior a FNSAVE siguen su ruta normal
tras los acuses. Cancelar borra el byte de enlace y la publicacion logica; la
politica de drenar el ciclo anunciado esperando READY permanece sin cualificar
como flanco original de FNINIT. La propiedad RQGT ajena sigue conservandose.

## Segmentos y cabecera FRSTOR

Se reutiliza la primera palabra observada de CPU en lecturas; no se vuelve a
leer ni cambia el formato de direccion20 bits. Los segmentos comienzan en la
primera direccion fisica pendiente, no necesariamente en el inicio del operando.
Wrap fffff->00000 conserva los bancos y el byte de enlace.

La barrera existente impide incluir el primer byte del payload en el ultimo
ciclo de cabecera. FRSTOR impar se divide por ello en dos segmentos. Esto
mantiene la validacion completa y evita lectura especulativa, sin atribuir a
Intel la politica de admision de imagenes malformadas del proyecto.

| Caso8086 impar | Ciclos anteriores | Ahora |
| --- | --- | --- |
| Escritura10 bytes |10 |6 |
| Escritura14 bytes |14 |8 |
| Escritura94 bytes |94 |48 |
| Lectura10 bytes, dos ya observados de CPU |8 |5 |
| FLDENV,12 bytes fisicos tras CPU |12 |7 |
| Cabecera FRSTOR rechazada,12 bytes fisicos |12 |7 |
| FRSTOR completo,12+80 bytes fisicos separados por admision |92 |48 |

Si falta permiso/dato de preview siguiente, se termina el segmento con un byte
y se puede iniciar otro. Esa recuperacion limitada evita inventar datos o
atravesar una barrera; no se certifica como empaquetado minimo del chip bajo
cualquier colision/fallo local. Los casos normales integrados cubiertos usan el
empaquetado compacto. La disponibilidad del productor sigue siendo necesaria.

## Verificacion

- Banco especifico:448 casos a8/12 flancos de servicio por CLK,329790 checks,
  longitudes2/4/6/8/10/14/94, lectura/escritura, normal/wrap, READY y pausas.
  Los casos cancelados arrancan ademas336 transferencias sin power reset.
  Ocho mutaciones fallan: ancho incorrecto, byte de enlace perdido, acuse alto
  precoz, barrera omitida, banco incorrecto y limpieza cancelada omitida.
- Decoder VCD separado del DUT:112 casos normales, direcciones/bancos y conteos
  exactos. Sin esperas ni pausas, el nuevo recorrido impar mide **5 CLK entre
  T1 consecutivos** en ambas relaciones de servicio. Reducir esa separacion
  requiere mas preparacion del productor; no se declara una cadencia nativa4/5.
- Banco completo:74 instrucciones de prueba por ancho,62941/84151 checks,
  17 rechazos/ancho con retorno1 CLK tras T4,38 mutaciones y lint8088 aprobado.
- FNINIT/WAIT/RQGT:152 casos,285940 checks,10 mutaciones. El caso de cancelacion
  tras anuncio observa ahora el anuncio publico real; no supone un numero fijo
  de relojes desde el ciclo anterior. Incluye FNSAVE con IRQ pendiente y datos
  indefinidos de registros vacios, sin INIT/pop antes del acuse final.
- RQGT:80 casos,9 mutaciones. Lint estricto:69 tops mas8088 en el banco de pines.

Los comparadores historicos congelados seleccionan explicitamente
`PACK_ODD_BURSTS=0` solo para reproducir sus antiguos conteos y cadencias:
143 intervalos a4 y17 retornos rechazados a1 por ancho;6 regresiones de
rendimiento y una de retorno detectadas. **No miden el camino impar nuevo**.
El valor por defecto del producto es1 y los bancos actual/especifico/colisiones
lo prueban sin override. Los recibos declaran ese perfil de comparacion.

    python tools/check_odd_bursts.py --iverilog-bin PATH --output build/NEW

Recibos nuevos `evidence/odd-burst-*.json`, snapshots/logs/ondas en build.
CI incluye el banco; no se declara ejecucion remota. Las regresiones numericas
internas sin cambios conservan sus resultados anteriores, no se vuelven a fechar.
Sin nueva sintesis, area, MHz, CPU/chip independiente ni validacion electrica.
Quedan el flanco FNINIT, FNDISI/BUSY, la cadencia impar y el resto de candidata.
