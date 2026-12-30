# F2XM1: interfaz de retorno y campos bajos separados

Las 21 discrepancias siguen abiertas. La nueva consulta acota el retorno de
J14, pero no proporciona una regla original suficiente para integrar F2XM1.
Los ensayos de campos separados tampoco mejoran el perfil actual.

## Evidencia de interfaz y limites

Se reconsultan en RAM los mismos activos Granite con revision, tamano y SHA-256
fijados. La [documentacion de operaciones](https://github.com/a-mcego/granite/blob/745f0a9c6d4fdfc1b5d6c41b6ae0d2a98a4be03d/tools/8087mc/bin/8087.md)
distingue la vista de fraccion/signo de la vista que incluye redondeo, pero deja
incompleta la semantica de los controles y J14. La [consulta de interfaz](../evidence/f2xm1-j14-interface.json)
registra solo metadatos agregados del listado fijado, no instrucciones copiadas.

El bloque tiene nueve palabras y seis llamadas directas, una desde F2XM1.
Su copia explicita desde el registro de cociente usa el selector0x12, diferente
del0x13 que la documentacion asocia a redondeo. No aparecen movimientos
explicitos a destinos de exponente ni llamadas anidadas. Estos son hechos
del listado consultado; no prueban ausencia de cambios internos en GRS o escala.

En particular, no se deduce que una copia de fraccion borre o conserve GRS.
Dos clases de control quedan sin semantica suficiente. La constante63 de
inicializacion tampoco demuestra precision64 o una latencia de63 ciclos.
La escala, anchura efectiva y vida de los campos bajos siguen sin cualificar.

No se conserva el original, una ROM o un microprograma traducido. Granite
declara GPL-3.0 para su repositorio; los derechos de ROM Intel siguen separados.
Se registra la exposicion historica y no se afirma un proceso clean-room sin
exposicion. El fallo inicial de la consulta web del listado se resuelve mediante
lectura HTTPS transitoria con verificacion de hash, sin descargarlo a un archivo.

## Ensayo de fraccion y campo bajo independientes

Se escriben hipotesis matematicas propias: un cociente escalar antes del bucle,
con N=RNE64(residuo) o residuo exacto y D corto desde RNE64 fijado. El retorno
es RNE64 o un patron67 con sticky; ambos conservan el empaquetado RNE64 inicial.
En cada paso se contrasta renovar, retener, borrar o acumular solo el bit bajo
del campo separado. Se ensayan anclajes normalizado/por factor y coordenadas
67/68 con 64 bits superiores. Cuatro bits bajos en la segunda coordenada no
significan cuatro bits de redondeo fisicos. Son 128 perfiles uniformes.

| Politica del campo bajo | Mejor coincidencia /440 |
| --- | ---: |
| Renovar desde el paso | 411 |
| Mantener el patron anterior | 185 |
| Borrar | 187 |
| Renovar y acumular sticky anterior | 407 |

Ninguna supera las419 coincidencias del perfil N/D actual. No se adopta el
retorno escalar previo al bucle ni una politica de retencion por este ajuste.
En los ensayos, mantener el patron no equivale a conservar una cola real exacta
cuando cambia la escala. Tratar sticky como bit aritmetico sigue siendo una
hipotesis sobre patrones, no una demostracion de semantica nativa de intervalos.

## Verificacion y siguiente paso

tools/audit_f2xm1_j14_interface.py reproduce11 grupos de comprobaciones de
metadatos con los dos activos fijados. tools/check_f2xm1_return_latches.py
contrasta1760 identidades RNE de entrada y54464 alineaciones contra Fraction.
Ambas herramientas aceptan --output build/NUEVO. Los recibos homonimos de
evidence/ fijan fuentes y entradas; el ensayo numerico conserva sus fallos.

No hay nuevas capturas E8087, pruebas fisicas, cambios RTL/ISA o sintesis.
La campana CFB3D7025E502433 y sus seis archivos actuales se verifican de nuevo:
los440 argumentos ya estan preparados en PC3/RC0, sin otra entrega DOS.

El siguiente foco son los controles implicitos que preparan y finalizan el
ayudante y su relacion con la escala del llamador. No basta la copia visible
de cociente para decidir que bits recibe el bucle. Siguen pendientes tambien
el contrato original de salida y los siete testigos de factor aislado.
