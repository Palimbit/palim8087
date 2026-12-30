# Preparacion literal integrada de X/Y

`experimental/palim8087_tangent_field_frontend` conecta por primera vez el
reductor matematico de palabras al producto exacto y al contrato de campos
de X mediante una **copia literal**, sin el empaquetador normalizado RNE64
del frontend anterior. El perfil previo se conserva; los controles reales
del 8087 siguen sin cualificar y FPTAN numerico no se habilita en la ISA.

## Camino y controles explicitos

El dominio es el mismo del reductor experimental: entrada80 positiva normal,
exponente -16..-1 y no mayor que el vecino inferior usado para pi/4. Las
constantes siguen generadas matematicamente; no son palabras de ROM nativa.

La cadena reduce a R en unidad 2^-82, copia s=R>>3 y calcula s*s con el
productor exacto de 128 bits existente. De ahi obtiene H y G/R/S por separado
y conecta el bloque square_x_fields con dos derechas de 16 posiciones. X se
almacena como fraccion64; sus tres campos resultantes de resta se conservan
solo como metadato y no se reintroducen en la fraccion copiada.

El estado bajo de la resta se pide explicitamente. Un control elige entre
usar el GRS calculado del producto o los tres bits dados por el llamador;
otro campo especifica los bits bajos de B y otro el acarreo. Son hipotesis
de entrada: no se selecciona ninguna por CW, por cercania matematica o como
comportamiento acreditado del chip.

La semilla Y usa la identidad exacta 3*s/2 en la misma escala, codificada
como palabra68 igual a 12*s. X tiene ancla 0 e Y -16. Esto constituye el
contrato aritmetico del perfil; no demuestra las mascaras y acciones ocultas
de la preparacion Y del 8087. El marco Y=0 se conserva cuando la copia de R
da s=0, en vez de intentar normalizarlo o rechazarlo.

Todas las entradas se capturan al aceptar la peticion. Hay pausa por enable,
respuesta retenida, drenaje con pausa e INIT que cancela padres e hijos.
La latencia del contrato admitido es pasos_del_reductor+42 flancos habilitados
tras captura, hasta 58; es una cuenta de servicio local, no tiempo 8087.
No se implementan pila, excepciones, punteros, dominio pequeno, tangente de
cero o protocolo fisico de la instruccion.

## Comprobacion

```text
python tools/check_tangent_field_frontend.py --iverilog-bin <iverilog-bin> --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --output build/tangent-field-frontend-verified-20261030
```

Pasan **9084 vectores y 734040 comprobaciones RTL**. Se recorren cuatro
configuraciones explicitas sobre todos los angulos retenidos y la matriz
completa de campos bajos sobre una copia no nula y una que queda a cero.
Se verifica INIT en cada corte de la cadena, incluidos hijos activos y
respuesta pendiente. El oraculo usa producto/division/resta enteros directos,
no simula las etapas RTL ni sus estados.

Se detectan siete fallos deliberados: insertar una unidad de normalizacion,
redondear la copia residual, leer el acarreo despues de captura, escala Y
incorrecta, reutilizar los campos bajos descartados de X, rechazar la copia
cero y usar XOR para sticky. Verilator estricto del nuevo top y de todos
los casos registrados pasa. No se repiten ni suman las pruebas de fases
anteriores ni se realiza sintesis o medida de ocupacion.

## Contraste matematico, separado de la prueba RTL

El nuevo certificado parte de ambas fracciones posibles de X, compartiendo
la semilla Y literal. Aplica reconstruccion con Fraction exacta y redondeo
RNE64 explicito de ambas coordenadas al final. En 1952 entradas, incluidas
las dos copias cero, el maximo error relativo observado en unidades 2^-64 es:

| Fraccion inicial X | Maximo observado, aproximado |
| --- | --- |
| C-Q | 1.640733 |
| C-Q-1 | 2.133578 |

Ambos extremos quedan por debajo del punto de control 3*2^-64 en estos
vectores. Eso no es una cota universal, no prueba el reconstruidor RTL ni
sus cuantizaciones y no acredita resultados originales. La incertidumbre
de bits permanece aunque ambos extremos sean precisos matematicamente.

Los recibos `evidence/tangent-field-frontend.json` y
`evidence/tangent-field-frontend-lint.json` fijan herramientas, codigo y
resultados. La siguiente integracion requiere cualificar controles de las
transferencias y de la reconstruccion, incluida la circulacion posterior
de Y=0. P87ALL y los archivos entregados al PCS86 permanecen intactos.

## Nueva pista documental E8087

El [inventario del paquete Pascal-86 de Intel, 121539-005](https://vtda.org/docs/computing/Intel/121539-005_Pascal-86UsersGuide.pdf)
incluye E8087 y E8087.LIB. El
[catalogo de preservacion de Mark Ogden](https://mark-ogden.uk/files/intel/Intel86/libraries.86/e8087/)
ofrece directorios de versiones. Se localizaron enlaces para 1.1 y 1.3 y
la interfaz 1.3; solo se consultaron listados, sin obtener o ejecutar objetos.

La pista queda en `evidence/e8087-reference-lead.json`. Antes de usarla hay
que preservar y verificar los objetos, registrar origen/derechos/seguridad
y estudiar la interfaz. Una referencia software del fabricante tampoco
equivale por si sola a capturas de un 8087 concreto. No se usa aun para
elegir el perfil de campos ni copiar implementacion al RTL.

La [auditoria pasiva posterior de los objetos](e8087-object-audit.md) ya fija
sus bytes por SHA y comprueba registros, segmentos y simbolos en RAM. No
retiene ni ejecuta los originales y no selecciona un oraculo numerico.

El [enlace y banco posterior](e8087-reference-runner.md) conserva ahora los
objetos en privado tras analisis de seguridad y obtiene resultados software
de la pareja 1.3. Para 2^-30 devuelve la alternativa inferior X=C-Q-1
en doce CW; no identifica por ello los campos internos ni cambia el perfil
explicito de este RTL. Los recibos previos conservan su alcance historico.

El [contraste posterior de reconstruccion](e8087-reconstruction-comparison.md)
compara 66 perfiles propios y conserva 147 desacuerdos software. Las
constantes nearest66 y la igualdad admitida mejoran un perfil de seguimiento,
pero no se identifican como controles originales ni cambian este RTL.
