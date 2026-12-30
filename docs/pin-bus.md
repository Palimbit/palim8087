# Digital pin bus implementation

The [continuous service-ratio study](pin-service-ratios.md) extends T4 header
preparation to short phases: complete captured positive validation no longer
waits for the separate registered rejection verdict.28 continuous patterns/
phases retain four-clock cadence, unchanged acknowledgements and registered
rejection. No original-clock or FPGA-frequency qualification is implied.

Follow-up2026-11-05: [FLDCW/FNSTCW/FNSTSW WAIT/BUSY](cu-word-wait.md),248 new
digital cases, keeps the frontend busy through word retirement without changing
pad sampling, data snapshots or acknowledgements. Original timing remains open.

Follow-up: [quiet context WAIT and full-context cancellation](context-wait-and-cancel.md)
adds context transfer/publication/post-effect to BUSY/B, preserving acks and
the saved snapshot.168 own digital cases; native abort edge unqualified.

Current odd8086 path: [packed bursts](odd-burst-packing.md) and
[T4 preparation](odd-t4-preparation.md), enabled by default.
It retains a byte across logical words, using byte head/aligned words/byte tail.
Historical frozen cadence comparisons below now explicitly select old packing;
they do not describe the new odd path, which now measures4 clocks without stalls.
Aligned8086 and8088 retain the previous path. No early high-byte ack is added.

Current [FNINIT/WAIT/RQGT collision campaign](pin-control-collisions.md) exercises
decoded prefetched control instructions and pending IRQ. Numeric operand fetch
now contributes BUSY/B before arithmetic admission; no acknowledgement changes.
Native per-phase INIT abort timing remains unqualified.

`palim8087_pin_slice` connects the prior CPU tracker/numeric frontend to a
multiplexed digital pin implementation. Separate values/output enables model
AD, upper address/status, BHE and status; RQ/GT0/1 use open-drain enables.
No machine core or board pin assignment is changed. This selected development
composition is not a complete pin/timing-compatible8087 candidate.

## Source and sampling

[Intel October1989 datasheet205835-007](https://www.ardent-tool.com/CPU/docs/Intel/808x/8087/datasheets/205835-007.pdf) was rendered and visually reviewed at
pin descriptions3-91/92 and waveforms3-104..107. The title confirms edition.
The source URL, immutable PDF SHA256 and consultation are in
`evidence/pin-bus-source-intake.json`. A temporary consultation copy and images
remain outside Git; no original or substantial transcription is committed. Earlier failed fetch records
remain historical. Local GPL-3.0-or-later palim8086 maximum/8288 pin interfaces were read
at c8cc71f3067b849f21da8d125c6d726c5b129e4e; no CPU/controller RTL or tests
were copied, adapted, executed or modified.

The service-clock interface accepts distinct `cpu_rise` and `cpu_fall` pulses.
Pin inputs must already be stable at those sampling points. This is direct
synchronous digital sampling, not arbitrary asynchronous-pad synchronization.
Board voltage translation, CDC apertures, setup/hold, duty-cycle/frequency
closure and original power/reset readiness envelopes are not qualified.

`cpu_pin_sampler` detects a CPU status announcement, captures the next settled
T1 address/banks, and supplies the existing tracker with qualified events.
Terminal data is captured at a fall with status passive; QS is sampled on
falls even during a bus grant. Ownership excludes coprocessor/alternate-master
cycles from CPU fetch/operand observations. Fixed8086/8088 configuration is
retained; automatic BHE host detection is pending. BUSY/INT outputs in this top
change only at CPU rise. Their exact decode latency, WAIT/TEST envelope,
CU overlap and QS/fetch/redirect collisions still need independent waveforms.

## Three-pulse ownership

`rqgt` emits a one-clock request, waits for the CPU grant and keeps our bus
floating through a guard. At the next rise, ownership and status announcement
may begin together; first T1 follows at that fall, one clock after the sampled
grant ends. `continue_granted` permits that announcement; `self_granted`
qualifies current drivers. It does not treat its request as a grant. Cancelled
work cannot retract an issued pulse: an eventual grant is returned without
new data cycles. Reset gates both open-drain enables; neither drives high.

RQ/GT1 is supported. Requests during CPU ownership are relayed with1/2/1-clock
request/grant/release delays from peer launch clocks. Requests while we own the bus wait for a safe cycle
boundary; our drivers remain off during handoff/other ownership, then we
reclaim or release the CPU grant. A session lease survives inter-word gaps.
Guard/reclaim permits the first announcement at the following rise, without an
extra empty clock. CPU observation resumes when the outgoing return pulse ends;
the dead exchange state still prevents a new exchange. See [rqgt-timing.md](rqgt-timing.md)
for the corrected edge references and80 new phase/return cases.
A load fully supplied by the CPU's first word never requests the bus.
Simultaneous queued local/forwarded requests use external-first selection in
this profile; the original priority collision rule is not newly qualified.

The state profile includes guard/release-delay/dead states. The final normal
physical word now anchors release: the pulse starts one clock after its T4
ends, without waiting for logical-byte draining or architectural retirement.
The word and its last-word tag are captured together. The frontend counts the
entire logical operand, including the CPU-supplied first word, from the captured
2/4/8/10/14/94-byte length. The tag is meaningful with a valid memory byte.
The bridge drops the completed terminal lease while retaining buffered data.
Earlier words retain the session lease through producer gaps.

A queued RQ/GT1 request prevents a new announcement. A request arriving after
the announcement waits for that already committed cycle. An abandoned request,
short rejected context header or fault/recovery path can still release through
the session fallback. Fully checked rejected headers now use a retained
[physical end marker](rejected-header-return.md) and return1 clock after T4,
even if logical header acknowledgements are paused; validation must precede
that termination. No-transfer late-grant recovery returns2 after grant acceptance.
Those recovery paths have no exact native release claim. Acquisition/relay
phase contracts are now tested as described in [rqgt-timing.md](rqgt-timing.md),
but initial grant/turnaround and all collision rules still need independent hardware
waveforms. Only the measured normal terminal boundary is claimed below.

## Word master and staged-byte boundary

`pin_word_master` captures its word request. An aligned8086 word uses one
two-bank cycle; odd8086 and8088 words use two cycles with the appropriate
address/lane order. It retains8088 A15..A8 throughout transfers and floats read
data lanes. READY is sampled on rising phases; later changes cannot terminate
the phase retroactively. Read data is captured at the completing fall and T4
ends on the word-completion edge. The second half of a split word can be
announced at the rise during the first half's T4, retaining the previous
address/data through T4 and starting the next T1 at its end. This removes a
mandatory idle clock. Once announced, a cycle completes even if cancellation
arrives later in T4; an unannounced split remainder can be abandoned.
This conservative cancellation policy
is not a newly verified original FNINIT collision rule. Common reset suppresses
drivers immediately under the shared-reset contract.

Memory status encodings and upper reserved-status bits follow the reviewed
pin description. S7 is held high outside T1 in this profile, not newly silicon-
qualified. `controller_*` are reference ALE/DEN/direction/read/write outputs
for local integration/tests, not extra8087 pins or a qualified replacement for
every8288 mode/timing. An external controller and actual wiring need validation.

`pin_word_bridge` stages low/high bytes before a native word write. Accepting
the low byte means staging, not an external side effect; the high byte is not
acknowledged until physical completion. Cancelling a staged low byte before
issue performs no physical write. Reads use one physical word and retain its
second logical byte. This specific backend does not promise the earlier
abstract byte-atomic side-effect edge for low-byte writes. Architectural
word/packet/save/pop publication still waits for the final acknowledgement.
Read requests and complete staged write words can now reach the master on
that same service edge, with captured fallback when the master is unavailable.
The physical reply can be consumed on the edge ending final T4; if blocked,
a pending register retains it. A high write byte can acknowledge on that edge,
or remain held until its client resumes. No acknowledgement precedes T4 end.
Context/packet write preparation is optional (`PREPARE_WRITES=0` by default
in the normalized wrappers, explicitly enabled by the pin composition).
Numeric packets already retain converted data. Context saves retain their
captured environment and may read one next payload limb from the exclusive
local RAM while the current word is pending. Preview data and local errors
have separate registers: the outgoing word index/data and architectural
state do not advance. A local preview error is reported only after the prior
word's acknowledgement; a blocked RAM port retains the ordinary request/wait
fallback. This is an own storage pipeline, not an inferred Intel RAM circuit.

The preparation channel reserves at most one next physical word. The bridge
captures next write data and its terminal tag while the current high byte is
pending. At the rise during final T4, the master captures and announces it;
the old address, direction and data remain unchanged until the ending fall,
when the next T1 starts. The current reply still handshakes only at T4 end.
The bridge reserves that reply slot through the edge (except reset/cancel).

A later logical request for an already prepared write is matched by address,
direction, terminal tag and both data bytes, rather than emitted twice. Its
low-byte acknowledgement still denotes staging; its high byte waits for that
word's own physical completion. With a paused client, the prepared write may
physically finish before its logical request drains. The reply and descriptor
are retained; no pop, post-save INIT or architectural publication is inferred
from preparation. Two words at most are in transport/cache. A terminal physical
completion drops the lease even with an older acknowledgement pending.
Already written bytes, including an announced next-word prefix on cancellation,
are not rolled back. That conservative cancellation rule is not newly native-
qualified. The direct paths require future frequency closure.

Ordinary next-read permission stops at logical offset12, the final environment
word. A separate complete-header validation path, described below, can authorize
one prepared payload word. The logical payload request still comes from the
existing context sequencer after normal HEADER admission. Reads remain inside the decoded operand, including the CPU-supplied
first word. A pending RQ/GT1 request blocks preparation; a later request or
cancel waits for an already announced cycle. This extends the existing
conservative cancellation policy without qualifying original collision timing.
Read and write preparation both honor pending RQ/GT1; prepared words keep
the current direction throughout T4. Header admission and read permission
are unchanged by the write-data preview path.

The context byte adapter captures the first full-restore payload request
on the same service edge that accepts `header_valid && header_ready &&
header_supported`. This uses the fully assembled, acknowledged header and the
existing validation policy. The logical word port becomes active after that edge;
logical payload bytes and their acknowledgements cannot precede admission. There is
no intervening empty service edge while waiting for the engine to advertise
LOAD_WORD. Environment-only contexts, rejected/held headers, pauses and reset
do not authorize this capture. The engine's HEADER stage and final restore
publication remain intact; the ordinary read-ahead barrier at offset12 is retained.

The physical composition additionally enables `PREPARE_HEADER=1` (default0
in the normalized frontend/tracker). While the final header word is in T4,
the master exposes its complete registered read sample, captured at terminal
T3/Tw fall. The bridge forwards it only for the matching current low-byte
request. The frontend joins it to the first12 successfully acknowledged
bytes, including the CPU-captured control word. The shared
`palim8087_context_header_check` checks the existing status/pending and all13
reserved-bit conditions. Only after a successful registered complete check
may one payload read be prepared at T4 rise. Neither live AD nor an incomplete
split word can authorize it. Current response storage stays reserved and old
pins remain held through T4 end. Logical HEADER retirement, acknowledgements
and architectural restoration retain the existing path: complete-data validation
and logical retirement are separate events.

Initialization, FNINIT attempt, fault, paused service, wrong byte position or
non-full-context transfer suppress this permission. Initialization, accepted
FNINIT and each new command clear the retained prefix/check. A pause that
misses T4 preparation takes the normal acknowledged-header path on resume.
This is a project pipeline optimization, not evidence of Intel internal logic.



Already physically committed bytes are not rolled back. Observed FNINIT
cancels transport without resetting the CPU mirror or retracting RQ/GT.

Protocol diagnostics stop new observed commands and require external recovery;
there is no fabricated physical error pin or x87 flag. Abstract byte and
qualified-event wrappers retain their earlier behavior. Added session/cancel/
upstream-fault and final-word ports explicitly connect this composition.
Abstract-byte clients may ignore the final-word output; its addition does not
change their handshakes.

## Header-T4 validation snapshot, 2026-11-04

Tests drive synthetic CPU/requester pins; memory uses public ALE/strobes and
address/data. Internal contract assertions additionally check full-header
validation against the exact injected image and preceding physical capture;
they do not drive the external memory model. No real CPU RTL,
original chip or board is executed:

- RQ/GT:1644 checks, delayed grants, safe-boundary downstream handoff,
  request/grant/release forwarding, cancellation and dead exchange clocks.
- Word bridge/master:512 words per host width,70536/106004 checks. Random
  addresses/data/waits, boundary wrap, banks, staged/in-flight cancellation,
  READY changes after sampling, masks and one-versus-two physical cycle counts.
- Full pin-to-numeric composition:74 commands per width,66414/83459 checks.
  Seven formats, aligned/odd addresses, control words, 7/47-word contexts,
  pointer/TOP/pop/post-save effects, CPU word reuse, contention and BUSY/INT edges.
  Terminal return is checked against the last external strobe; a paused final
  numeric store and FNSAVE release the bus while pop/post-save INIT and
  completion remain held. Seventeen
  rejected full-context headers (status/pending policy and all13 reserved pointer
  bits) stop after seven words, with aligned/odd/wrapped addresses. Full
  control/status/defined mask/TOP/tags/pointers are preserved; its exceptional return retains the timing limitation.
  Added valid pending-header coverage poisons the memory control word after
  CPU capture and the last word after its physical capture, proving use of
  retained data. An odd/wrapped paused last header word blocks preparation
  and restores correctly on resume. Each payload ALE requires prior complete
  validation or normal logical HEADER admission; no early metadata publication.
- Shared header predicate:458752 checks over all64 flag values,64 masks,
  eight B/IR/bit6 combinations and zero/each of13 reserved bits. These are
  exhaustive own-profile checks, not imported native malformed-image vectors.
- Prepared-read bridge/master/requester:2477/2917 checks across seven cases
  per width: aligned/odd/wrap, READY waits, admission barrier, held cached data
  and terminal reply, bounded one-word lookahead, late cancel and early/late
  downstream requests. The current-reply reservation is asserted explicitly.
- Prepared-write bridge/master/requester:3285/3708 checks across seven cases
  per width, including T4 data hold, exact write prefix on cancellation, READY
  waits, descriptor availability, held acknowledgements and early/late handoff.
- Context write preview:41522 checks over eight TOPs and five cases each,
  exact limb rotation, unavailable RAM fallback, paused local replies, cancel
  and three buffered local-error positions with no early word/effect/error.
- Composed requester/master:2250 checks. Early/late downstream requests around
  the T4 announcement, split address wrap, held response and cancellation before
  versus after a new cycle is announced.

Thirty-three pin functional/phase defects, ten context-transport defects and six additional
performance-only regressions are detected. Strict lint passes67 configured tops and
one separate CPU_8088=1 top. Tracking and shared-memory regressions are rerun
with the new interface ports; snapshot receipts are in `evidence/header-t4-integration.json`.
The subsequent acquisition/relay revision is recorded separately in
[rqgt-timing.md](rqgt-timing.md) and `evidence/rqgt-integration.json`.
CI includes the runner; these are local Windows results, not remote CI/Linux
execution. No new DOS delivery, synthesis, area, supported MHz, electrical
qualification or original instruction latency is claimed.

    python tools/check_pin_bus.py --iverilog-bin PATH --verilator-bin PATH --output build/NEW

## Public-wave comparison

`tools/check_pin_cadence.py` freezes pre-T4-header-check revision
`5b48ee2d12c46bf0599452d03bdb287127415b69`, using the same47-command bench
from `41bd3f049422711fe23edd378d6606c59a8f3540` for both implementations.
Its VCD decoder uses only public pins, reference controller outputs and CPU
phase strobes, without DUT state or internal completion/last-word signals.
The parser is independent of the RTL state machine; the waves are synthetic
project waves, not independent CPU/chip captures. Zero READY waits and eight
service edges per CPU clock in this comparison; random waits and post-sample
READY changes are covered by the word bench. Cadence under arbitrary service
ratios or pauses is not inferred from this one fixed-ratio measurement.

| Measured clock interval | Before complete-header T4 check | Current revision |
| --- | --- | --- |
| T1 to T1 within a split word | 4 | 4 |
| Last T4 end to normal RQ/GT0 return pulse | 1 (29 leases) per width | 1 (29 leases) per width |
| T1 to T1 between distinct words in one command | 4 (142),5 (1 header boundary) per width | 4 (143) per width |

8086 contributes211 physical cycles and39 split pairs;8088 contributes344
cycles and172 pairs. Counts, data and ownership are preserved. FRSTOR's
seventh-header-word to first-payload-word boundary now measures four clocks.
The full captured header must be validated before preparing that payload read;
the logical admission stage is retained. Validation ordering is established
by the separate composed bench, not by the public-wave parser alone.
The measured four-clock transfers are not a qualified native8087
schedule: independent CPU/chip waveforms and original schedules remain pending.
Status, T4 hold/completion and normal terminal return retain their earlier
phase rules based on the cited Intel diagrams. No supported MHz is inferred.

Six deliberately slower variants still pass the functional bench, preserve
cycle/lease counts, split cadence and normal return, but are detected by the
interword waveform measurement: complete-header preparation disabled, all preparation
disabled, writes disabled,
packet preview disabled, context preview disabled and local-RAM preview
disabled. All still complete the functional bench with identical cycle/lease
counts; the waveform histograms distinguish the slower paths.

VCDs and per-cycle decoded JSON stay in the runner's build directory; hashes
and aggregate measures are retained in `evidence/header-t4-waves.json`.
The earlier comparison/receipts remain historical and unchanged.

    python tools/check_pin_cadence.py --iverilog-bin PATH --output build/NEW

Follow-up2026-11-04: [FNINIT abort research](fninit-abort-investigation.md)
records a newly identified odd8086 burst packing discrepancy: current counts
split each logical word, whereas AP-113 describes a byte head, aligned words
and a byte tail. Historical synthetic counts above remain reproducible project
measurements; they do not establish native whole-operand packing.

The packing discrepancy is corrected by the follow-up linked above, with the
existing strict header barrier intentionally delimiting read segments.

Next: qualify native cadence, obtain independent CPU/chip waveforms, qualify acquisition and
exceptional return paths, host/reset detection and WAIT/CU collisions.
Remaining ISA/numerical coverage and physical validation are still required
for the final candidate.
