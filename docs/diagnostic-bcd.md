# Diagnostico BCD del 8087 fisico

Para medir en la maquina conviene usar la [campana completa](diagnostic-suite.md) con
`P87ALL`: incluye este diagnostico y el resto de necesidades conocidas, con carpetas
de resultados nuevas y comprobacion de integridad/completitud.

La errata Intel iRMX 273472-001, apartado 6.5, corrige la descripcion de FBSTP:
el ajuste interno se aproxima a 0,5 pero no es exactamente 0,5; cita 11,5 que
se almacena como 11. La consulta actual es un extracto indexado del fabricante;
el PDF completo devolvio 502 y no se ha verificado visualmente. No basta con
implementar el redondeo de una FPU moderna o sumar exactamente 0,5.

Se ha preparado `diagnostics/probe_bcd.asm`, codigo original para 8086/8088 y
8087, ensamblado como `P87BCD.COM`. El programa reinicializa el coprocesador,
trabaja con excepciones enmascaradas y escribe solo en la salida estandar.
No crea archivos por su cuenta ni accede a puertos de hardware. Primero exige
que FNINIT/FNSTCW produzcan el patron de control esperado antes de usar WAIT.
Termina dejando el coprocesador reinicializado. No identifica revision ni mide
el reloj del chip.

## Ejecucion en el PCS86

1. Copiar `P87BCD.COM` a un disco o directorio accesible desde DOS del PCS86.
2. Desde DOS, ejecutar `P87BCD > P87BCD.TXT`.
3. Conservar `P87BCD.TXT` junto con una nota indicando que procede del PCS86
   real, la fecha y el DOS usado si se conoce. El chip no necesita desmontarse.

El resultado esperado es un texto con cabecera `PALIM8087_BCD_V1` y 1072 filas
para 134 casos. Hay valores positivos y negativos, semienteros y sus vecinos
inmediatos de 80 bits, cero, enteros grandes y clases especiales. Cada caso se
prueba con los cuatro RC, directamente y despues de FRNDINT. FNCLEX separa
las banderas del almacenamiento de las producidas por la preparacion.

Los campos `input80_be` y `bcd80_be` imprimen primero el byte mas significativo.
Se conserva el estado bruto sin asignar significado nuevo a campos reservados
o indeterminados. Si aparece el mensaje de inicializacion no detectada, no se
han ejecutado los casos y debe conservarse ese mensaje para revisar el enlace.

## Construccion y analisis reproducible

`python tools/build_8087_probe.py --nasm-bin <directorio-nasm>` produce el COM,
las tablas de casos, un listado, el desensamblado del codigo y `manifest.json`.
Ensambla dos veces y exige binarios identicos. Usa `CPU 8086`; no usa FNSTSW AX,
instrucciones posteriores de CPU ni supuestas extensiones de una FPU moderna.
El diagnostico se ha compilado y revisado estaticamente; aun no se ha ejecutado
en el PCS86. Las pruebas del analizador son expresamente sinteticas y no aportan
observaciones de silicio ni validacion dinamica del programa DOS.

Para analizar un archivo recibido:

```text
python tools/analyze_8087_probe.py P87BCD.TXT --manifest build/8087-probe/manifest.json --output build/pcs86-bcd/analysis.json --origin "PCS86 real; fecha y version de DOS"
```

Debe usarse el manifiesto de la misma construccion que genero el COM. El
analizador exige cabeceras, entradas, modos, unicidad y cobertura completa;
solo admite un log parcial con `--allow-incomplete` explicito. Registra hashes,
compara el ejemplo de 11,5, detecta dependencias de RC y contrasta la variante
pre-redondeada mediante aritmetica racional. El analizador v2 aplica la tabla
S-29 del escaneo de julio de 1980: compara todos los bits del BCD ordinario,
incluidos los ceros del byte de signo, y solo el prefijo 79:64 del indefinido.
Los otros 64 bits del indefinido no generan una falsa dependencia de RC.
Las discrepancias de prefijo/byte de signo se informan sin descartar el dato.

Un texto correcto no demuestra por si solo su procedencia fisica: el informe
retiene el origen declarado y no certifica automaticamente hardware, revision,
frecuencia ni equivalencia de palim8087. Los resultados originales deben
conservarse sin alteracion antes de derivar un modelo de redondeo.
