# F2XM1: base matematica y caracterizacion de E8087

La [ampliacion posterior de precisiones](f2xm1-precision-domain.md) agrega
otro perfil opt-in, manteniendo intacto el PC3 anterior. Los recibos y el
alcance de la fase descrita a continuacion se conservan como historicos.


El [productor diminuto experimental](f2xm1-tiny-envelope.md) ya contrasta
resultados unicos de una envolvente software y rechaza bits ambiguos. No
completa el dominio, las excepciones ni la instruccion F2XM1 del secuenciador.

F2XM1 empieza ahora con un instrumento numerico independiente y1488
observaciones software. **El productor RTL y la instruccion siguen
pendientes**: aun no se selecciona un perfil de redondeo original.
Las fuentes RTL, su ocupacion y la opcion experimental FPTAN no cambian.

## Documentacion y alcance

Intel Numerics Supplement julio1980, S-37, muestra0<=X<=1/2 y reemplazo
de ST(0) por2^X-1. S-58 enumera U/P y operandos sin comprobar. Su tabla da
500 clocks tipicos y310..630 de rango; son cifras documentales, no un
calendario implementado o medido en este proyecto.
[Manual Intel, S-37/S-58](https://ethw-images.s3.us-east-va.perf.cloud.ovh.us/ieee/2/2f/Intel_8086_family_users_numeric_supp.pdf).

Nave1983 explica las fases CORDIC y situa la cota relativa3*2^-64 en el
contexto de64 bits. No proporciona aqui todos los controles internos.
No se aplica esa cota a los modos reducidos como si fueran64 bits.
[Articulo, pp.222-225](https://ethw-images.s3.us-east-va.perf.cloud.ovh.us/ieee/8/8b/Nave_implenent_transcendental_algos_1983.pdf).

Se reconsultan los documentos registrados en RAM, con hashes fijados.
Se inspeccionan visualmente Intel S-17/S-18/S-37/S-58 y Nave222..225.
Se retiran diez imagenes generadas, incluidas dos que no se usaron para
revision visual. No se guarda ni redistribuye ningun PDF. El recibo es
`evidence/f2xm1-source-consultation.json`. No se importan constantes de ROM,
microprogramas, algoritmos aritmeticos del binario ni codigo externo.

## Oraculo matematico propio

`verification/f2xm1_reference.py` acota la funcion mediante enteros y
fracciones, sin float/libm o FPU anfitriona. No simula el algoritmo del chip:

1. Certifica ln(2) mediante la serie positiva2*atanh(1/3), con cota
   geometrica de la cola y dos palabras binarias que encierran la constante.
2. Acota (2^X-1)/X mediante Taylor positivo y redondeo entero hacia fuera.
   Asi evita restar dos numeros casi iguales y conserva el caso diminuto.
3. La cola se acota por dos veces el termino siguiente, pues la razon de
   terminos restantes es menor que1/2 en este dominio.
4. Empaqueta los extremos en64 bits, incluidos resultados subnormales, y
   solo decide el redondeo cuando ambos dan el mismo resultado. Si no,
   aumenta la precision del instrumento.

Los192 bits iniciales son del instrumento software, **no del datapath FPGA**.
Se comprueban517 propiedades sobre84 angulos: ancla exacta sqrt(2)-1,
identidad exponencial al duplicar, monotonia, refinamiento192->256,
vecinos dirigidos y cuantizacion en el limite normal/subnormal. Se detectan
tres fallos deliberados: ln(2) dividida por dos, cola omitida y flush a cero.
El signo de cero se conserva como convencion explicita de comparacion;
la matematica del valor cero no demuestra un signo fisico del resultado.

## Captura de fabricante software

`tools/probe_f2xm1_reference.py` fija la campana antes de consultar los
objetos privados E8087/E8087.LIB1.3.1488 casos,5968 controles de captura,
PC0/2/3 y RC0..3, extremos, minimos y64 muestras pseudoaleatorias.
Un subconjunto varia PM/IEM, con manejador propio de marcador/IRET; se
observan36 llamadas durante F2XM1. UM permanece enmascarada. Cada caso
parte de inicializacion, entrada canonica y flags limpios. No se cualifican
pila, especiales, IRQ/IR, entrada al manejador o recuperacion de U sin mascara.

Hallazgos del software, separados de hechos del chip:

- Los464 casos no cero con PC3 se mantienen por debajo de3*2^-64 relativo
  segun las cotas del instrumento; no es una prueba universal o nativa.
- Con PC3/RC0,106 de116 casos no cero coinciden con RNE matematico; diez
  devuelven el vecino inferior. Un redondeador matematico correcto no es
  por eso un sustituto automatico del perfil del 8087.
- PC reducido cambia los resultados y puede dejar bits bajos adicionales.
  Una simple cuantizacion final a24/53 bits no describe toda la captura.
- En256 casos PC2 aparece fraccion sin bit entero con exponente no cero,
  incluso con tag de valido. Es una observacion de E8087; no se declara
  un erratum o comportamiento del chip. Se registra como unnormal y se
  omite su distancia en vecinos canonicos. La comparacion numerica de esa
  palabra es solo la interpretacion algebraica de sus campos retenidos.
- Las banderas U/P tambien dependen de RC en algunos diminutos capturados;
  no se convierten en politica RTL nativa sin evidencia adicional.

Ejemplo PC2/RC0: entrada `3FEE8000000000000001`, salida
`3FED162E46D6F26B8B80`, tag `3FFF`; el RNE matematico certificado es
`3FEDB17236B7935C5DDC`. La diferencia motiva el ensayo fisico, no una
correccion especulativa del resultado ni del emulador.

`evidence/f2xm1-reference.json` conserva las observaciones;
`evidence/f2xm1-reference-analysis.json` las vuelve a analizar todas y
separa12 grupos PC/RC, flags y clases de salida. El primer instrumento
asumia ranking canonico para toda salida: se corrige esa suposicion, se
repite la captura completa y los1488 registros VM brutos se repiten
exactamente. No se presenta un contador de vecinos para unnormal.

## Campana PCS86 ampliada

La nueva entrega es `palim8087-pruebas-PCS86-20261031-F2XM1`, suite
**B0CA26E1543A45C0**:61 modulos y14387 filas. Conserva13291 casos genericos
anteriores y el programa BCD de1072 filas. Agrega24 casos de dos entradas
F2XM1 cruzadas con tres valores PC y cuatro RC: vecino de2^-17 y minimo normal. Estan en SPC
como sondas de control/resultado especial; no se mueven los casos TRN previos.
Todos estos nuevos casos llevan excepciones enmascaradas e IEM1, y no
incluyen un supuesto resultado del chip.
La conservacion de casos se refiere a sus entradas, secuencias, CW y captura;
los identificadores derivados y CRC pertenecen a la nueva suite.

El recolector compilado pasa la simulacion con todas las instrucciones FPU
interceptadas:14387 filas,61 modulos y ocho controles de fallos. El batch
se comprueba mediante su modelo acotado, no ejecutando COMMAND.COM. Pasan
tambien nueve pruebas del analizador. Dos construcciones producen el mismo
ZIP. La carpeta DOS ocupa728064 bytes contando FAT12 y sigue cabiendo en
un disquete de datos720KB; los resultados requieren el espacio ya indicado.

La entrega anterior conserva sus cuatro hashes. En la maquina hay que usar la
nueva completa y no mezclar modulos/manifiestos/SUITE.ID de versiones. El
recibo es `evidence/dos-campaign-f2xm1.json`. Estos24 ensayos no equivalen a
trasladar los1488 casos software a DOS.

## Reproduccion y siguiente paso

```text
python tools/probe_f2xm1_reference.py --output build/f2xm1-repeat.json
python tools/check_f2xm1_reference.py --observations build/f2xm1-repeat.json --output build/f2xm1-check-repeat
```

Siguiente: aislar controles/constantes y obtener un perfil experimental
F2XM1 sustentado, empezando por PC3 y separando las discrepancias PC2.
La igualdad de bits, las excepciones y los tiempos originales siguen
pendientes. No se habilita la instruccion por este trabajo matematico.
