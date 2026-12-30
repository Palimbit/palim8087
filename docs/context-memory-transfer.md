# Context streams on the internal byte backend

`rtl/palim8087_context_memory_transfer.sv` composes the existing normalized
context engine with `palim8087_memory_word_port`. It saves or loads seven
environment words (14 bytes), or seven environment plus forty register words
(94 bytes). The real compact register RAM is used in verification. This is an
internal context transport, not a decoded CPU instruction or physical bus.

## Ownership and completion

A request handshake captures the 20-bit memory base and direction; the
context engine simultaneously captures full/environment mode and the outgoing
environment. Changing any of those request inputs afterwards cannot change
the operation. This base is distinct from the persistent numeric operand
pointer encoded inside an environment image.

Word index `i` uses `(base + 2*i) modulo 2^20`. The byte port supplies the low
and high bytes at successive addresses, including odd bases and address wrap.
This is the project's internal address contract, not evidence for original
8087 segment or bus-boundary behavior.

Only one word is in flight. A save word is acknowledged to the context engine
only when its successful complete-word response is available; a load presents
only a successful complete word. The response handshake retires that word,
then the next word can issue on a later edge. This deliberate bubble prevents
reissuing the old index on its completion edge. No byte is acknowledged to the
engine individually.

The session owns its captured base through header admission, all register
traffic, restore admission and any held completion response. Full loads wait
after the seven environment words for `header_ready/header_supported`, stage
all payload words before register writes, and wait for every register reply
before publishing the restored environment. Restoring metadata still requires
`restore_ready`. Save publication occurs only after the final word succeeds.
The caller owns exclusive RAM access, supported-image policy and architectural
mask/INIT/pointer effects; this composition does not execute those effects.

`step_enable` gates new memory and register requests and architectural
publication. Successful word replies wait for enabled stream consumption;
completion responses can drain while paused. `memory_ready` retains the
atomic byte-completion meaning documented in `memory-word-port.md`.

## Faults, rejection and cancellation

A byte error never acknowledges its word. The failed word response drains
even while steps are paused. A sticky `memory_faulted` latch blocks further
requests, memory accesses and completion events until `initialize`. One held
error response is reported; consuming it does not release quarantine or retry
the transfer. `working` remains asserted until initialization. This is a
project backend diagnostic, not a new original-8087 status bit or error pin.

An unsupported command is rejected before any byte access. An unsupported
load header is rejected after exactly seven words, before payload access.
These rejections use the existing engine response and release the session on
consumption. Register-backend errors retain the existing engine error contract;
the caller must apply its architectural fault policy, as in `context_slice`.
Only byte-memory faults set this module's `memory_faulted` latch.

Initialization suppresses requests, responses and publication and resets both
transport engines. Already completed external store bytes are not rolled
back. A load cancelled after payload writes can leave changed register payload
bits; it does not publish restored metadata. RAM ownership, validity and any
recovery beyond cancellation remain the caller's responsibility. No atomic
whole-memory-store guarantee is invented.

## Validation, 2026-11-03

The checker generates 32 independent images and physical register layouts,
covering all eight TOP rotations, eight address boundaries and 24 seeded
random bases. A byte-addressed memory model and the real context engine,
word port and compact RAM are composed in simulation.

The final run passes 1,386,850 checks across 1,879 cases:

- 128 successful saves/loads, in both context sizes, with hostile live-input
  changes, memory/register/step stalls, held header/restore admission and held
  completion. Every byte address, direction and stored value is checked.
- 1,728 fault cases: every byte position, both directions and both sizes at
  eight boundary bases. No failed word is accepted; no load payload is written
  on memory fault. Successful store prefixes remain in external memory.
- 12 cancellations at byte boundaries in both directions, three more at
  header/restore/report, three admission rejections, two recovery transfers
  and three consecutive commands with fresh bases without initialization.

Seven deliberate defects are rejected: live base, wrong word stride,
premature write acknowledgement, duplicate word issue, lost fault quarantine,
lost session ownership and reversed direction. Strict Verilator lint passes
all 53 configured tops. Counts describe project simulation checks, not Intel
clock cycles. The runner is also included in the existing Linux CI workflow;
the recorded result is from local Windows tools, not a claimed remote CI run.

    python tools/check_context_memory_transfer.py --iverilog-bin PATH --output build/NEW

Receipts: `evidence/context-memory-transfer.json` and
`evidence/lint-context-memory-transfer.json`; their inputs and Git LF hashes
are linked by `evidence/context-memory-transfer-integration.json`.

Since2026-11-03 the numeric sequencer can select this composition inside its
existing context/control layer; see [numeric-context-memory.md](numeric-context-memory.md).
Its default normalized word interface is retained. Numerical operand assembly
and internal memory ownership are now implemented; see operand-memory.md.
No PC core changes, new DOS collection, synthesis, resource estimate, physical
bus qualification or original instruction timing are claimed here.


## Validated-header capture, 2026-11-03

The first payload word can be captured by the byte port on the same edge as
a supported full-header admission, instead of waiting another service edge
for LOAD_WORD. Header data has already been assembled and acknowledged.
The byte port activates afterwards; neither payload bytes nor acknowledgements
are emitted before admission. The existing validator and final restore event
are unchanged. Environment-only loads cannot use the path, and held/rejected
headers, paused steps or simultaneous reset do not issue a payload request.

The updated composed bench records actual header admission independently and
checks payload requests at/on subsequent edges, bytes strictly afterwards,
no extra header acknowledgement, immediate post-admission pause and reset
coincident with admission. It passes1417348 checks/1880 cases over32 fixtures
and detects10 deliberate faults, including missing policy/ready/full-context
guards. Existing every-byte fault and quarantine/cancellation tests remain.

The public-pin comparison measures the FRSTOR boundary6 ->5 CPU clocks at
the selected8-service-edge ratio. It does not identify the original minimum
or establish native clock accuracy. The current receipts and source hashes
are in `evidence/header-admit-integration.json`; earlier receipts are retained.
