# Numeric sequencer with context byte memory

The ordinary numeric sequencer can now execute its supported FLDENV, FNSTENV,
FRSTOR and FNSAVE forms through the internal atomic-byte backend. The public
composition is `rtl/palim8087_numeric_context_memory_slice.sv`. It instantiates
the existing `numeric_slice` with `CONTEXT_BYTE_MEMORY=1`; experimental numerical
profiles remain disabled. The selected context engine is the previously
verified `context_memory_transfer`, inside the existing control/bank ownership
layer, not a second independent copy of architectural state.

## Interface and preserved behavior

The frontend still supplies a decoded command with opcode, ModR/M and metadata.
For context instructions, `request_operand_address` supplies the physical
20-bit memory base at command acceptance. This address must be supplied even
when `request_pointer_valid` is false: that flag qualifies numeric pointer
history, not availability of this transfer address. The command base is latched
inside the transport. Later command fields or a restored pointer cannot redirect
the operation. In particular, the old numeric `operand_address` encoded inside
an outgoing environment is never substituted for its destination memory base.

The `context_byte_*` ports use the word port's atomic completion contract:
`valid && ready` completes the current byte, including read data/error. Addresses
wrap modulo 2^20 under the selected project contract; odd bases are admitted.
There is no CPU request queue, dummy address acquisition, DMA arbitration or
physical cycle scheduling here. `step_enable` still controls service progress;
neither byte handshakes nor response cycle counts are original 8087 clocks.

The original normalized word interface remains the default configuration of
`numeric_slice` and `context_slice`. The byte-enabled wrapper disables that
interface. Only one context backend is elaborated; it is not a runtime mode
switch. Existing experimental wrappers explicitly tie the unused byte inputs
off and preserve their public interfaces. Existing command benches do likewise.

Admission, image checks, register rotation, pending-state policy, pointer restore
and post-save effects use the existing sequencer and architectural banks:

- FLDENV transfers fourteen bytes and publishes the admitted metadata/pointers.
- FRSTOR transfers ninety-four bytes, stages payload and acknowledges register
  writes before publishing metadata/pointers.
- FNSTENV writes the old environment before masking its six exception classes.
- FNSAVE writes the old full image before initializing CW/SW/TOP/tags, preserving
  payload cells and prior numeric pointers.

The separate post-save sequencer state is retained. Reaching the last byte
does not itself apply a mask or INIT. Successful command completion follows
the architectural effect. FNINIT cancellation reaches the byte transport and
the context engine through the same accepted-control cancellation signal.
It also works while the final word response or post-save stage is waiting.

A byte-memory fault becomes the existing project backend-error response,
code 3 with `response_numeric=0`. It prevents context publication and post-save
effects and latches architectural context quarantine. Consuming the response
does not retry memory or admit numeric/RAM inspection work. Accepted FNINIT or
external initialization clears the quarantine and cancels both engines. Fault
capture can drain during a step pause; numeric reporting waits for enabled
sequencing. Completed external store bytes survive a fault/cancellation.

Unsupported headers reject with code 1 after fourteen bytes, before payload
mutation. Pending FNSTENV still rejects before any memory access. Canonical
pending FNSAVE remains supported. Stale/remasked IR, active images and the other
excluded cases in `pointers-and-context-instructions.md` are not newly admitted.
These project response codes are not new silicon exception flags.

This wrapper connects context memory. Numeric loads still receive normalized
`request_data`, numeric stores still return normalized response packets, and
small CU stores still use their existing result contract. Assembling those
operands and sharing memory ownership are now implemented in the separate
`numeric_memory_slice` composition; see [operand-memory.md](operand-memory.md).
The context-only wrapper retains its prior packet interface.

## Validation, 2026-11-03

The new bench drives the actual numeric wrapper, context/control composition,
compact RAM and byte-addressed external memory. Thirty-two images selected
from the existing independent context fixtures cover eight TOP rotations and
four physical tag patterns, arbitrary 80-bit payloads, eight address boundaries
and twenty-four seeded random bases. It challenges live opcode/mode/data and
addresses immediately after acceptance and checks every byte address/direction
and saved image, restored physical payload, pointers and post-save metadata.

The final run passes 861,144 checks across 1,049 context commands. It includes
every byte fault position for both sizes and directions at aligned/wrapping
bases (432 cases), an additional explicitly paused fault, cancellation at
memory/restore/post-save stages, a paused final-word response, header and pending
rejection, canonical pending FNSAVE, recovery and ordinary numeric/CU work after
context completion. Eight deliberately broken connections are detected:
using the saved pointer as the base, using live base inputs, acknowledging saves
early, losing backend error classification, omitting post-save effects, omitting
pointer restore, omitting byte cancellation and dropping architectural quarantine.

All 19 existing numeric/context command benches compile with the extended
interface, including experimental configurations. Strict Verilator lint passes
54/54 tops. Existing simulation regressions also pass separately: context
transport/banks 3,669,875 checks; pointer/decode/context instructions 2,304,410;
numeric conversion/sequencing 1,258,650 over 95,623 conversion vectors; ordinary
arithmetic/stores 3,385,370 over 21,285 vectors. Compilation-only checks are not
claimed as execution of every old bench. The CI workflow includes the new runner;
these receipts record local Windows runs, not a claimed remote CI run.

    python tools/check_numeric_context_memory.py --iverilog-bin PATH --output build/NEW

Receipts: `evidence/numeric-context-memory.json`,
`evidence/lint-numeric-context-memory.json` and the integration receipt with
links to the four unchanged-behavior regressions. No new native observations,
DOS package, FPGA synthesis, resource/frequency qualification or original timing
is claimed. The complete ISA and original physical interface remain pending.

Follow-up2026-11-04: [remasked pending FNSAVE](remasked-pending-save.md)
now admits a full save even after FLDCW masks all recorded flags, preserving
the old complete image and applying INIT only after its final acknowledgement.
The older exclusion above is historical for full saves. Pending FNSTENV and
restore admission of remasked B/IR images retain their bounded limitations.
