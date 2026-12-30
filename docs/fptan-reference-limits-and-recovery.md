# FPTAN: limites de E8087 y recuperacion del laboratorio

## Diferencias de pila observadas en software

La pareja privada E8087/E8087.LIB 1.3 sirve como referencia numerica del
dominio canonico ya contrastado. **No se adopta como gold de faltas de pila**.
El recibo `evidence/fptan-stack-discrepancies.json` caracteriza 1536 casos:
fuente normal/vacia, destino libre/ocupado, ocho TOP, tres PC, cuatro RC,
IM e IEM. PM permanece enmascarado. Pasan 9231 comprobaciones del instrumento.

Se cargan ocho normales positivos distintos, se rota TOP y se liberan los
tags correspondientes. FNSTENV captura el entorno anterior; como enmascara
excepciones, se recarga CW antes de FPTAN. FNSAVE posterior conserva los ocho
payloads en orden logico, que el instrumento convierte a indices fisicos.
No se ejecuta FSTP de una entrada vacia durante la captura. Los datos y CW
ocupan direcciones separadas; se verifica CW solicitado y observado.

| Estado anterior | E8087 observado |
| --- | --- |
| Normal, destino libre | Par del perfil numerico, P, push |
| Vacio, destino libre | X=1, Y=indefinido, I y P, push; tambien IM=0 |
| Destino ocupado, fuente normal o vacia | Sin I, sin push y sin alterar los ocho payloads |

Hay 96 entradas al manejador guest, exclusivamente durante FPTAN con fuente
vacia, destino libre, IM=0 e IEM=0. El manejador propio retorna mediante IRET
sin cambiar mascaras o registros. Son estados posteriores a su retorno.
La captura no cualifica IR/BUSY, CC, la respuesta al entrar al manejador,
tiempos ni el tratamiento de datos arbitrarios bajo tags vacios.

El comportamiento con destino ocupado difiere de la respuesta nativa
documentada en Intel Numerics Supplement S-79, ya registrada en
[redondeo y pila](rounding-tangent.md). La continuacion con IM=0 y fuente
vacia tampoco sustituye la clasificacion original de I anterior al calculo.
Por tanto **no se cambia RTL** para imitar esas salidas software. El caso
vacio/libre enmascarado sigue pendiente de evidencia nativa suficiente.
Los resultados numericos normales y las capturas de precision anteriores
conservan su alcance; no se convierten en una validacion global de excepciones.

## Recuperacion del camino opt-in

El nuevo banco `sim/fptan_recovery_tb.sv` usa las 48 referencias de medio
radian de la captura de precision anterior, cruzadas con ocho TOP. Comprueba
384 secuencias, con 121728 comprobaciones aprobadas:

- Tras P sin mascara, otro intento NEU queda bloqueado y no cambia punteros.
- FNDISI conserva la peticion pendiente; WAIT aplica la politica existente
  del control sobre IEM, y FNENI vuelve a exponer la peticion.
- FNCLEX detenido por pausa no actua antes de aceptar el comando. Tras
  aceptarlo limpia flags/pendiente y conserva CW, TOP, tags, punteros numericos
  y los ocho payloads. Dos FSTP posteriores extraen X/Y y vacian el par.
- Con P anterior enmascarada, FPTAN de +0 entrega X=1/Y=+0, no agrega una
  nueva excepcion, conserva P acumulada y permite limpiarla despues.

Se detectan cuatro mutaciones con el mensaje esperado: admision indebida de
NEU pendiente, WAIT oculto por IEM, perdida de P acumulada y CW reiniciado
por FNCLEX. El recibo `evidence/fptan-recovery.json` fija las fuentes, fixture,
comandos, herramientas y la captura numerica consumida.

Esto amplia la comprobacion de secuencias del laboratorio, no mide la
recuperacion fisica de un 8087. No cambia el parametro ordinario, el RTL,
las mascaras durante calculo ni la cobertura de contexto serializado.
La revision estatica de 38 configuraciones anterior sigue siendo la de las
mismas fuentes RTL; no se presenta como una nueva ejecucion en esta fase.

## Reproduccion y siguiente paso

```text
python tools/probe_fptan_stack.py --output build/fptan-stack-repeat.json
python tools/check_fptan_recovery.py --iverilog-bin <iverilog-bin> --runtime-bin <runtime-bin> --output build/fptan-recovery-repeat
```

El primer comando requiere los originales privados fijados y escaneados y
el motor entero controlado ya documentado. El segundo usa el recibo de
precision conservado, fuentes y herramientas propias; no ejecuta Intel.

P87ALL ya contiene FPTAN-stack-empty/full y occupied-push-sourceempty con
IM/PM, IEM=1 y captura bruta del estado. La entrega no necesita rehacerse
para observar las diferencias principales. Los 1536 casos software no son
1536 casos nuevos preparados en DOS, ni implican una cobertura fisica por
todos los TOP.

Quedan los especiales y dominios pendientes, vacio enmascarado con destino
libre, controles internos y contraste fisico/temporal. FPTAN sigue opt-in.
