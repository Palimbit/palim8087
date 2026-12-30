# Desbordamiento general de FYL2X

El perfil experimental `EXPERIMENTAL_LOG_FACTORS`, con
`EXPERIMENTAL_LOG_TINY_FULL` y la selección de PC24/53/64, admite X
normal positivo e Y normal en toda su escala. La ruta de potencias
de dos usa su opción previa. El nuevo productor mantiene el exponente
sesgado en 17 bits a través de la multiplicación y decide el
desbordamiento después del redondeo, incluido el acarreo del significando.

| Control observado en E8087 1.3 | Resultado del perfil | Flags |
| --- | --- | --- |
| OM=0 | Significando redondeado y exponente ajustado restando 6000h | O y P |
| OM=1, RC=0/3 | Infinito con el signo del producto | O y P |
| OM=1, redondeo dirigido hacia mayor magnitud | Infinito con el signo del producto | P |
| OM=1, redondeo dirigido hacia menor magnitud | Máximo finito en formato de 80 bits | P |

La publicación experimental de C1 conserva el incremento calculado por
el redondeador. El secuenciador recibe O y P junto al resultado, escribe
el destino, retira ST(0) y publica metadatos y acuse en la fase habitual.

## Validación

- 1.584 observaciones archivadas de E8087, con exponentes en la frontera
  del acarreo y con todas las escalas altas de Y. Coinciden resultado,
  etiqueta, estado y llamadas al manejador. El secuenciador repite los
  1.584 casos con publicación C1 habilitada y deshabilitada.
- Una mutación del ajuste del exponente por una unidad falla en el
  resultado. Pasan la regresión de 1.248 casos por C1, los 7.329 del
  tramo anterior y 48 cancelaciones FNINIT en doce contextos.
- Pasan 524.408 comprobaciones de admisión, 74 perfiles Verilator y
  1.488 escenarios de pines. Las ocho configuraciones totalizan
  103.416 ciclos simulados de 8086/8088 a 8/10 MHz externos y
  48/50 MHz internos. El retorno RQ/GT se conserva en T4+1 y la
  cadencia sin espera permanece en cuatro relojes.
- Ajuste aislado con puertos virtuales en MiSTer a 48 MHz. Se miden
  21.120 ALM, 10.527 registros, dos M10K y +1,513 ns de setup slow.

## Formatos especiales pendientes

Se ejecutó un sondeo de 696 combinaciones de FYL2X y FYL2XP1 con ceros,
NaN, infinitos, desnormalizados, formatos no canónicos y etiquetas
vacías. Se comprobó la imagen previa después de FRSTOR en las 696 y
se registraron 18 eventos del manejador. Algunas entradas producen
respuestas peculiares de E8087, como resultado normal en FYL2X con
X infinito o O en FYL2XP1 con X NaN. El sondeo queda como diagnóstico
de software. El [cierre del dominio documentado](transcendental-boundaries-20261213.md) describe las entradas que se reservan para el chip original.

[Recibo técnico](../evidence/fyl2x-overflow-20261213.json) ·
[Plan físico](../evidence/fyl2x-overflow-physical-plan-20261213.json).
