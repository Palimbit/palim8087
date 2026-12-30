# Original 8087 context transport

This includes transport and a normalized composition with compact architectural
banks for the documented 14-byte environment and 94-byte full image. Numeric_slice
now composes this transport with decoded context instructions and a persistent
pointer bank; see `pointers-and-context-instructions.md` for that bounded ISA scope.
No CPU bus timing, instruction latency or hardware qualification is implied.

Basis: Intel August 1981, S-40/S-41, figures S-18/S-19, initially consulted as the
existing HTML transcription. Original scans were visually reconsulted during
the 2026-11-05 [restore qualification](restore-controls.md); custody and limits
are recorded there and in its source receipt. The
image uses CW at +0, SW at +2, physical tags at +4, low instruction address at
+6, instruction address bits 19:16 in bits 15:12 of +8, zero bit 11 and the
11-bit opcode in bits 10:0. Operand address low 16 bits are at +10; high four
bits occupy bits 15:12 of +12, whose low twelve bits are zero. All words and
80-bit payloads are little endian. These are physical 20-bit addresses, not
8086 segment selectors. The codec exposes discarded reserved input bits
separately and does not claim silicon behavior for malformed restored images.

After the environment, the full image stores ST(0)..ST(7) in logical order,
five words each, at +14..+93. RAM addresses use `(TOP + logical_index) modulo 8`;
tags remain in physical order and are never rotated or recomputed. Arbitrary
80-bit payloads are copied even for empty, zero and special tags. No conversion,
normalization or numerical exception belongs in this transport.

The caller drains any prior RAM reply, grants exclusive access to the compact RAM and freezes
the architectural environment/payload while a transfer owns it. A save snapshots
the supplied environment at request acceptance and streams ordered 16-bit words.
Payload reads use the actual RAM ready/valid protocol. Sink backpressure holds
the current word. `save_committed` is one pulse on acceptance of the final word:
the future controller must then mask the six exception classes for an environment
save (preserving IEM), or initialize the architecture for a full save. The
transport does not itself apply either architectural side effect.
Architectural initialization after a full save must target the architectural
banks; do not feed `save_committed` combinationally back to this transport's
`initialize`, which gates the committing handshake. Preserve its completion
report. Transport cancellation and a successfully saved architecture are
different controller events.

A load presents its first seven complete words through `header_valid`, holding
both payload input and RAM writes until `header_ready`. Rejection sets both
`response_error` and `response_rejected`, with no payload or metadata change.
The source must stop/discard the remainder of that normalized request before
starting another; a rejected full image has consumed exactly seven words.
Admission can stall and is step gated. A supported load stages the complete
7/47-word input before touching RAM. Full restore
then writes and acknowledges all 40 payload words before exposing
`restore_valid`; environment-only restore does not touch payload RAM. The caller
must publish CW/SW/physical tags/pointers together on its accepted restore event,
then recompute pending exceptions according to the selected original contract.
This event is held under backpressure. Incoming TOP, not the old TOP or request
snapshot, selects full-restore RAM slots. Raw environmental bits are preserved
for the future publisher to qualify; arbitrary input is not certified hardware.

`step_enable` gates requests, memory words and architectural commit events.
Outstanding RAM responses and completion responses consume on service-clock
edges even while paused, so a reply cannot be consumed twice. No next RAM request
or metadata publication occurs until steps resume. `initialize` suppresses all
valid outputs and cancels the transaction even during a pause. It must also
initialize the connected RAM/controller to discard outstanding replies and empty
architectural tags; payload cells intentionally retain their existing contents.

Truncated input never changes payload RAM. Cancellation after full-restore writes
begin can leave partially changed payload cells; simultaneous architectural INIT
makes them empty. There is no rollback guarantee. A RAM error reports failure
and suppresses restore/save commit. A restore error after writes began similarly
requires the caller to reset before exposing the architecture. Partially accepted
external memory writes are not rolled back. The final controller/bus adapter
must honor this ownership and error contract; this standalone block does not
provide bus arbitration, address generation, queuing or restart after a CPU fault.

Verification uses a byte-oriented specification model, arbitrary raw payloads,
all eight TOP values and representative physical tag maps, plus randomized
source/sink and RAM request/reply stalls, step pauses, snapshots, exact lengths, cancellation in every
FSM phase, truncated receives, RAM faults and one-time commit/completion checks.
The compact RAM itself participates in these simulations. Codec vectors include
walking bits and randomized reserved fields. These are project fixtures, not
physical-chip observations. Existing P87ALL already records environment save/
restore, all TOP values, raw tags and exception/mask combinations; physical
qualification is pending. Added physical cases cross every TOP with mixed and
empty physical tags, saving all 94 bytes, plus packed pointer/opcode retention
at boundary addresses. They collect raw observations without assumed answers.
## Bounded atomic metadata publication

The compact control composition now accepts a separate normalized restore event
for CW, SW, TOP, all eight physical tags and explicit CC qualification. The
event publishes these fields on one enabled edge. Payloads are untouched;
there is no tag rotation or reclassification. This is not an instruction
decoder or complete context endpoint. Numeric_slice now drives this interface
through the context composition. The control primitive does not own pointers;
the sequencer publishes a separate pointer bank on the paired restore event.

Admission accepts idle B=IR=0 or canonical pending B=IR=1 with a live
unmasked exception. Reserved SW6 remains excluded. Pending is recomputed from
incoming flags/masks; execution activity resets to zero. Active-only, IR-only
and stale/remasked pending images remain unsupported. Quiet replacement clears
old pending state. Reserved CW payload bits retain the existing qualification.

Decoded CU commands win over restore, and restore requests reserve the metadata
port ahead of NEU events and new payload requests. A prior payload reply must
drain before `context_restore_ready`; it can drain while steps are paused, but
the restore cannot commit during that pause. INIT wins and empties tags without
clearing payloads. The state primitive's internal selector 12 is not an ISA
opcode; it independently rejects the excluded SW/CW combinations too.

## Connected context composition

`palim8087_context_slice` now joins the codec, transfer engine and compact
control/RAM banks. It admits a context request only after old NEU events and
RAM replies drain and execution activity is clear. BUSY may still reflect a
pending exception. The lease excludes competing NEU updates,
payload access and ordinary CU commands until completion is consumed; command
callers must honor its `command_ready`. Accepted FNINIT can overtake the owner
and cancel every transfer phase. Global initialization also wins during a pause.
The lease is an internal protocol, not a reconstructed 8087 BUSY schedule.

Load preflight uses the same bank admission predicate before accepting the
eighth word or writing RAM. It also excludes all thirteen nonzero reserved
pointer-image bits. These fields' original malformed-image behavior remains
unqualified; raw readback cases are prepared in P87ALL. Rejected images preserve
old payloads, CW/SW/TOP/tags and CC qualification; no pointer event occurs. They
are recoverable after their error report is consumed. Supported full loads write
all forty payload words, then publish metadata and the restored pointer fields
on the same accepted event. Condition qualification is captured with the request.
Pointer outputs are an event consumed by the sequencer's pointer bank; this
transport composition itself does not retain or track addresses/opcodes.

Save snapshots capture CW/SW/physical tags and caller-supplied physical pointers
at request acceptance, while payload access is exclusively owned. All forty
raw payload words participate in a full snapshot. `context_save_committed`
signals the accepted final memory word. This snapshot composition deliberately
does not mask exceptions or initialize architectural banks after a save; those
ISA effects now execute in a separate numeric sequencer state after this
engine releases ownership. Do not wire the save event
combinationally to FNINIT and cancel its committing memory handshake.

A backend error is distinct from admission rejection. `context_faulted` becomes
sticky and quarantines all payload/NEU/new-context/ordinary-CU clients even after
the error report drains. Only accepted FNINIT or global initialization releases
it, with empty architectural tags. Thus a partially written restore cannot be
used as the old valid stack. This is project transport fault containment, not
an added 8087 exception or flag. There is still no payload rollback or external
memory-write rollback. The raw transport alone retains its earlier caller-reset
contract; the composed block enforces that reset requirement.

Integrated verification restores and re-saves 256 quiet contexts across every
TOP/tag fixture, preserves raw physical data after environment-only loads, and
exercises source/sink pauses, competing clients, old NEU/reply ownership,
unsupported headers, each reserved pointer bit, every FNINIT cancellation phase,
paused global initialization and injected backend failure/quarantine/recovery.
Numeric_slice enables decoded context instructions, persistent pointers and
post-save effects for quiet and canonical pending states. Pending FNSTENV and
stale/remasked pending FNSAVE reject before any memory write. The transfer
primitive latches request_supported on acceptance: a false value reports
error+rejected before any stream or RAM activity. Interrupted/active image restoration, exact
original timing, CPU address tracking and buses remain pending; this is still
a partial 8087. See `pointers-and-context-instructions.md`.


Since2026-11-03, a successful full-save output word may issue the next local
RAM read on the same edge, including the environment-to-payload transition.
Slot/limb carry advances with that accepted word; a blocked RAM port retains
SAVE_REQUEST fallback. In the default configuration stalled/uncommitted words never trigger that read.
Word counts, payload data, save effects and restore-header admission remain
unchanged. This own pipeline optimization is verified through both normalized
word and byte-memory paths; see `evidence/interword-integration.json` and
[pin-bus.md](pin-bus.md). It does not identify Intel's internal RAM timing.


The optional `PREPARE_WRITES=1` path adds a separate one-word preview. It may
read the next pure local RAM limb while the outgoing word is unacknowledged,
retaining data/error separately. No outgoing index or save effect advances
until acknowledgement. Buffered errors stop after that confirmed prefix;
RAM backpressure takes the existing request/wait fallback. This option is
default-off and is enabled explicitly by the physical pin composition. Numeric
packets use their already captured converted values. See `evidence/t4-write-integration.json`;
this is an own pipeline contract, not original Intel microprogram evidence.

Since2026-11-04, `palim8087_context_header_check` factors the existing bounded
control/status/pending/reserved-bit admission predicate. Both context_slice's
normal HEADER admission and the optional physical frontend use this same
predicate; supported and rejected image classes are unchanged. The bank still
checks restoration independently when metadata is committed.

`PREPARE_HEADER=1` in the physical pin composition permits the next payload
read only after checking a complete captured header. The first12 bytes come
from successful logical acknowledgements, including the CPU-captured first
word. The final word comes from the master's registered terminal T3/Tw sample,
exposed only during final T4. A registered successful check may authorize one
prepared read. It is not a byte/word acknowledgement or architectural restore.
The HEADER stage, byte acknowledgements and final metadata publication retain
their existing path. The option defaults off in normalized frontends; pause,
initialization, FNINIT attempt, faults and non-full-context commands gate the
permission. Initialization, accepted FNINIT and each new command clear its
prefix/check state. See [pin-bus.md](pin-bus.md) and
`evidence/header-t4-integration.json`. Native malformed-image behavior and
silicon timing remain unqualified.

Follow-up2026-11-04: [remasked pending FNSAVE](remasked-pending-save.md)
now admits a full save even after FLDCW masks all recorded flags, preserving
the old complete image and applying INIT only after its final acknowledgement.
The older exclusion above is historical for full saves. Pending FNSTENV and
restore admission of remasked B/IR images retain their bounded limitations.
