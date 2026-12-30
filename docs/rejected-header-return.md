# Checked rejected-header return at final T4

The physical pin composition now returns its lease one CPU clock after final
T4 ends when a complete full-context header has been checked and rejected.
The former session fallback measured three clocks. This is an optimization of
the project's bounded admission policy, not identification of an original8087
exception for malformed images. The policy/accepted image classes are unchanged.

The existing optional `PREPARE_HEADER` check joins the first12 acknowledged
bytes (including CPU first-word reuse) to the final registered physical read
sample. The sample is available only in final T4, after terminal T3/Tw capture
and both halves of a split word. A registered complete check now qualifies
both `memory_header_validated` and `memory_header_rejected`, exclusively. The
same header predicate still gates normal logical HEADER admission.

The rejected outcome does not grant a memory acknowledgement or error reply.
It marks that physical read as the end of the lease. The frontend registers
the negative verdict alongside the complete-check flag, so a pause immediately
on its first visible edge cannot withdraw it. Only the matching final read T4,
at its safe ending fall without another cycle armed, closes the lease. The
bridge retains the completed read data and its ordinary low/high byte path.
The requester uses the existing release-delay state, emitting the one-clock
return pulse one clock after T4 ends. No RQ/GT state-machine change is needed.

Initialization/accepted transport cancellation and new command admission clear
the verdict. Advancing the original byte acknowledgement leaves its header
position, and final-T4 sample qualification prevents a second physical use.
Supported headers, partial/split samples,
other operand lengths, writes and unvalidated headers cannot authorize this
rejected end marker. A queued alternate request retains the existing arbitration
priority rather than fabricating an immediate return to CPU. No new native
collision-priority claim is made.

Logical HEADER retirement and the rejected response still follow the ordinary
byte acknowledgements. While paused after validation, the last two logical
header bytes can remain unacknowledged even after the physical bus returns.
No payload read, metadata/pointer restoration or success response is introduced.
If a pause or insufficient service time prevents a complete registered check
before T4 ends, the existing logical/session fallback remains available; its
latency is not replaced with a guessed early decision.

## Validation

`tools/check_rejected_return.py` pins RTL and the identical74-command bench
at `c929b0a5bbf912b700fd1969ea89d60608695e84` for the baseline. The current
revision uses the same frozen stimuli with public-signal VCD instrumentation.
The decoder uses only pins, CPU phases and bench command/rejection markers;
it does not inspect a DUT state or validation flag.

| Public-wave measurement | Baseline | Current |
| --- | --- | --- |
| Rejected returns after T4 end, each width | 17 at3 clocks | 17 at1 clock |
| Total physical cycles8086 /8088 | 539 /772 | 539 /772 |
| Leases per width | 52 | 52 |
| Address/order sequence and other returns | Reference | Identical |

A deliberately disabled rejected-end route still passes the frozen functional
bench, with identical accesses, but returns at3 clocks; the timing measurement
detects it. Waveforms and per-event JSON stay in build; their hashes are in
`evidence/reject-return-waves.json`. Fixed8 service edges per CPU clock in this
comparison; analog timing, independent CPU/chip capture and arbitrary service
ratios remain unqualified.

The current composed pin bench adds separate internal contract assertions:
full physical capture precedes registered rejection, the complete112-bit image
matches injected data, the valid/rejected outcomes exclude one another, and
last-byte acknowledgements wait until T4 ends. Seventeen malformed/unsupported
headers cover status/pending and all13 reserved bits at aligned/odd/wrapped
addresses. Two cases pause after rejection and poison backing memory after
capture; service pauses on the first visible rejection edge, and one case also
stalls READY in the final physical cycle. The bus returns
at1 while logical bytes12/13 and the error response stay held until resume.
Complete architectural metadata remains unchanged. Later valid restores also
check that the consumed marker cannot leak into another transfer.

All74 commands per width pass;38 functional/phase mutations are rejected. Five
new mutations cover a lost termination route, loss on pause, valid-as-rejected
classification, unregistered classification and classifying a partial/other
operand as a rejected header. Strict
lint passes67 tops plus the separate8088 top. Shared-memory, tracker and
context regressions retain their acknowledged behavior; normal waveform
comparison preserves143 interword intervals at4 per width, including FRSTOR.
See `evidence/reject-return-integration.json` for exact sources and receipts.
CI includes the comparative runner; these receipts describe local Windows
execution, not remote CI/Linux results.

    python tools/check_rejected_return.py --iverilog-bin PATH --output build/NEW

No original source reinterpreted, hardware test, DOS campaign, synthesis/area
or supported MHz is claimed. Original malformed-image behavior, FNINIT/WAIT/CU
collisions, reset/host detection, physical timing and complete ISA/numerical
qualification remain pending.
