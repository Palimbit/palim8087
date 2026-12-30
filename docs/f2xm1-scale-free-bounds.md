# F2XM1: cota independiente de la escala de N/D

Los21 desacuerdos del perfil general siguen pendientes y no se cambia RTL.
Esta fase elimina una restriccion del analisis emparejado: ya no fija D al
valor del modelo para construir la envolvente. No agrega capturas software,
fuentes externas, pruebas fisicas o una nueva entrega DOS.

## Familia matematica y derivacion

Para x positivo y truncamiento normalizado a p bits, Qp(x) cumple:

`x*(1-2^(1-p)) <= Qp(x) <= x`

La unidad descartada es 2^(e-p+1), con 2^e <= x. Por ello la perdida relativa
esta acotada por 2^(1-p), independientemente del exponente de x. No es una
hipotesis sobre la precision del8087: es una propiedad del cuantizador propio.
Se trata de un modelo normalizado sin limites de exponente o excepciones.

Para y=N/D y D positivo, una reconstruccion de factor i produce antes del
truncamiento g(y)=(1+2^-i)*y+2^-i. Entonces el nuevo cociente pertenece a:

`[g(y)*(1-2^(1-p)), g(y)]`

La relacion vale para cualquier D positivo y cualquier reescalado exacto comun
de N,D antes de cada paso. Admitimos incluso que la escala comun cambie entre
pasos, porque se conserva el cociente. El redondeo adicional de esa transferencia,
otra reduccion, otro estado de semilla o aritmetica diferente quedan fuera.

Se propaga la celda RNE64 cerrada del resultado externo de cada residuo, como
en la fase anterior, por440 secuencias. La misma advertencia sigue vigente:
no se ha demostrado que la semilla interna comparta esa celda externa. En los
residuos diminutos ademas hay una diferencia de camino/RC ya observada.

## Resultado de las envolventes

| Precision minima p por paso | Casos excluidos |
| --- | ---: |
|64..67|0|
|68|3|
|69|12|
|70|22|
|71..72|27|

Una interseccion no vacia solo significa que esta cota exterior no excluye el
caso. No prueba que exista una ejecucion con ese resultado, y no selecciona p.
Los casos excluidos a precision alta pueden incluir otros argumentos ademas
de los21 fallos del perfil actual. No se elige precision por esta tabla.

Los tres excluidos a68 son argumentos ya conocidos:

- 3FF5DBB958D84A513DC5: residuo ordinario; factores10,13,14.
- 3FFDB1509BD9D19860B6: residuo ordinario; factores2,6,10,12,13,15,16.
- 3FF7B84E236BD563BA5C: residuo diminuto; solo factor8.

Como una precision mayor solo estrecha esta envolvente, tambien quedan
excluidos si cada paso tiene cualquier precision >=68. Esta conclusion ya no
se puede evitar escogiendo otra escala positiva comun de N/D, dentro de las
hipotesis descritas. Sigue sin ser una conclusion sobre el silicio original.

Para localizar la restriccion, se permite UN SOLO paso a67 y los restantes a68.
En cada uno de estos tres casos, la envolvente solo deja de excluir cuando
ese paso es el ultimo factor tomado:10,2 y8 respectivamente. No se demuestra
que ese control reproduzca el dato ni que sea necesario si se cambian otras
operaciones. Se conservan las celdas necesarias de cociente y sus separaciones
racionales para revisar el margen, sin transformarlas en constantes de ajuste.

45.954 comprobaciones racionales verifican el error local con escalas comunes
variables;11.880 verifican la inclusion de estados interiores y1.760 el anidado
de cotas:59.594 en total. La derivacion explica la validez para todos los D;
los testigos ejecutados contrastan implementacion, no enumeran los reales.

## Ensayo directo de la transferencia final

Se ensayan60 perfiles propios, sin cambiar la semilla: escalas comunes exactas
1,3,1/3; pasos previos floor68; ultimo factor a64..68 con floor/nearest/ceil/odd.
Los26.400 contrastes de identidad confirman que escalar ambos operandos no
cambia el cociente inicial. Ninguna variante mejora419/440. El mejor sigue
siendo escala1 y floor68, el perfil anterior con21 fallos. No se adopta una
precision por no quedar excluida en la cota; el ensayo directo no la valida.
Las escalas son hipotesis algebraicas, no controles originales decodificados.

## Cobertura y custodia

La campana actual CFB3D7025E502433 ya contiene los440 originales y sus430
residuos en PC3/RC0, ademas de la matriz PC/RC de residuos preparada antes.
Se verifican sus seis archivos de entrega, incluidos ambos transportes de
720KB, y su manifest. Sigue siendo una sola recogida tras reunir los archivos
en disco duro.

La auditoria actual encuentra32 archivos no disponibles de ocho entregas
antiguas, todas de20261031. No se cuentan como verificados ni se reescriben los
recibos historicos que los verificaron en su dia. Se pueden verificar26
archivos disponibles de seis entregas, incluida la actual completa. Las fuentes
y evidencias Git permanecen, y la campana acumulativa conserva los casos
anteriores.

Los recibos evidence/f2xm1-scale-free-bounds.json,
f2xm1-final-scaled-transfer.json y f2xm1-scale-free-campaign-coverage.json
registran resultados, fuentes y limites. Herramientas homonimas en tools/ con
--output build/NUEVO. El recibo de cobertura distingue disponibilidad historica
de integridad actual; no es una aprobacion numerica del hardware.

Siguiente foco: transporte final de numerador y GRS con los dos testigos
ordinarios, contemplando perdida de campos o un camino distinto a la recurrencia
supuestamente normalizada. Los21 no se declaran resueltos y la ISA sigue igual.
