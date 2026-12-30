# Operand assembly and internal memory ownership

Follow-up2026-11-05: [CU word WAIT/BUSY](cu-word-wait.md) now holds frontend
BUSY/B through FLDCW/FNSTCW/FNSTSW capture/transfer/effect. Control-bank store
snapshots and acknowledgement/READY paths remain unchanged; a retained
diagnostic response does not extend this contribution. Native timing unqualified.

Follow-up: [quiet context WAIT](context-wait-and-cancel.md) now includes admitted
context transfer/publication/post-effect in frontend BUSY/B, separately from
the stored bank snapshot. Completion clears this contribution without waiting
for diagnostic response consumption. No ack/state/READY change is involved.

`palim8087_numeric_memory_slice` connects supported numeric loads/stores,
memory arithmetic/comparison, small control-word transfers and context commands
to one internal atomic-byte memory interface. It reuses the existing numeric
sequencer, architectural banks, context transport and decoders. Experimental
FPTAN/F2XM1 profiles remain disabled. There is no second architectural bank.

## Packet transfer

`palim8087_operand_memory_transfer` captures address, direction, length and
80-bit data. It accepts exactly 2, 4, 8 or 10 bytes, using the existing word
port for successive little-endian words. Invalid lengths reject before any
access. The base and payload cannot change after admission. Addresses wrap
modulo 2^20 under the selected internal contract, including odd bases; this is
not qualification of original segment/bus-boundary behavior.

Reads stage the complete packet, zero-extending unused upper bits. A failed
word returns zero data and an error, never a partial operand. Writes complete
only after every byte succeeds. Responses hold under backpressure and drain
on service-clock edges while paused. Initialization cancels pending work;
accepted external store bytes remain written. This primitive does not latch
architectural quarantine; its owner handles the error and recovery.

## Session arbitration

`palim8087_memory_arbiter` grants one of two clients: context bytes or numeric/CU
packet bytes. The grant lasts until the owner's explicit session request drops,
including byte gaps, RAM accesses, backend stalls, errors and service pauses.
Only that owner receives ready/read/error signals. With simultaneous requests,
the next grant favors the client other than the previous owner. Release and
grant have deliberate bubbles. Initialization suppresses accesses immediately
and resets ownership on its clock edge.

Clients must hold each active byte's address/direction/data while waiting and
retain their session request until finished. `memory_ready` means the selected
byte completes atomically on that edge, with read data/error. It is not a
separate enqueue/response bus. A future physical bus adapter must manage any
real cycle already in progress. This arbiter is a project ownership mechanism,
not an inferred Intel DMA protocol or clock schedule.

## Numeric command integration

The frontend supplies opcode/ModR/M, physical IP/base and pointer qualification.
Normal commands are captured only when the underlying core can admit their
class. A supported read operand is fetched completely before core execution;
only then are its captured metadata and assembled value issued. A fetch fault
therefore cannot push the stack or change numeric pointer history. The public
`request_data` is ignored for supported memory reads. Register/no-memory
commands retain their existing normalized input contract.

Implemented load/store sizes and formats are those of the existing decoders:
integer16/32/64, real32/64, temporary80 and packed BCD, plus memory arithmetic/
comparison input formats and FLDCW/FNSTCW/FNSTSW words. Arithmetic/conversion
coverage is unchanged; unsupported numerical cases remain unsupported. For
FNSTSW, raw internal bits are transported and the existing diagnostic defined
mask is retained; undefined status bits are not newly silicon-qualified.

Numeric store packets stay unacknowledged inside the core until all external
bytes succeed. The new default-off `STORE_COMMIT_RESPONSE` core parameter adds
a second, non-packet completion after metadata/pop retirement. This frontend
enables it and hides the internal packet response. Public success or an
after-store exception therefore follows both memory and architectural effects.
Before-store exceptions still prevent bytes and pop. Default normalized users
retain the original one-packet response contract.

A numeric/CU byte fault produces project code 3, freezes unfinished numeric
retirement, and quarantines commands and RAM inspection until FNINIT or external
initialization. A failed read has not entered numerical execution; a failed
store can retain its already accepted pointer/busy history and written prefix,
but cannot acknowledge the packet or pop. Error responses set no invented x87
exception flags. Context faults retain their existing quarantine and recovery.
Host response consumption never retries a failed transfer.

Ordinary commands are serialized through public response consumption. FNINIT
can preempt an active fetch, computation, store or context; it cancels transports
and applies the existing architectural initialization while preserving pointer
history. A held public response must first be consumed. Other CU overtaking is
not exposed by this serialized frontend; the underlying command laboratory
retains its existing interface for that work. This serialization is an internal
integration contract, not an original 8087 queue/timing claim.

The base supplied on a context command remains separate from pointers inside
its image. Context header admission, post-save effects, pending-state policy
and pointer restoration use the prior sequencer unchanged. Numeric and context
traffic share one backend; no numeric packet can interleave with a context
session. Core service counts exclude operand-prefetch/backend wait time and
remain diagnostics, not original instruction clocks or complete command latency.

## Validation, 2026-11-03

The retained local run `build/operand-memory-20261103c` passes:

- Packet primitive: 1,368 generated fixtures and 51,640 checks. All packet
  lengths, both directions, every byte fault, invalid lengths, odd/wrapping and
  seeded random addresses, hostile live inputs, pauses, held responses and INIT
  at every byte boundary.
- Arbiter: 25,348 checks, including 256 alternating sessions with both clients
  persistent, randomized gaps/stalls/error/data, isolated return channels,
  owner withdrawal, INIT and a single-client grant.
- Full shared-memory numeric composition: 873,064 checks across 1,185 commands.
  It replays the existing context scenarios through the arbiter, checks all seven
  numeric load/store formats, non-popping stores, four arithmetic input formats,
  comparing/popping, control words, every fault byte for four packet lengths in
  both directions, quarantine, FNINIT at all ten-byte boundaries and retained
  external store prefixes. Before-store invalid and after-store precision
  exceptions verify the two sides of the commit boundary. Unsupported encoding
  rejection performs no memory access.

Thirteen deliberate defects are detected: four packet faults, three arbiter
faults and six integration/retirement/cancellation/quarantine faults. Strict
Verilator lint passes all 57 tops. Existing arithmetic/store regressions and the
previous byte-context integration are run separately; receipts are linked from
`evidence/operand-memory-integration.json`. The CI workflow includes the new
runner; recorded results are local Windows runs, not a remote CI claim.

    python tools/check_operand_memory.py --iverilog-bin PATH --output build/NEW

No new native observations, DOS delivery, FPGA synthesis/resource/frequency
estimate or original timing qualification is claimed. CPU instruction/queue
tracking and physical address observations are now implemented at a qualified
event boundary; see cpu-tracking.md. Raw pin sampling, physical arbitration/bus
cycles and original schedules remain next. Remaining ISA/numerical fidelity
questions are unchanged; this is still a partial 8087 implementation.
