# Prefetched FNINIT, CPU WAIT and RQ/GT during transfers

Follow-up2026-11-04: [FNINIT abort investigation](fninit-abort-investigation.md)
extends this historical104-case campaign to152 cases, adds public edge
measurements and records newly found odd-burst/IEM fidelity limits. Exact native
FNINIT abort remains unresolved; no abort RTL policy changed in that follow-up.

Intel August1981 transcription, S-23/S-39, supplies the distinction: WAIT is
executed by the CPU, processor-control INIT may interrupt ongoing numeric work,
and INIT preserves CPU/8087 instruction-fetch synchronization. The text also
warns of aborted bus accesses. It does not establish a per-pin abort waveform.
See `evidence/control-collision-source-review.json`; no new original or later
x87 behavior is used to certify an8087 collision.

The new own full-pin bench fetches the following instruction bytes while CPU
still owns the bus, then consumes their QS markers during an8087 transfer.
No internal cancellation, instruction descriptor, memory acknowledgement or
architectural state is forced. The synthetic CPU/alternate master and external
memory are original project test code, not an independent hardware oracle.

## Corrected operand-fetch BUSY window

The previous frontend read a long numeric operand before dispatching its value
to the arithmetic core. During that read, the core alone could report BUSY=0.
WAIT could therefore see idle while the numeric memory transfer remained active.
The exact final bench reproduces that failure with the prior frontend pinned
at1959b2c136b6e75c757d9f7c7a75034505008e68 and otherwise unchanged RTL.

The frontend now includes pending numeric operand fetch/issue in BUSY and the
status B bit. It holds that condition through memory backpressure and the
handoff to the arithmetic core; the original core continues to supply all other
flags. Stores already use the core's execution BUSY. CU-only/context transfers
retain their selected policy: this change is not a new universal CU BUSY schedule.
FNINIT clears the accepted numeric operation; pin BUSY/INT still update at CPU
rise. Exact original decode/assertion latency remains unqualified.

No byte/word ready, memory commit, numerical response or pointer is accelerated
by the BUSY correction. CPU WAIT never pauses8087 service or cancels transport.
The QS WAIT pulse remains observational; separate cpu_waiting supplies CPU
wait state to the existing IEM/IR interrupt rule.

## Checked collisions

Each of four configurations (8086/8088,8/12 service edges per CPU clock) runs
26 cases: read/write, aligned/odd/wrapped addresses, six transfer scenarios,
and two pending-IRQ save cases.104 cases and216946 checks pass. Nine deliberate
faults fail; the previous BUSY frontend also fails at the intended WAIT assertion.

- WAIT during an operand transfer, with READY held and a downstream request,
  preserves the operation, BUSY/B and the final numerical result.
- FNINIT after an issued upstream request still completes the request/grant/
  return handshake, without physical data accesses or staging side effects.
- Prefetched FNINIT during an active cycle, READY stall, final T4 before next
  announcement or after an announced cycle suppresses old logical completion.
  Only the announced physical prefix completes under the current project policy.
  High write-byte acknowledgement requires committed data; no data ack follows
  accepted cancellation. No rollback is claimed for earlier writes.
- The following prefetched FLD1 executes after INIT without refetch. Queue,
  instruction addresses and preserved INIT pointers are checked; reset is not
  substituted for instruction initialization. In READY-stalled cases it
  completes before the old physical cycle drains; that late drain must not
  clear or pop the newly loaded stack.
- A supported pending image restored through FLDENV keeps IRQ masked by IEM.
  During FNSAVE, CPU waiting exposes INT while READY/downstream ownership are
  exercised. Pausing final retirement returns the bus but retains pending IRQ,
  BUSY and the original CW until the final high-byte acknowledgement. Post-save
  INIT then clears them; the saved header contains the old pending state.

The mutation suite checks loss of fetch BUSY or status B, WAIT misused as cancel
or service pause, omitted INIT transport cancellation, queue reset on INIT,
withdrawn issued request, early write-byte acknowledgement and INIT blocked by
an older response slot. Waveforms dump only public pins, phases and case markers;
internal assertions sample actual handshakes but do not drive the memory model.

    python tools/check_pin_control_collisions.py --iverilog-bin PATH --output build/NEW

## Limits and physical validation still needed

The existing master finishes an announced cycle and waits for READY; INIT may
already have its control response while that physical cycle drains. That is
the selected conservative recovery policy, not a silicon-qualified interpretation
of Intel's bus-abort warning. Precise FNINIT strobe truncation, rearm/release and
wait-state cancellation require independent traces before changing that policy.
The synthetic CPU waiting input is not a CPU WAIT/interrupt implementation;
polling intervals, handler entry, simultaneous decode priorities and electrical
apertures remain outside this proof. Quiet CU/context BUSY timing also remains
unqualified. Further no-wait CU overlap beyond the implemented INIT path is
not certified by this campaign.

For later validation, capture CLK, QS, status, BUSY/INT, RQGT0/1, READY and the
memory strobes around prefetched INIT/WAIT. Distinguish decode, INIT acceptance,
physical writes, cancelled acknowledgements and hand-back; record stepping,
clock, host width and waits. A DOS result alone cannot locate those pin edges.
The cumulative native campaign remains pending availability; no hardware run,
new synthesis, supported MHz or complete-candidate claim accompanies this phase.
