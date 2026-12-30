# F2XM1: envolventes de reduccion sensible a precision

Las21 discrepancias PC3/RC0 siguen pendientes. Esta fase comprueba si los
datos PC2 anteriores admiten una explicacion mediante redondeos ordinarios
de la reduccion, permitiendo que cambien los factores. No se ajusta RTL a PC2.

## Familia matematica

Se mantienen los logaritmos ceil67 generados por el proyecto y la comparacion
estricta residual>logaritmo. Se permite redondear la entrada, cada resta tomada
y opcionalmente el logaritmo, en cualquier direccion y con precision variable
no inferior a24,53 o64 bits. La aritmetica es normalizada, sin limites de
exponente. No identifica tablas, precision o controles originales del8087.

Cada valor se representa por un intervalo racional cerrado. Para precision
minima p, floor_p(x) y ceil_p(x) encierran cualquier redondeo convencional a
precision>=p. La monotonia permite propagar los extremos de las restas.
Cuando los intervalos no deciden la comparacion, se conservan ambas ramas.
La rama no tomada acota residual<=log; la tomada conserva un extremo cero
cerrado aunque la comparacion sea estricta, ampliando conservadoramente el
conjunto. Las correlaciones perdidas pueden introducir posibilidades falsas,
pero no eliminar una ejecucion de esta familia.

Se obtiene un conjunto exterior de mascaras y residuos por argumento.
Para cada mascara se aplica la cota previa independiente de semilla:
gamma^(k+1)*(producto(1+2^-i)-1), gamma=1-2^-23. Se elige la menor cota entre
todas las mascaras admitidas. Como antes, esta reconstruccion supone semilla
no negativa, un redondeo correcto >=24 bits tras cada actualizacion compuesta
y otro al final; no cubre perdidas intermedias adicionales u otra aritmetica.

## Resultados sobre los28 testigos

| Precision minima de reduccion | PC2 normales excluidos con tabla fija | PC2 normales excluidos con tabla tambien redondeada |
| --- | ---: | ---: |
| 24 | 8 | 8 |
| 53 | 10 | 10 |
| 64 | 10 | 10 |

No aparecen exclusiones PC0 o PC3 por esta cota; eso no valida esos caminos.
Los dos argumentos PC2 con salida no normal se mantienen separados y no se
usan como valores normales en la comparacion. La tabla cuenta argumentos
RC0, no las cuatro repeticiones RC ni hechos del chip.

Permitir cambios de factores por redondeos convencionales de53 bits no evita
las diez exclusiones anteriores. Incluso la familia mas amplia de24 bits deja
ocho. Por tanto, estos datos PC2 no bastan para deducir una precision menor
en J14 o una correccion simple de semilla/reduccion. Quedan fuera de alcance
otras tablas, escalas, perdidas intermedias o particularidades del software.
No se demuestra que el silicio tenga esos resultados ni que E8087 este mal.

## Comprobacion y continuidad

tools/check_f2xm1_reduction_enclosures.py --output build/NUEVO reproduce
las seis familias.6048 ejecuciones deterministas con redondeos independientes
de entrada, tabla y resta quedan incluidas en las envolventes. El mayor
conjunto tiene dos mascaras. El recibo evidence/f2xm1-reduction-enclosures.json
conserva mascaras, intervalos, exclusiones, fuentes LF y las dos entradas.
La derivacion de intervalos justifica la cobertura; los testigos finitos
contrastan su implementacion, no enumeran todas las elecciones de redondeo.

No se realizan nuevas capturas, fuentes externas, cambios de tablas,
simulaciones/sintesis RTL o modificaciones de ISA/tiempos. La campana actual
ya cubre estos28 argumentos y sus doce CW; sus seis archivos se verifican.
Sin otra entrega, borrados o solicitud de preparar hardware.

Se mantiene PC2 como diagnostico no cualificado y se vuelve al foco principal:
las21 discrepancias PC3/RC0 y los testigos de factor aislado. No se selecciona
un perfil por imitar las anomalias de precision reducida del software.
