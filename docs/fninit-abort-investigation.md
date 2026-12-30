# FNINIT: aborto fisico y colisiones pendientes,2026-11-04

Seguimiento posterior: [empaquetado impar integrado](odd-burst-packing.md).
Nueva revision documental: [IEM/BUSY y FNINIT](iem-busy-source-followup.md).
La discrepancia de empaquetado descrita abajo corresponde a la base investigada;
ya tiene correccion por defecto y recibos separados. FNINIT/FNDISI siguen abiertos.

El flanco original de aborto sigue **sin determinar**. Esta revision amplia las
fuentes y las pruebas; no cambia RTL ni convierte la recuperacion conservadora
del proyecto en un requisito de Intel. Entrada/base:
f944c1276a571dbe21bcb8dcabf6e23662a6a5d0.

## Evidencia y decision

| Origen | Resultado acotado | Lo que no establece |
| --- | --- | --- |
| Intel agosto1981, S-39, transcripcion ya registrada | INIT conserva sincronizacion de instrucciones y advierte de aborto de bus | Flanco de strobes, relacion con READY y devolucion de propiedad |
| Intel AP-113, febrero1981, pp11,13,20,25, scan revisado visualmente | Prioridad del maestro RQGT1; controles sin WAIT; ver hallazgos siguientes | No aparece una onda especifica de aborto FNINIT en las secciones revisadas |
| Intel205835-007, p3-100, figura9 revisada visualmente | Mapa de CW y explicacion de excepciones | No es un diagrama de puertas de BUSY ni una onda FNINIT |
| US4270167A, descripcion de figura11 | Retorno normal condicionado por T4 y ausencia de anuncio siguiente en el circuito descrito | Equivalencia exacta del ejemplo patentado con el chip; cancelacion FNINIT |
| Shirriff, decodificacion8087, nota12 | Sincronizacion en la ruta FCLEX estudiada | Latencia o circuito de aborto de FNINIT; no trasladamos sus cinco relojes |

Enlaces y alcances completos: `evidence/fninit-edge-source-review.json` y
`docs/sources.json`. La patente numerica US4338675A remite a otras solicitudes
para coordinacion de bus: su aritmetica no resuelve este flanco. No se importan
microcodigo, circuitos, pruebas ni codigo externos.

El RTL conserva esta politica propuesta: cancelar publicacion logica;
terminar el ciclo fisico ya anunciado, incluyendo READY; conservar el intercambio
RQ/GT emitido y la propiedad de otro maestro hasta su retorno. Una respuesta
de control INIT no es un acuse de datos. No se fuerza READY ni se reinicia
el arbitro para simular el aborto. Tampoco se agrega un retardo inventado.

## Hallazgos que afectan al cierre de fidelidad

AP-113 p11 describe para operandos impares en8086 un byte inicial, palabras
alineadas y un byte final. **Nuestro adaptador parte cada palabra logica**:
un store10 bytes impar produce10 ciclos, frente a6 deducidos de esa secuencia.
Es una discrepancia del perfil de bus que debe corregirse. La deduccion de6
se refiere a escritura completa; reutilizacion del dummy CPU en lecturas requiere
analisis separado.8088 y una palabra aislada no demuestran ese empaquetado.

AP-113 p25 atribuye a FNDISI la inhibicion de BUSY por error sin borrar flags.
Esto entra en conflicto con el perfil IEM/IR/BUSY seleccionado actualmente;
no es una prueba de OCR: se ha comprobado el scan. Queda abierta la conciliacion
entre ediciones y comportamiento nativo. No se altera ahora el control de errores
ni se presenta como nueva cualificacion la restauracion pendiente ya probada.

## Ampliacion sintetica

El banco completo ejecuta38 casos por configuracion:8086/8088,8/12 flancos de
servicio por CLK. **152 casos y292522 comprobaciones**. Conserva los26 casos
anteriores y agrega12 por configuracion (lectura/escritura, alineada/impar):

- E3 de FNINIT se consume cuando RQGT1 ya tiene el bus.
- E3 se consume al terminar el pulso de concesion al otro maestro.
- Peticion ajena reenviada antes del dummy CPU; FNINIT se admite durante esa
  propiedad, sin que8087 haya iniciado un ciclo propio.

Cada caso exige bus flotante mientras el otro conserva propiedad, ninguna
transferencia extra, prefijo de escritura exacto, cero acuses antiguos tras
cancelacion y un solo intercambio upstream completo. Se conserva la siguiente
FLD1 prefijada y la pila nueva. Direcciones impares incluyen wrap20 bits.
Son invariantes de la implementacion propuesta; la prioridad de aceptacion
interna y la apertura electrica de colisiones siguen sin cualificar.

Diez mutaciones fallan, incluida revocacion de propiedad reenviada al cancelar;
esa mutacion falla especificamente en el nuevo escenario8. El frontend anterior
1959b2c sigue reproduciendo el fallo BUSY durante lectura de operando.

`tools/check_fninit_edges.py` decodifica las ondas usando pines publicos y
marcadores del estimulo, sin estado del DUT. Mide128 ventanas FNINIT en las
cuatro configuraciones: QS/E3, fin de strobes, BUSY y retorno. Cuenta por separado
subida/bajada CPU. En este RTL BUSY baja en la subida siguiente a QS/E3;
en READY detenido precede al drenaje fisico. **QS/E3 no identifica el flanco
interno de aceptacion del chip**. Estos numeros no son limites nativos.

    python tools/check_pin_control_collisions.py --iverilog-bin PATH --output build/NEW

El recibo conserva hashes de ondas, herramientas y fuentes exactas. CI ya
ejecuta ese runner; no se afirma una nueva ejecucion remota. RTL no ha cambiado,
por lo que los recibos anteriores de lint, bus, memoria, contexto, CPU y cadencia
se reutilizan solo tras verificar igualdad de sus fuentes, sin volver a fecharlos.

## Captura discriminante preparada

La campana DOS acumulativa sigue disponible. El flanco necesita una captura de
pines; una salida DOS por si sola no permite resolverlo. No se ha ejecutado
hardware.

1. Registrar revision/stepping visible sin desmontar, ancho host, CLK medido,
   conexiones del controlador y origen de READY/RQGT. Conservar traza original,
   herramienta, frecuencia de muestreo, polaridades y hash; analisis en derivado.
2. Capturar CLK, QS1/0, S2/1/0, ALE, AD/BHE, READY, BUSY/INT, RQGT0/1 y strobes
   de lectura/escritura. Conservar pretrigger suficiente para probar el prefetch
   DB E3 y la peticion/concesion completa. Usar DB E3 sin WAIT implicito.
3. Barrer consumo de E3 antes de concesion, en T1/T2/T3/Tw, frontera de T4,
   anuncio siguiente, concesion ajena y propiedad ajena. Lectura/escritura,
   alineada/impar, ambas mitades, READY normal y prolongado; control sin INIT.
   Variar CLK/READY o un maestro externo solo en un entorno de prueba preparado
   para ello; el PCS86 corriente no proporciona esos controles por software.
4. Etiquetar consumo QS, strobes realmente activos, muestreo READY, fin fisico,
   primer bus flotante, retorno RQ y bytes escritos. No llamar a ninguno de esos
   eventos aceptacion interna sin una evidencia adicional que lo identifique.
5. Si el strobe acaba antes de permitir READY, discrimina contra terminar el
   ciclo esperando READY. Si acaba despues, repetir fases antes de concluir:
   una sola coincidencia no demuestra la politica. Separar la latencia de
   decodificacion de la de aborto y del retorno; no atribuir todo al mismo flanco.
6. Comprobar instruccion prefijada posterior, ausencia de escrituras tardias y
   preservacion de la propiedad ajena. Los acuses internos son contrato RTL;
   en placa se contrastan efectos observables, no una senal de acuse inexistente.

Siguiente cambio implementable: empaquetado de rafagas impares8086 con
reservas de bytes entre palabras, sin retirar efectos antes del compromiso
fisico. El flanco FNINIT y la contradiccion FNDISI requieren evidencia adicional.
