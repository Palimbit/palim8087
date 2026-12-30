# Pareja racional sin redondeo flotante intermedio

`rtl/experimental/palim8087_tangent_seed.sv` conecta el producto exacto con una
pareja de magnitudes de 68 bits y exponentes independientes. Es un componente
matematico experimental, sin flags ISA ni conexion al secuenciador FPTAN.

Para un residuo positivo normal con exponente entre -82 y -16 calcula
`X=(3-r*r)/2`, `Y=3*r/2`. El cociente es el Padé de Nave/Shirriff; la escala
comun 1/2 es una eleccion explicita de este contrato. El cuadrado conserva
los 128 bits, sin un redondeo previo a 64. Esta eleccion no certifica los
redondeos internos del 8087 y no sustituye el perfil original pendiente.

Cada magnitud tiene un bit de desbordamiento, 64 de significando y G/R/S;
su bit 66 tiene el exponente suministrado (0 para X, exponente de r para Y).
S representa una cola OR, no una cifra de precision. Las salidas pueden
alimentar `palim8087_transcendental_pack` sin redondear primero a temporal80.
Tambien conservan una interfaz adecuada para una futura reconstruccion CORDIC;
la semantica de sus transferencias internas sigue pendiente de cualificacion.

Si r=M*2^(e-63), el producto P=M*M es exacto y
`X*2^66 = 3*2^65 - P/2^(61-2*e)`. Para codificar GRS hay que restar la parte
entera **y el prestamo** cuando la parte descartada no es cero; solo despues
se combina sticky. Restar solo el cociente entero y agregar sticky al resultado
omite el prestamo. Y se representa exactamente como `(3*M)<<2`, con exponente e.
Un S=1 define el intervalo abierto entre el prefijo par y ese prefijo mas dos.
El oraculo racional comprueba que el valor exacto pertenece al intervalo.

El rango ampliado cubre los residuos del frontend experimental 0..15; la
ampliacion no significa que el chip tome la ruta polinomica para todo ese rango.
El dominio acotado evita decidir las fronteras originales de angulos diminutos,
el camino CORDIC y valores especiales. Entradas fuera devuelven `unsupported`
inmediato; no se les atribuye una excepcion del silicio. Una entrada aceptada
requiere 35 flancos de servicio: despacho, 33 del producto y captura de salida.
No son relojes originales. Pausas, contrapresion, captura/drenaje simultaneos
e INIT se coordinan tambien con el multiplicador hijo.

El banco verifica las magnitudes y compone ambos resultados con el
empaquetador serie en los doce modos PC/RC definidos, comparandolos con
redondeo directo de fracciones exactas. Para PC=64/nearest, cotas alternadas
independientes de seno y coseno comprueban la aproximacion racional y el
cociente de los dos temporales finales contra 3*2^-64, con error del Padé menor
que r^4/40 para r<2^-15. Es un certificado
matematico sobre los vectores, no una comparacion con resultados originales.
Se pausa tambien entre la respuesta del multiplicador y su captura por el
padre, y se comprueba recuperacion completa tras INIT en cada uno de los
35 bordes de trabajo y ante una salida retenida.

No se realiza una division ni se fija X a uno. Tampoco se toma la inexactitud
del empaquetado como la politica P del 8087. El perfil Q128 anterior permanece
separado, igual que esta pareja racional. La campana DOS existente permite
contrastar coordenadas y flags originales cuando sea posible ejecutarla.
