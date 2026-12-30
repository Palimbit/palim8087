# Etapas internas registradas,2026-11-06

La medida del coprocesador aislado con pines digitales, sobre EP4CE55F23C8 y
puertos virtuales, localizo primero una ruta FSCALE de38,450 ns hasta RAM.
La instantanea base0a72e44 ajusto21223 LE/4716 registros/dos M9K y fallo48 MHz
con slow setup -17,225 ns. Es solo el8087 implementado, sin CPU ni perifericos;
las trascendentales generales desactivadas no estan incluidas.

FSCALE mantiene su API combinacional publica y sus ecuaciones. Las unidades
prepare/gradual/result comparten archivo familiar para conservar las recetas
existentes; solo se excluye el aviso de nombre de archivo de esos helpers,
conservando los demas avisos estrictos. El primer fallo de lint se conserva.
En el secuenciador, CONVERT convierte el factor y registra el exponente; una
segunda pasada registra GRS; SCALE_EXECUTE registra el resultado en transfer_data.
WRITE_REQUEST usa ese registro estable. Se conservan todos los estados numericos
anteriores; no se amplia su codificacion ni se agrega una solicitud RAM durante
preparacion. Son dos pasos habilitados internos adicionales, no relojes originales.
NaN, infinito, D/I, ZERO y EMPTY conservan sus prioridades y publicacion.

El primer ajuste con ese cambio dio21142 LE/4803 registros/dos M9K; slow setup
mejoro a -13,456 ns, y la ruta dominante paso a aritmetica/magnitude -> raw restore.
Esa respuesta exacta unnormal ahora usa UNNORMAL_RESTORE tras ROUND. Los bits
redondeados se retienen en el registro magnitude existente y la distancia se
registra. Una mascara de bits bajos sustituye el segundo desplazador inverso
para comprobar exactitud. Es un paso interno adicional solo para ese dominio;
los datos/flags/tag/precision y el rechazo de inexactos permanecen iguales.
La medida final se registra aparte, sin atribuirle los ajustes anteriores.

Los acuses y cambios de etiquetas/TOP siguen esperando las respuestas RAM.
Las etapas FSCALE se prueban pausadas sin lectura/escritura, con INIT antes de
publicar y nueva operacion tras la cancelacion. La bateria densa intercala49152
solicitudes sin INIT, datos vivos envenenados, tres fallos deliberados, abortos
en ALIGN/ADD/NORMALIZE/RANGE/ROUND/RESTORE, respuesta retenida y relevo en un flanco.
Son pruebas digitales del proyecto; no fijan tiempos del8087 ni presupuesto I/O.

Ver [recursos actuales](current-resources.md), los recibos de esta fase y la
[analisis de capturas](numeric-campaign-analysis.md). Sigue pendiente ISA general,
cualificacion fisica, adaptadores de maquinas y calendario original por operando.

El detector aritmetico de ceros iniciales se equilibra en seis decisiones y
conserva63 para cero/soloLSB. El checker leading_zero_balance audita64 particiones
simbolicas del modelo de decision y270401 vectores sobre el RTL previo/actual,
con tres fallos deliberados. Es una auditoria simbolica ligada a la forma de
fuente mas comparacion RTL, no una afirmacion de equivalencia formal HDL por
una herramienta independiente ni equivalencia con silicio8087.
