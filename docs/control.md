# Initial control subset

Integrated frontend follow-up2026-11-05: [CU word WAIT/BUSY](cu-word-wait.md).
This adds transaction activity outside the primitive bank; captured store words,
IR/IEM behavior and this bank's internal command contract are preserved.

Follow-up of original July1980/August1981 scans and conflicting AP-113:
[IEM/BUSY source comparison and capture plan](iem-busy-source-followup.md).
The selected manual-derived policy is retained; no native-chip verdict is implied.

These are internal RTL primitives, not a CPU-bus-compatible 8087. Source basis:
Intel's 1981 manual transcription, figures S-6/S-7, table S-7, sections S.6/S.7
and appendix decoding table A-2; see sources.json for access limitations.

| Selector | Decoded command | State action |
| --- | --- | --- |
| 0 | Outside this subset | No command state change |
| 1 | FNINIT | Initialize control, exceptions, pending request and BUSY |
| 2 | FNCLEX | Clear exceptions, pending request and BUSY |
| 3 | FNENI | Clear interrupt-enable mask |
| 4 | FNDISI | Set interrupt-enable mask |
| 5 | FLDCW | Load operand_word |
| 6 | FNSTCW memory | Expose control word; external transfer required |
| 7 | FNSTSW memory | Expose status word; external transfer required |
| 8 | FNOP | No control-bank change |
| 9 | FINCSTP | TOP update belongs to stack/controller integration |
| 10 | FDECSTP | TOP update belongs to stack/controller integration |
| 11 | FFREE ST(i) | Tag update belongs to stack/controller integration |

WAIT is a CPU operation, not a command to this decoder. The future tracker
must supply cpu_waiting. The decoder does not consume prefixes, compute
addresses, fetch memory, generate bus writes or execute arithmetic. Selector
zero does not assert that the original silicon rejects an encoding. Modern
instructions and historical alternate encodings outside this subset remain
unimplemented, including the original aliases described by Intel on S-114.

The state bank latches six exception flags. Unmasked flags set a sticky pending
request. INT honors IEM except while cpu_waiting; BUSY includes pending requests.
Clearing flags releases both. Loading CW can expose previously masked flags.
Reserved fields and condition codes not yet written have explicit validity
masks. Initialization's deterministic CC payload is not a hardware-value claim.
The numeric sequencer can explicitly invalidate CC fields; an explicit write
wins if its mask overlaps invalidation. Full per-instruction CC effects still
need verification; a last-written field mask is not an ISA-wide certification.

Internal interface rules: initialize works irrespective of step_enable. Other
updates occur on enabled edges. Events are synchronous one-step pulses from
the future numeric execution controller. This controller must serialize
conflicting command/event commits. Initialization wins over all events;
FNCLEX wins over exception and BUSY events. For other commits, CW changes are
applied before testing the combined flags against masks. busy_set wins over
busy_clear. These collision priorities are project interface conventions,
not reconstructed transistor timing. A condition event with FNCLEX can still
update condition bits; the sequencer must not emit unrelated simultaneous
events and call that a hardware-verified sequence.

Internal selector 12 admits idle or canonical pending restore images, using
`operand_word` as CW, `restore_status_word` and `restore_condition_mask`.
SW6, B-only, IR-only and stale B/IR without live unmasked flags exclude the
image; rejection is inert. Pending is recomputed and execution activity cleared.
The compact composition publishes TOP and physical tags on the same edge, ahead
of NEU events/new payload requests but after CU commands and old RAM replies.
The numeric sequencer pairs pointer restoration with this event. The selector
is internal, never returned by the decoder; see `context-transfer.md`.
`execution_active` exposes the numerical execution latch separately from combined
BUSY so context saving can proceed after an unmasked exception ends execution.

Control-defined mask is 1fbfh. CW reserved bits are retained on load; their
readback is unverified. Status bit 6 is reserved, not a later-x87 stack-fault
bit. TOP is supplied by the register store, not duplicated here. Exception
pointers and save/restore are not owned by this primitive; numeric_slice now
provides their bounded sequencing separately. Integration must initialize the
register store with FNINIT too.

Tests: all 65,536 two-byte inputs against a separately maintained encoding
inventory; all 64 flag combinations, 64 mask combinations, both IEM settings
and both WAIT settings; directed pending-request, clear, stall and condition
validity checks. These are specification-derived tests, not 8087 hardware
vectors. No original instruction latency or machine clock is claimed.

## Composed slice

palim8087_control_slice joins the decoder, state bank and register store. It
commits FNINIT to both banks, executes circular TOP adjustments and tag-only
FFREE, and exposes word snapshots for FNSTCW/FNSTSW. FLDCW takes a completed
16-bit operand supplied externally. FNOP has no state-bank effect.

command_commit is an internal serialized commit, not a request taken directly
from CPU pins. The external controller must check command_supported before
issuing it and complete the memory operation separately; this slice does not
acknowledge, queue, hold or perform memory transfers. memory_read/write are
combinational decode metadata, not bus strobes. Store snapshots must be captured
before the committing edge, as inputs/events can change later.

The future numeric unit has a ready/valid commit interface for payload, tag,
TOP, exception and condition events. Every supported command_commit has
priority and makes neu_ready false for that step; NEU must retry. initialize
blocks NEU and takes priority even when the step is stopped. This serialization
is an internal design boundary, not evidence of original chip concurrency.
No completed arithmetic unit is implied by the testbench driving this port.

## Condition values and knowledge

`condition_write_mask` selects raw CC writes and normally qualifies those bits;
`condition_invalidate_mask` discards prior qualification without changing values.
Explicit writes still take precedence over that prior invalidation. The new
`condition_unknown_mask` clears qualification after a write, allowing a raw
inherited value to be published without falsely certifying it. A zero mask
preserves the original commit contract. Composed interfaces name the new input
`neu_condition_unknown_mask` and gate it with the accepted NEU event, including
CU priority and step pauses. This is diagnostic metadata, not a new 8087 flag.

The numerical sequencer preserves the 1981 compare/test X fields C2/C1,
including their previous qualification. Empty FXAM is different: its C2/C1
remain unqualified. FPREM writes its selected raw CC result independently of
the inherited knowledge mask. See `comparison.md` and `remainder.md` for the
documented contract and outstanding original-chip/revision qualification.
