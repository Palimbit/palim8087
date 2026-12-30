# CPU instruction tracking and observed operand addresses

The new `cpu_tracking_slice` connects qualified CPU bus observations to the
existing shared-memory numeric frontend. It supplies ESC opcode/ModR/M and
physical instruction/operand addresses without CPU debug registers or effective
address arithmetic inside the 8087. It also supplies the first observed operand
word to the existing memory path, avoiding a second external read of those bytes.

The manufacturer basis is the [Intel August1981 manual transcription](https://manuals.plus/m/4f47d7ff57d4906deb323c86d1672e0670c9e45e7570680c5282bcc4fba27c90),
2-19,2-29, table4-4, S-8, S-21/S-22 and S-95/S-97. Intel describes a mirrored
instruction queue, QS-driven execution tracking and CPU dummy reads for memory
ESC, including capture of the first operand word for loads. Fetch alone does
not imply execution. The source is a transcription, not a visually checked
scan; the standalone205835-007 datasheet fetch timed out. No original documents,
ROM or microcode are added to Git.

The local GPL-3.0-or-later palim8086 maximum-mode pins and EU interface snippets were
consulted read-only at c8cc71f3067b849f21da8d125c6d726c5b129e4e. No CPU RTL or
tests were copied, adapted, executed or modified. Its interface is a development
reference, not independent physical proof. Revision, license, file hashes and
consultation limits are in `evidence/cpu-tracking-source-intake.json`.

## Qualified event boundary

`cpu_bus_capture` accepts CPU-owned T1/start and completed-transfer events.
At start it captures the physical address, status and BHE/bank selection. Later
changes to address/status cannot redirect the completion. Code reads append
fetched bytes; memory reads supply operand observations. Other cycle classes
produce neither. Other bus masters are ignored. An orphan completion,
overlapping CPU starts, invalid lanes, ownership loss at completion or an
explicit adapter diagnostic error quarantines capture.

Inputs must be synchronous to the service clock. `cpu_step` qualifies exactly
one sampled CPU event; held QS values on intervening service clocks are not
consumed repeatedly. `cycle_start` and `cycle_complete` are event pulses already
qualified by a future bus-phase sampler, not ALE/READY levels connected directly.
Completion supplies the actual read data. This stage does not yet derive those
events from T1/T3/Tw/T4 or validate electrical setup/hold or cross-clock sampling.

`CPU_8088` is an explicit fixed configuration, selecting a four-byte mirror and
low data lane. The other configuration uses six bytes and the observed8086
banks. Automatic BHE-based host identification after reset remains pending.
No V30 or particular PC clock/pin profile is newly qualified.

## Queue and command contract

`cpu_tracker` stores each fetched byte together with its observed physical
address. It interprets QS00 as no removal,01 as first,10 as queue flush and11
as subsequent byte. It recognizes ESC only at an opcode boundary, including
the seven8086 prefix bytes, and uses the ESC byte's address as the supplied IP.
Prefix chains accept first/subsequent opcode markers under the explicit event
profile; their original pin-phase behavior still needs qualification. WAIT is
an observation pulse only; it is not dispatched as an 8087 command and does
not replace the separate `cpu_waiting` input or BUSY/TEST timing.

ModR/M selects register versus memory form. Displacement bytes are consumed
without interpreting their values as opcodes. A memory descriptor waits for
both displacement completion and a complete two-byte CPU operand observation.
Even two-lane words and split odd/8088 reads are supported. The first read's
address is retained; a split second byte must be at base+1 modulo2^20. This
address-wrap rule is the project event contract, not new silicon qualification.
Stores acquire the address but do not use the dummy data as the stored value.

A pop consumes an already queued byte, never a byte newly fetched on the same
service edge. Old-byte removal and new fetch insertion can happen together at
full occupancy. Flush annuls queued/partial instructions and any fetch on that
same event edge; it preserves a completed command descriptor already waiting
for admission. The physical sampler must establish that concurrent fetch's
ordering. This selected collision contract is not evidence that every original
QS/fetch phase combination has been solved.

The command descriptor has one held slot. Consumption occurs on a service
clock and can coincide with publication of its replacement. Underflow,
overflow, malformed observations, noncontiguous split data or descriptor
overrun set `tracking_faulted` and stop new command delivery. QS has no ready
signal: this diagnostic cannot stall a physical CPU or silently repair a lost
trace. External initialization is required to resynchronize; an instruction
FNINIT alone does not rebuild an untrusted CPU queue. Previously admitted core
work is not silently cancelled by a tracking diagnostic. These are project
diagnostics, not new architectural exception flags.

The serialized numeric frontend and one descriptor do not implement the full
native CU/NEU overlap or buffering policy. BUSY assertion relative to decode,
WAIT sampling, interrupt/restart collisions and overrun avoidance under a
running CPU remain part of the future physical interface qualification.

## Reusing the CPU's first word

`cpu_first_word` captures a seed at command admission for qualified loads,
memory arithmetic/comparisons, FLDCW and context loads. It satisfies the first
two matching read-byte handshakes from that saved word, each only once. All
remaining traffic uses the existing external backend. Numeric/CU/context stores
bypass the seed and write their converted/snapshotted results normally.

Every admitted command replaces the seed state. An observed FNINIT therefore
clears it while the existing frontend cancels its transports and preserves
pointer history. Memory faults and observation faults remain separate:
`memory_faulted` can be recovered by a correctly tracked FNINIT, while a
desynchronized observer needs external initialization. The external byte
interface remains atomic; no RQ/GT or pin-driving cycle master is added here.

## Validation, 2026-11-03

Tests use independently generated synthetic event streams, not chip captures
or execution of the referenced CPU RTL. Both fixed host configurations pass:

- All2048 ESC/ModR/M combinations per width, physical addresses, displacement
  bytes resembling ESC, split operands, paired fetches, CPU-step pauses,
  prefixes, false positives, retained descriptors, partial/queued flush,
  full FIFO simultaneous insertion/removal, boundary wrap and diagnostics.
  33740 checks for8086 and34399 for8088.
- Full observer-to-numeric integration:82 commands per width,19793/19838
  checks. Seven numeric formats, stores, arithmetic, control words and eight
  context rotations, pointer history, post-save effects and response waits.
  The bench changes memory after the CPU dummy read to prove the captured word
  is used; subsequent external access starts at base+2. FNINIT cancels a stalled
  remainder and recovers a backend fault without losing queue synchronization.

Thirteen deliberate tracker/capture/seed connection defects are detected.
Strict lint passes all61 configured tops, plus a separate strict lint of the
full composition with CPU_8088=1. The previous shared-memory regression also
passes:1368 packet fixtures,51640 packet checks,25348 arbiter checks and873064
checks across1185 numeric/context commands, with its13 mutants detected.

    python tools/check_cpu_tracking.py --iverilog-bin PATH --verilator-bin PATH --output build/NEW

Receipts and source hashes are linked by `evidence/cpu-tracking-integration.json`.
CI includes the runner; these are local Windows results, not remote CI or Linux
execution claims. No new DOS collection, FPGA synthesis, area/frequency result,
original timing or physical PC integration is claimed. The digital pin sampler,
RQ/GT relay and word-cycle master are now implemented in pin-bus.md. Independent
phase/collision qualification, native cadence, host identification and electrical
timing remain pending.
