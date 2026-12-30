# FBSTP fraccionario experimental

La opción `EXPERIMENTAL_FBSTP_FRACTIONAL=1` admite fracciones normales
canónicas con etiqueta válida. La configuración ordinaria conserva la
conversión de [enteros BCD](bcd-stores.md). Los rechazos de
semienteros exactos se limitan al tramo de residuo descrito abajo.
Si la suma de 1/2 desborda los 18 dígitos se aplica la invalidez
documentada antes de evaluar el residuo. Los pseudoformatos y las etiquetas
incoherentes conservan la política documentada del conversor.

Intel describe un ajuste de 1/2 y truncamiento, diez bytes en memoria
y pop en S-31. S-45 enumera solamente inválida para esta conversión y
S-76 fija a unos el prefijo del indefinido. S-45 indica 520–540 relojes
originales más el cálculo de dirección efectiva. La nota 6.5 de
Intel iRMX 273472-001 recoge el resultado 11 para 11,5.
[Manual Intel de julio de 1980](https://www.pcjs.org/documents/manuals/intel/8087/) ·
[Notas Intel iRMX II](https://www.bitsavers.org/pdf/intel/iRMX/iRMX_II/).

## Reconstrucción del resultado software

1. Se suma exactamente 1/2 al valor absoluto en un formato fijo Q64.
2. Se obtiene `q = floor((|x| + 1/2) × 2^79 / 10^18)` mediante división
   serial. La suma que alcanza `10^18` marca I y aplica IM.
3. El primer paso decimal es `8 × (q + floor(q/4))`. Pierde los dos bits
   de la contribución desplazada. Los 17 pasos posteriores son
   exactos, porque en cada resto ya están a cero los tres bits bajos.
4. Se empaquetan los 18 dígitos y el signo. Los siete bits sobrantes del
   byte de signo valen cero para un resultado ordinario.

Se observaron 2.104 casos de redondeo, 2.704 alrededor de fronteras en
la nueva cuadrícula y 3.632 en una muestra independiente. La fórmula
reproduce las 48 fronteras medidas con pares extendidos adyacentes.
La muestra independiente dejó cuatro magnitudes en desacuerdo,
cada una con ambos signos. Una segunda prueba controló el residuo de
la división en 3.050 semienteros, con 789 desacuerdos entre los
exponentes 52 y 59 y ninguno en los exponentes menores de la muestra.
En todos se observa la magnitud aumentada en una unidad. Una nueva
muestra de 2.507 semienteros agrupa 279 residuos idénticos con
magnitudes muy distintas. Dentro de cada grupo todas las respuestas
toman la misma decisión. Para el exponente e entre 52 y 59, las
diferencias quedan en el primer 1/32 de la celda de cociente de
ancho 2^(e−46). Se comprueba al obtener el último bit de la
división binaria y se rechaza sólo esa zona. La regla protege la
zona donde se observan desacuerdos y conserva todos los casos
coincidentes medidos en el resto.
[Muestra independiente](../evidence/fbstp-fractional-software-summary.json) ·
[Barrido del residuo](../evidence/fbstp-modular-midpoints-summary.json) ·
[Residuos periódicos](../evidence/fbstp-periodic-cells-summary.json).

Un barrido independiente de 4.224 semienteros varía los seis bits
que preceden al residuo. Los 3.097 incrementos siguen en la misma
zona de exclusión. Cuatro combinaciones de exponente y residuo
muestran decisiones distintas con fases próximas. Otras 512 sondas
desplazan cada fase a ambos lados, con cambios en los mismos
tramos. Estos datos delimitan la investigación pendiente del
algoritmo y no amplían la hipótesis de la conversión.
[Residuos adyacentes y fases](../evidence/fbstp-adjacent-residues-summary.json).

## Acuses, cancelación y pruebas

El resultado válido ofrece diez bytes. Cuando la memoria termina de
aceptarlos, se publica el pop. I enmascarada ofrece el prefijo
`FFFF` con los 64 bits indefinidos elegidos a cero y sigue la misma
secuencia de retiro. I sin máscara conserva memoria, TOP y tags.
Un rechazo diagnóstico también los conserva y deja limpias las banderas.

- 14.099 vectores en el conversor y en el secuenciador, con 1.420.627 y
  395.045 comprobaciones. La muestra aporta 11.632 entradas admitidas
  distintas y 2.355 rechazos diagnósticos. Se ensayan ambos estados IM
  donde corresponde, pausas, datos congelados y cancelación durante
  cuatro fases. Las cinco alteraciones se detectan, incluido excluir de nuevo
  toda la banda de exponentes. La regresión ordinaria y el lint pasan.
  [Conversor y secuenciador](../evidence/fbstp-fractional-rtl.json).
- 736 escenarios de pines 8086/8088 a 8 y 10 MHz externos nominales,
  con reloj continuo y READY variable. Se observaron 55.132 ciclos de
  transferencia y 1.248 devoluciones RQ/GT un reloj después del último
  T4, con destinos pares e impares y envoltura de 20 bits. Se verifica
  que ni la escritura ni la supresión del destino adelantan el pop.
  [Pines](../evidence/fbstp-fractional-pins.json).

El ajuste de FBSTP con la protección ampliada pasa setup y hold en
los dos modelos internos del Cyclone V de MiSTer. Son 14.443 ALM a
48 MHz y 14.408 a 50 MHz, con dos M10K.
[Recursos y márgenes del 8087 aislado](current-resources.md).

El camino serial ordinario de una fracción tarda 100 pulsos de
servicio habilitados antes de ofrecer el resultado en el conversor.
La [ruta de cociente exacto](fbstp-midpoint-exact-20261213.md) admite
los semienteros de resto cero. Quedan resolver el tramo estrecho con
resto no nulo, contrastar el chip
físico y medir los calendarios originales de BUSY, RQ/GT y conversión. La [campaña única
de DOS](pcs86-transcendental-campaign.md) contiene ya las sondas BCD
y de fronteras que se pueden ejecutar junto al resto.
