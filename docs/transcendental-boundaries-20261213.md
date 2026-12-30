# Dominio de los logaritmos y fronteras de FPTAN

## FYL2X y FYL2XP1

El perfil experimental cubre el dominio normal documentado de los dos
logaritmos para PC24, PC53, PC64 y los cuatro modos de redondeo. La
ruta de [desbordamiento de FYL2X](fyl2x-overflow.md) completa la escala
del multiplicador normal. Las extensiones con cero se documentan en
[logaritmos con multiplicador cero](log-zero-multiplier.md).

Las secciones S-37 y S-38 de los manuales de Intel especifican un X normal
positivo para FYL2X y un X normal tal que 0 < |X| < 1 − √2/2 para
FYL2XP1. Y puede ser normal de ambos signos o cero. La regla común de
las trascendentes excluye desnormalizados, no normalizados, infinitos
y NaN y describe un resultado indefinido para los operandos inválidos
o fuera del dominio. Esto deja como preguntas independientes el
comportamiento real de los formatos excluidos y el de las etiquetas vacías.
[Manual iAPX 86, 88 de agosto de 1981](https://manuals.plus/m/4f47d7ff57d4906deb323c86d1672e0670c9e45e7570680c5282bcc4fba27c90) ·
[The 8086 Family User's Manual, Numerics Supplement, edición de julio de 1980](https://mark-ogden.uk/files/intel/publications/).

El sondeo archivado de E8087 1.3 verificó CW, SW, etiquetas y pila antes de la
instrucción en 696 casos y observó 18 entradas al manejador. Registra
respuestas peculiares como un resultado finito para FYL2X con X infinito.
Se reservan 360 recetas para el chip, 180 por instrucción, como
observaciones diagnósticas. La selección conserva todos los pares con
ambos operandos positivos y las cuatro palabras de control, ambas
variaciones de signo individual con todas las máscaras activas y
cualquier caso que entró al manejador. FRSTOR restituye los diez bytes
originales, TOP=6, C1=1 y las etiquetas. Cada receta conserva el estado
observado en el emulador y deja por recoger el del chip original.

## FPTAN

Se capturaron 1.698 casos de E8087 1.3 en 600 ángulos. Hay 281 palabras
de ángulo fuera de las campañas anteriores del productor y 1.668 pares
ángulo/CW fuera de las capturas previas de PC/RC. El plan incluye
vecinos de umbral de las rotaciones, la transición entre reducción por
giros y producto corto, el límite de copia diminuta y los seis valores
normales más altos hasta la representación inferior a π/4. Se observan
los dos resultados mediante FNSAVE y se comprueba P, TOP, etiquetas y
las 183 entradas al manejador en los casos correspondientes.

Las 1.698 palabras dobles coinciden con el perfil numérico existente.
El productor RTL pasa 1.054.294 comprobaciones y detecta 12 mutaciones.
El secuenciador pasa 19.728 vectores con los ocho valores de TOP, con
4.580.682 comprobaciones. Se verifican el orden de las dos escrituras,
la publicación de P, las pausas, la retención del acuse y FNINIT. Pasan
también ambas regresiones ordinarias y 74 perfiles de Verilator.

En pines pasan 308 escenarios en cada uno de los ocho perfiles de bus,
2.464 recorridos y 171.248 ciclos en total. Se verifica FRSTOR, la
fase final de la pareja X/Y y las excepciones. Todos devuelven RQ/GT un
reloj externo después de T4 y conservan cuatro relojes entre ciclos sin
espera. Los modelos combinan 8086/8088 a 8/10 MHz externos con 48/50 MHz
de servicio.

Para el PCS 86 se reservan 125 recetas FPTAN y se localizan 58 casos
equivalentes en P87ALL. Los formatos fuera de dominio, pila vacía con
I enmascarada y destino libre, precisión interna y tiempos nativos siguen
pendientes de medir en el 8087 original.

La fase modifica herramientas y bancos de prueba. El ajuste aislado
de MiSTer de la revisión anterior sigue siendo la medida disponible.
La próxima tarea de implementación del plan es F2XM1, con las zonas
excluidas de subdesbordamiento y el campo C1 ambiguo.

## Reproducción

Con las salidas en un directorio propio y las herramientas locales ya
instaladas, `tools/probe_fptan_boundaries.py --output <captura>` repite la
observación de E8087 1.3. Pasar su `result.json` como
`--boundary-observations` a los bancos de productor y secuenciador, o como
`--fptan-boundary` a `tools/check_transcendental_pins.py`. El recibo fija
los comandos, las fuentes y los relojes de cada perfil.

[Recibo técnico](../evidence/transcendental-boundaries-20261213.json) ·
[Plan físico](../evidence/transcendental-boundaries-physical-plan-20261213.json) ·
[Campaña DOS](pcs86-transcendental-campaign.md).
