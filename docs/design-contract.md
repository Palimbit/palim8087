# Contrato preliminar, 2026-10-27

Actualizacion de interfaz2026-11-03: [seguimiento CPU](cpu-tracking.md) por
eventos de bus/QS cualificados y reutilizacion de primera palabra implementados.
Muestreo fisico, fases, RQ/GT y ciclos siguen pendientes. El resto de este
documento conserva la propuesta y observaciones iniciales.

## Objetivo y decisiones pendientes

El objetivo es un 8087 para los cores FPGA de PCS 86, PC1512 y PC1640,
suficientemente rapido para ellos y extensible a otras maquinas.

Desde el 2026-10-29 el proyecto y su presupuesto de recursos abarcan solo el
8087. La interfaz propia del coprocesador sigue incluida; los cores de PC y sus adaptadores quedan fuera.

Se busca la fidelidad al 8087 original, incluidos tiempos, excepciones y
peculiaridades. Documentar fuentes y tiempos. La precision, excepciones y
tiempos no deben reducirse silenciosamente.

Como referencia fisica hay un Olivetti PCS 86 con coprocesador. Modelo,
revision y velocidad desconocidos; no se puede desmontar. Preparar futuras
mediciones mediante software sin exigir acceso al chip. Una medicion de
duracion no identifica por si sola la frecuencia ni la revision. Son datos
declarados, todavia sin medir. Se barajan 10 MHz o 2/3 de la CPU
(aproximadamente 6,67 MHz si la CPU funciona a 10 MHz). Ambas quedan como
hipotesis, no perfiles historicos confirmados. El contrato debe permitir
describir la relacion de relojes sin presuponer igualdad; la viabilidad y
sincronizacion del enlace se validaran.

La documentacion reunida del PCS86 ya advierte que Landmark/Check-It aportan
estimaciones y rendimiento equivalente, no una medicion electrica del reloj
8087. No resolver esta duda con el numero de MHz equivalente mostrado por esos programas.

## Propuesta de arquitectura, aun no implementada

- Estado arquitectonico y calculo separados del adaptador de maquina.
- Pila de ocho registros de formato extendido, etiquetas y control/estado,
  con semantica especifica del 8087 por documentar y probar.
- Conversiones y aritmetica por etapas; estudiar unidad iterativa para
  reducir area, midiendo su latencia antes de escoger la implementacion.
- Cobertura explicita de las operaciones trascendentes y BCD, redondeo,
  precision seleccionable, excepciones y formatos de memoria.
- Adaptadores de integracion que preserven orden de instrucciones,
  direccionamiento, transferencias de operandos, espera y senalizacion de error.
  Un puerto de comandos de laboratorio no sustituye al protocolo de la CPU.
- Cadencia visible parametrizable, preferiblemente derivada del reloj o
  habilitacion del sistema. Mantener la fase del sistema cuando sea necesaria;
  un generador fraccional con fluctuacion no demuestra equivalencia de reloj.
- La unidad debe terminar cada operacion dentro del presupuesto objetivo:
  anadir esperas no puede corregir una unidad que ya calcula demasiado lento.

## Inspeccion local de puntos de integracion (observado)

Solo lectura, sin importar fuentes. Revisiones observadas:

| Proyecto local | HEAD |
| --- | --- |
| fpgaMach / OlivettiPCS86 | 607221ad2ac55ab60577677b0b1715bb2119a2e2 |
| pc1512-fpga | ef1062d9183dbfd5e3a014cf1061da5f8662b917 |
| pc1640-fpga | 75e3089bcfac864fc622ab13fc0ef06a6b55fdbd |

Estas revisiones identifican HEAD, no una instantanea de posibles cambios
locales. No se certifica que sus arboles estuvieran limpios.

El README del PCS 86 menciona perfiles de CPU nominal de 10 MHz. El modulo
pc1640_core declara servicio de 48 MHz y CPU de 8 MHz. Son datos de las
implementaciones consultadas, no una validacion nueva del hardware historico
ni una especificacion confirmada del reloj del 8087.

La CPU propia del PC1640 tiene entrada test_busy, tratamiento de WAIT y ESC,
y una envoltura de modo maximo con estado de cola y arbitraje RQ/GT.
Esto ofrece puntos de conexion candidatos; no demuestra un enlace 8087
completo. Revisar flujo de cola, operandos y arbitraje antes de integrar.

El README actual del PC1640 declara una candidata SiDi de 21760/22320 LE
y 64/66 M9K. El margen anunciado de 560 LE impide asumir que el nuevo
coprocesador quepa sin una medicion del conjunto. No recortar funciones
historicas para forzar el ajuste. Las cifras no son mediciones de palim8087.

## Criterios para afirmar compatibilidad y velocidad

1. Especificacion trazable de instrucciones y diferencias propias del 8087.
2. Pruebas independientes de resultados, estado, etiquetas y excepciones,
   incluyendo casos limite; registrar procedencia y limitaciones del oraculo.
3. Pruebas RTL de orden, espera, acceso a memoria, arbitraje y reset.
4. Latencias por operacion y configuracion, incluidos accesos a memoria y
   concurrencia con CPU. Frecuencias iniciales candidatas de 8 y 10 MHz,
   pendientes de confirmar por maquina y variante.
5. Sintesis y ajuste con restricciones reales en cada destino elegido;
   separar area del bloque aislado y area/tiempos del core completo.
6. Prueba fisica por maquina/placa con resultados reproducibles.

La inspeccion inicial no satisface ninguno de estos criterios de cualificacion.
