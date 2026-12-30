# F2XM1: controles J14/FDIV y sensibilidad PC/RC

Las 21 discrepancias PC3/RC0 siguen abiertas. Esta fase agrega observaciones
software de los testigos preparados, sin seleccionar otra aproximacion RTL.

## Contraste de fuentes

La comparacion RAM del [listado Granite fijado](https://github.com/a-mcego/granite/blob/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt)
encuentra controles de entrada distintos entre J14 y FDIV, y distinta colocacion
de un control compartido. FDIV contiene una llamada explicita al ajuste de
precision y escritura de exponente que no aparecen en J14. Estas diferencias
impiden asignarles el mismo contrato completo solo por compartir primitivas.
No identifican por si mismas el efecto numerico de los controles opacos.

Los archivos actuales de main coinciden byte a byte con las versiones fijadas.
El intento de consultar commits por API devuelve403 por limite de peticiones;
se compara el contenido raw actual sin afirmar cual es el ultimo commit.
La busqueda mediante enlaces del autor lleva de nuevo a la documentacion
conocida, sin encontrar una semantica completa nueva de J14. Se registra la
exposicion al articulo FXCH durante la navegacion, sin adaptar su implementacion.
No se conserva ROM, listado, palabras de opcode o microprograma traducido.

## Capturas congeladas antes de consultar E8087

Se seleccionan los28 argumentos factorizados que ya tienen las doce
combinaciones PC0/2/3 y RC0..3 en la campana DOS actual. Incluyen las21
discrepancias y siete controles antes coincidentes. El plan, las fuentes y
entradas se fijan antes de ejecutar el cargador protegido existente.

Se obtienen336 observaciones. Las28 repeticiones PC3/RC0 coinciden con los
recibos anteriores. Doscientas respuestas difieren de esa base: el cambio
procede de PC. Ninguno de los28 argumentos varia entre los cuatro RC al
mantener PC, en esta muestra software concreta.

| PC | Observaciones | Argumentos diferentes de PC3 en RC0 | Respuestas fuera de la rejilla nominal | Exponente no cero sin bit entero |
| --- | ---: | ---: | ---: | ---: |
| 0, nominal24 | 112 | 25/28 | 88 | 0 |
| 2, nominal53 | 112 | 25/28 | 88 | 8 |
| 3, nominal64 | 112 | 0/28 | 0 | 0 |

El resultado no es un simple redondeo final a24/53 bits. Aplicar ese recorte
al resultado PC3 solo explica21/112 respuestas por cada PC reducido. Las
anomalias PC2 amplian las ya documentadas en la referencia inicial; no se
convierten en requisitos del chip. Esta captura tampoco observa directamente
los registros internos, ni identifica donde interviene PC en el algoritmo.

## Control independiente con FDIV

Se congela otra captura de doce peticiones para el FDIV14/5 positivo normal
que ya esta preparado en DOS, con las mismas combinaciones PC/RC. Las doce
coinciden con predicciones racionales propias de24/53/64 bits. RC produce dos
valores distintos en cada PC, como corresponde al caso elegido no exacto.

Esto comprueba el tratamiento de CW para este control en el banco software.
No certifica toda la biblioteca, la fidelidad fisica de F2XM1 o el retorno
interno J14. Permite distinguir el comportamiento observado de F2XM1 de
la aplicacion ordinaria de precision/RC en FDIV sin atribuir la diferencia
al hardware nativo.

## Verificacion, custodia y continuidad

Los probadores nuevos tools/probe_f2xm1_control_witnesses.py y
tools/probe_f2xm1_fdiv_control.py quedan congelados despues de sus capturas.
Los planes y originales de resultados permanecen en build/, sin objetos
privados nuevos. Se utiliza la pareja E8087 1.3 previamente escaneada y fijada,
bajo Unicorn entero, sin ejecutar x87 del anfitrion o leer aritmetica privada.

tools/check_f2xm1_control_witnesses.py reconstruye los SHA de ambos planes,
verifica sus fuentes/entradas, separa PC de RC, comprueba FDIV y cobertura DOS.
tools/audit_f2xm1_j14_fdiv_controls.py reproduce el contraste de fuentes sin
almacenar originales. Ambas aceptan --output build/NUEVO. Los cuatro recibos
en evidence/ son f2xm1-j14-fdiv-controls.json, f2xm1-control-witnesses.json,
f2xm1-fdiv-control.json y f2xm1-control-witness-analysis.json.

Las348 peticiones ya estan en la suite CFB3D7025E502433. Se verifican otra vez
sus seis archivos, que no cambian. No cambian RTL/ISA, tiempos, sintesis o los
recibos historicos ausentes.

Siguiente foco: contrastar la sensibilidad PC de los residuos emparejados con
la de los argumentos originales, sin asumir que la llamada externa al residuo
expone el estado interno. Resolver PC reducido no sustituye resolver las21
discrepancias PC3/RC0 ni su futura cualificacion fisica.
