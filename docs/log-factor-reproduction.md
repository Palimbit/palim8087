# Factores de FYL2X y FYL2XP1: cómo repetir las pruebas

Notas del 2026-12-12. Se buscaba reproducir los dos testigos PC64 y el rango
−15 a −3 antes de ampliar el RTL. La regla y sus límites están en
[log-factor-reduction.md](log-factor-reduction.md), y las huellas en el
[recibo](../evidence/log-factor-20261212.json).

La escala fija −16 resolvió la mayor parte del error en PC24 y PC53.
Al imponer una rejilla normalizada de 67 bits quedaron resultados
incompatibles. Conservar el acarreo dejó 13 palabras distintas en
4.296 entradas históricas. Las 13 desaparecieron conservando el bit
adicional al aceptar el primer factor por encima del exponente inicial.
Los dos cambios se sometieron a controles negativos en el RTL. Pasaron
las 1.977 predicciones independientes, los 6.273 vectores por C1, los
4.088 productos adaptativos y 96 cancelaciones. Los 16 perfiles de
pines suman 253.536 ciclos. Los tiempos originales quedan por medir.

## Reproducción

Hace falta un directorio de salida nuevo, PYTHONPATH con `tools` y
`verification`, y los objetos de E8087 1.3, que no se distribuyen aquí.
En los comandos, O es la salida, IV el directorio de Icarus y PREV la
salida de la fase anterior, `palim8087-log-offset-20261212`. Los cuatro
bancos previos se localizan por las huellas de
`evidence/log-pseudodivision-research-20261201.json`.

```text
python -B tools/probe_log_factor_grid.py --output O/grid-repeat
python -B tools/probe_log_factor_grid.py --carry --output O/carry
python -B tools/probe_log_factor_holdout.py --output O/holdout
python -B tools/check_log_factors.py --reference O/holdout/result.json --output O/sequencer --iverilog-bin IV
python -B tools/check_log_factor_grid.py --grid O/grid-repeat/result.json --carry O/carry/result.json --holdout O/holdout/result.json --previous-rows PREV/sequencer/rows.json --output O/grid-rtl --iverilog-bin IV
python -B tools/check_log_tiny_cancel.py --factors --reference O/holdout/result.json --output O/cancel --iverilog-bin IV
python -B tools/check_round_c1_pins.py --log-tiny-full --log-factors --log-operation fyl2x --sequencer O/sequencer/result.json --output O/pins-fyl2x --iverilog-bin IV --workers 2 --timeout-s 600
python -B tools/check_round_c1_pins.py --log-tiny-full --log-factors --log-operation fyl2xp1 --sequencer O/sequencer/result.json --output O/pins-fyl2xp1 --iverilog-bin IV --workers 2 --timeout-s 600
python -B tools/plan_log_tiny_normal_physical.py --factors --reference O/holdout/result.json --output O/plan-replay.json
iverilog -g2012 -s log_factor_admission_tb -o O/test.vvp rtl/palim8087_round.sv rtl/palim8087_transcendental_product.sv rtl/experimental/palim8087_log_pc53.sv sim/log_factor_admission_tb.sv
vvp O/test.vvp
python -B tools/measure_current_resources.py --output O/mister-48 --quartus-bin <quartus-bin> --device 5CSEBA6U23I7 --fit --service-mhz 48 --experimental-f2xm1-general --experimental-f2xm1-general-pc0 --experimental-f2xm1-general-pc53 --experimental-fptan --experimental-fyl2x-power-two --experimental-fpatan-tiny --experimental-fpatan-reduced-short --experimental-fpatan-pc24-middle --experimental-fpatan-pc64-general --experimental-fpatan-reduced-underflow --experimental-fpatan-zero-y --experimental-fpatan-signed --experimental-fpatan-raw-special --experimental-fpatan-no-rotation --experimental-fpatan-reduced-vectoring --experimental-fpatan-pc64-vectoring --experimental-fpatan-sub33 --experimental-fpatan-pc64-gap33 --experimental-log-zero-multiplier --experimental-log-pc53 --experimental-log-precisions 13 --experimental-log-tiny-full --experimental-fbstp-fractional --experimental-round-c1 --experimental-log-factors
```

El primer lote adaptativo se repitió al añadir el modo carry. Cambió
la huella del ejecutor y se conservaron todas las observaciones.
Los parámetros del ajuste y las trazas de los pines quedan en el recibo.
El ajuste aislado a 48 MHz da 20.412 ALM, 10.469 registros, 2 M10K y
+0,523 ns de setup slow. No hubo prueba en placa.
