# Producto exacto de significandos para trascendentes

El parámetro `WIDTH` selecciona el ancho de los dos factores.
La configuración de 64 bits es la predeterminada. El productor
experimental de FYL2X y FYL2XP1 usa 68 bits para el cuadrado,
el escalado y el producto final, con 34 pasos radix-cuatro más
la preparación del sumador. Los bancos de las tres precisiones
prueban ese camino y el banco de 13.135 vectores prueba el de
64 bits.
[Informe de las precisiones](transcendental-boundaries-20261119.md#pc24-y-pc64-en-el-productor-de-los-logaritmos).

La descripción siguiente corresponde al contrato original de
64 bits.

`palim8087_transcendental_product` multiplica dos enteros sin signo de 64 bits
y devuelve los 128 bits del producto, incluidos ceros y extremos. El llamador
puede suministrar el mismo operando para obtener el cuadrado del residuo de
FPTAN. La aritmetica es original GPL-3.0-or-later; no se importa un multiplicador externo.

No interpreta exponentes, signos, etiquetas ni GRS. No redondea, no descarta
la mitad baja y no genera flags ISA. El perfil original debe decidir despues
como transferir el producto a sus registros y donde aplicar redondeos. El
bloque sigue separado del secuenciador y no habilita FPTAN numerico por si solo.

La base documental es Nave 1983 y el analisis FPTAN de Shirriff 2026, ambos
registrados en `sources.json`: el residuo requiere un cuadrado de 64 bits.
La mencion de radix cuatro en las fuentes no convierte este diseno en el
Booth firmado del chip. Aqui se usa acumulacion entera sin signo con digitos
0/1/2/3, una preparacion de 3*A y 32 pasos; comparte un sumador de 66 bits.
Son 33 flancos habilitados del servicio, excluida la captura, sin afirmar
ciclos originales ni una frecuencia FPGA.

Con R inicialmente B y H su mitad alta, cada paso calcula
`R' = ((H + A*digit)*2^64 + (R mod 2^64))/4`, con parte entera y
`digit=R mod 4`. Tras n pasos, `R = floor(B/4^n) + A*(B mod 4^n)*2^(64-2*n)`;
para n=32 el resultado es A*B. H<A para A>0, por lo que H+3*A cabe en 66 bits.
Para A=0, H=0. El bit alto del producto y los dos bits altos de 3*A se conservan.

La aceptacion captura ambos operandos. Durante trabajo no se admiten otros;
pausas congelan el calculo, la contrapresion conserva el resultado y se permite
drenar una respuesta pausada o consumirla y capturar otra en el mismo flanco.
INIT tiene prioridad y cancela cada fase y una respuesta retenida.

El oraculo usa multiplicacion entera ilimitada de Python, independiente del
algoritmo RTL, y residuos modulares de control. Los vectores recorren todos
los pares de bits unitarios, potencias de dos y vecinos, patrones alternados,
acarreo hasta el bit 127, cuadrados, operandos asimetricos y pares conmutados.
El banco verifica los 128 bits, operandos cambiantes, peticiones retenidas,
pausas, contrapresion, captura/drenaje simultaneos y cancelacion en cada borde.
Reproducir con `tools/check_transcendental_product.py` y `tools/check_lint.py`.

No se ha medido area ni timing de este bloque. La arquitectura del 8087 ya
publicada permanece intacta. No se agregan observaciones DOS para un operador
interno sin instruccion propia; la campana FPTAN preparada sigue siendo necesaria
para contrastar el perfil de redondeo y los dos resultados originales.
