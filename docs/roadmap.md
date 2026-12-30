# Coverage and development order

El 18 de noviembre se midió la habilitación local de la aritmética a 48 MHz con +2,777 ns y 9325 ALM y 50 MHz con +1,744 ns y 9326 ALM. Se conserva la cadencia del proyecto en las pruebas de los perfiles externos de 8 y 10 MHz. Los tiempos originales y la placa siguen pendientes. [Control del decodificador y medidas de MiSTer](decoder-control-timing.md).

Target: faithful original 8087. Stages below are partial implementation steps,
not alternative definitions of compatibility. No stage is complete merely
because a DOS application starts. Timing must be validated by instruction,
operand class and bus configuration, not a single global speed benchmark.

Current scope: the 8087 alone, including its own external interface.
Target confirmed2026-11-17: MiSTer DE10-Nano, Cyclone V5CSEBA6U23I7;
external8/10 MHz, separate48/50 MHz service. See remainder-preparation.md.
Current consolidated status: [global-status.md](global-status.md).
Odd8086 [burst packing](odd-burst-packing.md) is now enabled by default;
physical byte/word boundaries differ from the historical wordwise measurements.
The new odd path measures4 clocks without stalls after [T4 preparation](odd-t4-preparation.md), with header barriers and
acknowledgement ordering retained; native timing qualification remains pending.
Machine cores and per-PC adapters are future consumers outside this delivery;
all resource figures refer exclusively to the coprocessor.

2026-11-02 implementation priority: deliver verified memory transport,
context/operand stream adapters, then CPU tracking/arbitration. F2XM1 remains
experimental; hypothesis surveys are no longer the default development task.
The internal word/byte transport is connected to the7/47-word context engine,
with captured base and fault quarantine; see context-memory-transfer.md.
Since2026-11-03 it is also wired to the numeric sequencer for the supported
four context instructions; see numeric-context-memory.md. Numeric operand
assembly and internal session arbitration are also implemented; see operand-memory.md.
Qualified CPU tracking/address observations and first-word reuse are now
implemented; see cpu-tracking.md. A digital pin sampler/RQGT/word master is
also implemented; see pin-bus.md. Public synthetic-wave comparison now measures
4-clock split halves and normal release1 clock after final T4; distinct words
now have143 read/write distances at4 clocks through bounded T4 preparation,
with the FRSTOR header boundary reduced from5 to4 by validating the complete
captured header during final T4. This optional path shares the existing admission
predicate; logical HEADER retirement remains on the acknowledged path. Write previews retain outgoing
word index and defer local errors, pop and post-save effects until acknowledgements. No payload read is
prepared before full-header validation and acknowledgements still wait for T4 end. These are project-pipeline measurements,
not qualified native schedules. Independent CPU/chip waveform/collision alignment,
acquisition/exceptional-return cadence, electrical qualification, original schedules,
complete ISA and numerical qualification remain required for the candidate.

RQ/GT acquisition/relay now removes extra sampled-stage clocks; first T1 after
grant/reclaim and relay1/2/1 are checked with synthetic peers at8/12 service
edges. CPU observation resumes without padding after return. Cancelled/READY-
stalled paths and rejected-header fallback are measured separately; see
rqgt-timing.md. No new native collision qualification is implied.
The subsequently checked rejected-header end marker reduces17 returns per
width3->1 after T4, retaining captured data/acknowledgements across pause;
see rejected-header-return.md. A missed validation deadline retains fallback.

| Area | Current evidence | Next requirement |
| --- | --- | --- |
| Eight 80-bit payloads, physical tags, circular TOP | Serial storage and numeric sequencing integrated; atomic payload/tag publication and cancellation simulated, historical compact composition fitted | Remaining instruction domains and original-chip confirmation of exceptional publication |
| Control/status and initialization | Numeric exception detection, IEM/WAIT, control/context effects and defined-bit masks integrated and simulated | Pending IR/control states, native FNINIT/FNDISI collisions and physical confirmation |
| Exception pointers and environment | Persistent 20-bit IP/data and 11-bit opcode, NEU metadata tracking, INIT preservation, atomic context restore | Independent CPU/address observations and original per-instruction physical qualification |
| Instruction decoding and sequence tracking | Control/stack and four context instructions, arithmetic decoders, QS-driven4/6-byte CPU queue, ESC/ModRM/address acquisition and first-word reuse | Remaining ISA, original aliases and independently qualified phase/collision behavior |
| Integer and real loads | Exact integer/real/BCD conversion, original special classes, temporary80, 95623 vectors; register transfers and all seven fixed constants | Resolve constant-source conflict physically; original timing and physical confirmation |
| Integer/real stores and BCD | Integer16/32/64 and real32/64/80 conversions; exact-integer FBSTP up to 18 digits, unmasked I before memory/pop, masked decimal indefinite, invalid denormal sources; memory-sink sequencing | FBSTP fractional bias and physical exception confirmation |
| Arithmetic and comparison | Register/memory add/subtract/multiply/divide and compare, FSQRT, FRNDINT, normal/zero FSCALE including masked range results and FXTRACT, complete and bounded partial63 FPREM with canonical D continuation, including nonzero unnormal dividends with normal finite modulus, including normalization underflow and selected special/stack cases, FCOMPP, FTST/FXAM and CC validity | Original partial63-profile and quotient erratum/history-sign qualification, normal-dominant unnormal add/sub implemented; remaining inexact/tiny unnormal dominance, ties/multiply/divide, pseudo-zeros and unresolved D/Z, extreme unmasked FSCALE and other excluded specials; bounded unnormal/zero/infinity results are implemented |
| Transcendentals and constants | Seven fixed constants use Intel 1987 C-5 profile; FPTAN software-constrained positive-normal/signed-zero profile and opt-in instruction path, including tiny normals to minimum normal; F2XM1 tiny software-envelope data producer with ambiguity rejection; exact product, GRS/interval and temporary64 instruments | Native producer rounding/scale/constants/PC-RC qualification; remaining specials, masked-empty stack, contexts, other transcendental instructions and timing; ordinary FPTAN remains disabled |
| Save/restore and environment | Decoded FLDENV/FNSTENV/FRSTOR/FNSAVE in numeric sequencer; idle/canonical pending restore, pending FNSAVE, persistent pointers, post-save effects and fault quarantine simulated | Pending FNSTENV, stale/remasked IR and active images, original timing and physical qualification |
| CPU tracking, memory and arbitration | Integrated digital pins/RQGT0/1, aligned/split/odd-packed cycles, CPU word reuse;69 lint tops plus8088 variant,160 prefetched WAIT/FNINIT collision cases,212 continuous phase/READY configurations and7680 numeric pin cases | Independent CPU/chip captures, native abort/reset/WAIT/CU collisions, host identification and electrical timing; PC adapters outside scope |
| Original timing | No latency constants implemented | Documented bounds plus operand-dependent evidence |
| FPGA resources | Current MiSTer composition9391 ALM at48 MHz/+2.014 ns or9420 ALM at50 MHz/+1.173 ns,5440 registers/two M10K, excluding pending general transcendentals | Complete ISA and native scheduling, then qualify consumer/board; historical Cyclone IV figures remain separately preserved |

Next: qualify the integrated CPU tracking/memory/arbitration interface while
completing remaining ISA and unnormal arithmetic, then historical schedules. The
current arithmetic/store stage is detailed in `arithmetic-and-stores.md`. Keep
instruction timing and bus integration separate; current enabled-edge counts are
not chip clocks. Do not reduce coverage to fit a current board. The 1981 Intel
manual transcription has been consulted. Visual verification of scanned tables
and independent hardware observations remain pending. Retain original
publication edition/page; keep restricted originals outside Git. Supplement
documentation with actual 8087 measurements where available. An emulator or a
current host x87 unit is not an independent 8087 oracle.

Use exact integer/rational reference calculations where applicable for ordinary
arithmetic; separately verify 8087-specific special values, exception behavior
and transcendental results. Do not infer historical microarchitecture from an
implementation that happens to calculate the same ordinary result.

Alongside further control/decode verification, develop conversion and iterative
arithmetic units with per-operation cycle counters. Determine feasibility of
8/10 MHz visible cadence from measured worst cases, memory contention and
clock-domain integration. Do not invent fixed delays to claim exact timing.
Future frequencies require a new timing qualification of the requested profile.

Current candidate blockers and evidence boundaries: [candidate-readiness.md](candidate-readiness.md).

2026-11-05 close-out: [numeric end-to-end pin cases](pin-numeric-special.md)
complete the new bounded special-result path through CPU/QS, captured first
word, memory arbitration, payload, exceptions and pointers. They reuse an own
specification/rational oracle; no native fidelity inference follows from a
matching internal model. Directed cache negatives also reach the arithmetic
instruction after setup and detect wrong captured data without extra cycles.

The next work remains instruction/domain completion supported by original
rules, alongside unresolved control/interface qualification. General finite
unnormal arithmetic, partial FPREM and the listed transcendental/BCD gaps
remain open. Tiny unnormal FPREM with infinite modulus remains explicitly
excluded: the general zero-quotient identity alone does not decide the
original interaction between normalization and the special-return path.
No new latency, FPGA occupancy or native result is claimed by this close-out.
