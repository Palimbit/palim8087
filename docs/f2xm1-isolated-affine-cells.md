# F2XM1: correcciones afines en los factores aislados

Las21 discrepancias PC3/RC0 siguen abiertas. Esta fase vuelve a los134 casos
con un solo factor bajo el reductor propio, incluidos los que ya coinciden.
No cambia semilla, D, logaritmos, RTL o ISA.

## Celdas inversas exactas

Se conserva N=RNE64(residuo), el D corto previo y el empaquetado final RNE64.
Para un indice se permite sustituir el paso por floor68(a*N+b*D), con a,b
reales arbitrarios. La propuesta matematica ordinaria tiene a=1+2^-i,b=2^-i.
Esta libertad es una herramienta de diagnostico, no una descripcion del chip.

La celda cerrada del resultado esperado [L,U] impone que el numerador
cuantizado pertenezca a [L*D,U*D]. Se calcula F=ceil68(L*D), H=floor68(U*D).
El valor anterior a floor68 necesita estar entre F y el sucesor68 de H.
Se conserva cerrado el extremo superior para obtener una condicion necesaria
conservadora, tambien en empates. Ningun caso pierde su celda por falta de
un valor representable. El cuantizador es normalizado y sin limites de exponente.

Dividiendo por D, cada observacion da una franja:

`l_j <= a*y_j+b <= u_j`, con y_j=N_j/D_j.

La eliminacion de b exige para cada pareja j,k:

`a*(y_k-y_j) <= u_k-l_j`.

Estas desigualdades producen limites racionales inferiores/superiores de a.
Una interseccion vacia excluye todos los a,b reales, sin limitar la busqueda
a unas precisiones, mascaras o desplazamientos enteros. Las celdas exteriores
no vacias no bastan para identificar un control original.

## Una correccion comun no sirve

Se contrasta tambien la familia N'=floor68(N+2^-i*(g*N+h*D)), con un mismo
par real g,h para todos los indices. Incluye modificar uniformemente las
ganancias de los dos terminos desplazados; g=h=1 es el paso ordinario.

La familia comun es imposible bajo estas hipotesis. Cuatro testigos bastan:

- 3FF0B8A9828017257231
- 3FF1D09F8AE8F6F13CA8
- 3FF2B8A7588FD29B1BAE
- 3FF7B84E236BD563BA5C

El recibo guarda sus celdas y las parejas que imponen limites incompatibles.
El certificado se vuelve a comprobar usando solo esos cuatro argumentos.
No demuestra que la semilla o D sean correctos ni excluye operaciones con
redondeos intermedios, otras escalas, reducciones o estado dependiente del paso.

## Lo que no se excluye

Permitiendo un par distinto a,b por indice, las quince intersecciones son
no vacias. Un testigo interior por indice reproduce sus casos conocidos al
ejecutar el paso y empaquetar:134/134 en total. Son30 coeficientes reales
ajustados sobre la misma muestra, no una regla original, prueba independiente
o solucion para los casos con varios factores. No se integran ni se eligen
constantes de hardware a partir de ellos.

Esto distingue una exclusion demostrada de una familia uniforme de una
calibracion demasiado libre. El siguiente foco es la dependencia del paso y
del transporte de redondeo, manteniendo los cuatro testigos como restriccion.

## Verificacion y custodia

tools/check_f2xm1_isolated_affine_cells.py --output build/NUEVO reproduce el
estudio.402 puntos interiores verifican las celdas inversas, junto con las
comprobaciones de rejilla/sucesor y el certificado de exclusion. Las fuentes
congeladas de la captura se verifican antes del analisis. El recibo es
evidence/f2xm1-isolated-affine-cells.json; contiene14 huellas LF y una entrada.

Sin nuevas capturas, fuentes externas, cambios de tablas o pruebas RTL
repetidas. La campana DOS actual ya contiene los134 argumentos en PC3/RC0; se
verifican sus seis archivos, sin cambios.
