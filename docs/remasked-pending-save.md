# FNSAVE tras volver a enmascarar una excepcion pendiente

Se corrige el rechazo de FNSAVE cuando IR sigue pendiente pero FLDCW ha
enmascarado todos los flags registrados. El guardado escribe el estado actual
completo; INIT posterior espera a terminar la transferencia y retirar su acuse.
Base: `2b3d5c88a58f3513fdf46cd3aed5a50a06c35ba3`, main de palim8087.

## Fundamento y limites

El [manual Intel de agosto1981](https://bitsavers.trailing-edge.com/components/intel/8086/1981_iAPX_86_88_Users_Manual.pdf),
S-40, describe guardar el estado actual completo y despues inicializar el
procesador. Se revisaron visualmente S-40/S-41 del original ya registrado,
paginas PDF723/724. No se importa texto, figura, microcodigo ni implementacion.
**Deduccion de implementacion:** guardar un estado interno alcanzable no debe
depender del predicado usado para admitir una imagen de restauracion. No es
una medicion de la respuesta de un chip con IR remascarado.

IR retenido al cambiar mascaras sigue siendo el perfil seleccionado del manual.
No se resuelve aqui su contraste nativo, la contradiccion FNDISI/BUSY ni el
flanco de aborto FNINIT. S-41 tambien relaciona FNSTENV/mask-all con la seguridad
del WAIT posterior; requiere conciliarlo con ese perfil IR antes de ampliar
FNSTENV pendiente. Por eso su rechazo acotado permanece, sin presentarlo como
comportamiento original completo.

## Cambio

Los dos transportes de `context_slice`, palabras y bytes, comparten ahora el
predicado de guardado: estado sin IR o guardado completo. Mantienen la exclusion
de ejecucion numerica activa, respuesta RAM anterior, CU/NEU competidores y
cuarentena. FNSAVE ya admitia pendiente con flag vivo; ahora admite tambien
pendiente remascarado. No cambian READY, acuses, RQGT ni el secuenciador de INIT.

La imagen conserva CW/SW/tags/punteros capturados y los cuarenta limbs brutos,
en orden logico de pila. Una escritura parcial con fallo no aplica INIT ni
borra IR; conserva su prefijo escrito y entra en cuarentena hasta FNINIT.
La retirada final pausada tampoco aplica INIT.

FRSTOR/FLDENV conservan su comprobacion completa de cabecera. Una imagen B/IR
retenidos sin flags sin mascara sigue fuera de su perfil de restauracion.
Por tanto, **guardar esa imagen no certifica poder restaurarla**. No se admite
payload antes de validar ni se relaja el tratamiento de bits reservados.

## Pruebas propias

- Banco de palabras dirigido:882 casos. Seis flags aislados por64 mascaras
  y ambas IEM, mas57 conjuntos de flags mixtos totalmente remascarados por
  ambas IEM. Reparte los ocho TOP y comprueba imagen completa, punteros,
  retencion fisica de payload, estado durante esperas y retirada pausada.
- La admision exacta de la base falla con el banco nuevo. Cinco defectos
  deliberados deben fallar: borrar IR en FLDCW, omitir INIT, adelantarlo a la
  ultima palabra ofrecida, avanzar sin READY y borrar IR de la imagen.
- Banco por bytes:24 guardados nuevos cruzan seis flags, dos IEM y destinos
  par/impar con wrap20 bits; retiene la ultima oferta sin acuse y pausa despues
  de admitir el byte94. Otros ocho fallos en bytes0/13/14/93 comprueban prefijo,
  estado antiguo y cuarentena. Cada caso prepara su contexto completo.
- Pines completos:160 casos totales,8086/8088 y8/12 flancos de servicio por
  CLK. Los ocho casos nuevos decodifican FLDCW desde prefetch, reutilizan su
  dummy CPU y guardan el pendiente remascarado con WAIT, READY, peticion ajena
  RQGT y retirada final pausada. Diez defectos detectados, incluido acuse temprano.

Se repara tambien un punto del banco historico de cancelacion: esperaba
SAVE_REQUEST aunque la optimizacion anterior de RAM disponible ya omitia ese
estado. Ahora observa el avance real de palabra coincidente con peticion RAM;
el fallback detenido conserva cobertura en el banco de transporte. La pareja
exacta de banco/admision de la base reproduce ese fallo preexistente. No se
oculta con una espera mayor ni se presenta como regresion de FNSAVE.

Todos son resultados sinteticos del proyecto, sin vectores nativos ni CPU
independiente. No hay FPGA objetivo concreta para un fit/analisis temporal de
placa; no se afirma ocupacion, MHz o entrega de bitstream.

## Observaciones acumulativas para el equipo real

El grupo nuevo RMS agrega seis casos a P87ALL: FLDENV con cada flag sin
mascara/IEM1, demora entera, FLDCW mask-all, demora y FNSAVE. Guarda94 bytes
brutos mas centinela. No usa WAIT ni habilita INT. No predice IR/BUSY del chip.
Se conservan los21677 casos genericos previos y sus IDs. Campana
`5197E26DC048438E`:21683 casos genericos mas1072 BCD,51 modulos/22755 filas. El
paquete queda en `build/remasked-control-suite/P87DOS.zip` fuera de Git.

    python tools/check_remasked_saves.py --iverilog-bin PATH --output build/NEW

Recibos y configuracion exacta: `evidence/remasked-save-*.json`. CI agrega el
banco dirigido; ejecucion remota no afirmada.

Resultados locales:632479 comprobaciones dirigidas,2041459 de instrucciones de
contexto,931209/1113 casos por bytes y352930/160 casos de colisiones. Pasan
69 tops de lint, el banco general de pines con40 mutaciones y seguimiento CPU
con13. La recoleccion DOS sintetica completa22755 filas y conserva los30
snapshots IEM anteriores. Esos numeros no se suman como cobertura nativa.
