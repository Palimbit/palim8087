# FPTAN: cero negativo en el camino experimental

FPTAN opt-in admite ahora ambos ceros canonicos. Para -0 conserva el signo
en Y, produce X=1, publica el tag cero de Y y no agrega I/P. No se cambia
el valor por defecto del parametro ni se declara cualificacion fisica.

## Evidencia de software

`tools/probe_fptan_zero.py` captura192 casos nuevos: signo2, PC3, RC4,
IM2, PM2 e IEM2. Cada caso parte de INIT87 y flags limpios, carga un cero
canonico y dispone de destino libre. Se captura entorno antes de extraer
X/Y. El manejador propio con IRET permanece instalado, pero no se llama.
Pasan975 comprobaciones de CW, X/Y, flags/TOP, tags y eventos.

El recibo `evidence/fptan-zero-observations.json` conserva la salida de la
pareja privada E8087/E8087.LIB1.3 fijada y escaneada. Se observa X=1,Y=entrada,
ninguna nueva excepcion, TOP6 y tag4FFF en todos los casos. No se demuestra
con esto la respuesta del chip, IRQ/IR fisico, operandos inconsistentes,
pila vacia/llena o todos los estados previos.

La lectura visual de S-37 ya corrigio el intervalo a0<=theta<=pi/4, pero
ese intervalo no se usa por si solo como prueba del signo de los resultados.
La seleccion concreta de -0 procede de estas observaciones software y se
mantiene dentro del perfil experimental. No se introduce una regla de
excepciones de una FPU posterior.

## Implementacion

El productor distingue cero por sus79 bits de magnitud y conserva el signo
en el resultado Y. En el secuenciador, la admision exige tag cero y magnitud
cero; la etiqueta de Y, la ausencia de P y el codigo de finalizacion usan
la misma magnitud. Asi -0 no se confunde con un angulo no nulo por su signo.

El wrapper de referencia propio agrega -0 sin modificar el candidato
numerico congelado. Siguen rechazados normales negativos, especiales y
tags/datos inconsistentes como diagnostico fuera de cobertura del
laboratorio. Eso no es una excepcion arquitectonica atribuida al chip.
El tratamiento documentado de faltas de pila permanece sin cambios.

## Pruebas

- Productor:7794 observaciones software,48900 vectores de contrato propios
  y62 rechazos:56756 vectores,910855 comprobaciones,12 fallos deliberados
  detectados. El nuevo fallo elimina el signo de Y para -0.
- Instruccion opt-in:6144 combinaciones,1427865 comprobaciones y siete
  fallos deliberados. La matriz nueva cruza los192 casos con ocho TOP;
  incluye IM/PM sin mascara e IEM. La nueva mutacion agrega P a -0 al
  comparar los80 bits en lugar de la magnitud.
- Recuperacion:384 secuencias,121728 comprobaciones y cuatro fallos. Se
  alternan +0/-0 en el tramo con P anterior enmascarada: no se agrega una
  nueva excepcion y no se borra P acumulada; Y conserva el signo.
- Pasan las dos regresiones ordinarias, tangent_stack_tb y numeric_slice_tb,
  y38 configuraciones de lint estricto.

El ensayo de rechazo antes ocupado por -0 pasa a un normal negativo para
seguir comprobando un rechazo real y recuperacion sin FNINIT. Los recibos
de productor, instruccion, recuperacion y lint se publican por separado
como `evidence/fptan-zero-*.json`, con fuentes, entradas, comandos y hashes.
Las cifras son de esta ejecucion, no una suma de recibos anteriores.

## Reproduccion y pendientes

```text
python tools/probe_fptan_zero.py --output build/zero-repeat.json
python tools/check_fptan_software_profile_rtl.py --iverilog-bin <iverilog-bin> --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --zero-observations build/zero-repeat.json --output build/zero-profile-repeat
python tools/check_fptan_numeric_slice.py --iverilog-bin <iverilog-bin> --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --observations evidence/fptan-precision-observations.json --tiny-observations evidence/fptan-tiny-observations.json --zero-observations build/zero-repeat.json --output build/zero-instruction-repeat
```

El primer comando requiere los originales privados y el entorno entero
controlado; los otros consumen datos retenidos y codigo propio. No se
redistribuyen Intel ni ROM, microcodigo o algoritmos del binario.

P87ALL ya contiene los casos FPTAN-zero-sign0/1 con RC y P sin mascara.
La entrega conserva sus bytes; no se afirma que incluya toda esta nueva
matriz IM/PM/IEM/PC/TOP. La antigua anotacion fuera de dominio de esos casos
no sustituye la correccion documental ni cualifica signos fisicos.

Siguen pendientes especiales, vacio enmascarado con destino libre, controles
y contexto completos, contraste nativo y tiempos. E8087 sigue excluido
como gold de faltas de pila. No se mide ocupacion o frecuencia en esta fase.
