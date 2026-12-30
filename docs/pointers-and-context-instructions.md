# Persistent pointers and context instruction sequencing

Numeric_slice now composes the context engine and compact architectural banks
and decodes FLDENV/FNSTENV/FRSTOR/FNSAVE memory forms: D9 /4, D9 /6, DD /4 and
DD /6, respectively. All 96 memory encodings are checked against a separate
inventory across all 65,536 byte pairs. Register forms and CPU WAIT are not
added to that decoder. This remains a normalized command laboratory, not a
physical 8086/8088 queue or bus interface and not a complete 8087 candidate.

Accepted context commands hold the instruction sequencer until their ordered
7/47-word stream, architectural publication and post-save effects complete.
Incoming opcode/operand/mode fields can change after the acceptance handshake;
the load/full selections are latched. Context words use dedicated 16-bit
read/write ready/valid channels and a zero-based word index, separately from
the existing <=10-byte numerical store packet. An adapter must retain the
context request's memory base address independently of the persistent numeric
operand pointer, which context operations do not overwrite. Address generation,
byte faults and cancellation now have an optional implemented connection:
see [numeric-context-memory.md](numeric-context-memory.md). Physical CPU address
acquisition and DMA/arbitration remain adapter work.

Loads admit idle input B=IR=0 or canonical pending B=IR=1 with at least
one live unmasked exception. Reserved SW6 and the thirteen pointer-image bits
must be zero. Pending is recomputed from the incoming flags and masks; a restored
pending image asserts B/IR without resuming execution. All payload writes finish
before CW/SW/TOP/tags/pointers/pending are published together. IEM and CPU WAIT
control the interrupt pin through the existing control rule. A quiet replacement
clears previous pending state. Active-only B=1/IR=0, IR-only B=0/IR=1 and stale
B=IR=1 with no live unmasked flag remain excluded. Header rejection is code 1
after seven words before mutation; backend error is code 3 with quarantine.
These response codes are project integration results, not invented chip flags.

FNSTENV stores the old CW before setting its six exception masks. IEM and every
other CW payload field are preserved. FNSAVE writes all 94 bytes before
initializing CW/SW/TOP/tags; payload cells and exception pointers are preserved.
These effects execute through a separate sequencer state **after** the context
engine's completion is consumed, never through combinational feedback from
the final memory handshake. A normal completion is published only after the
effect commits. FNINIT can cancel a running context or its post-save stage;
other CU commands wait during these context states. During ordinary numerical
work, the existing CU overtaking contract remains available. Context admission
uses execution activity separately from BUSY, which also includes pending IR.
FNSAVE now accepts canonical pending source state and initializes only after the
last accepted memory word. Pending FNSTENV and full save after remasking sticky
IR remain outside the selected profile: they reject before any output words.
Intel S-41 says FNSTENV masking prevents IRQ, while the selected S-27 sticky-IR
model raises an unresolved question; no behavior is fabricated for that case. Cycle counts remain enabled service edges, not 8087 clocks.

The persistent pointer bank retains physical IP (20 bits), numeric opcode
(11 bits), and physical operand address (20 bits). Intel August 1981 S-97 says
the CU records these when an NEU instruction executes, updating the operand
address only when present. The broader S-11 wording says every instruction;
the implementation selects the more specific S-97 policy. Accepted implemented
numerical operations record their supplied request metadata at start, including
operations that later report an exception. CU operations 1..7 and context
instructions preserve the previous pointer history, except explicit environment
restore. Stack-control 8..11 are treated as NEU from S-96's stack description;
that per-instruction classification is inferred and awaits the prepared physical
pointer probes. Neither project tests nor validity masks certify the silicon
classification or exact original update clock.

The CPU tracker must supply the physical ESC instruction address and, for a
memory numerical instruction, its operand address together with
`request_pointer_valid`. Register operations preserve the last operand pointer.
Missing metadata invalidates IP/opcode qualification, and also operand-address
qualification for memory operations, while retaining raw diagnostic payload.
Entirely unimplemented opcodes do not enter NEU and do not update pointers.

Intel S-26 states architectural initialization preserves pointer contents, which
are indeterminate immediately after power-up. Accordingly ordinary `initialize`,
FNINIT and post-FNSAVE initialization do not reset this bank. The separate
`pointer_power_initialize` is for cold startup, normally alongside architectural
initialization; it clears the three-bit **diagnostic qualification** mask and
sets deterministic diagnostic payloads. That is not a claim that a physical
8087 powers up with zero pointers. Bit 0 qualifies IP, bit 1 opcode and bit 2
the operand address; this metadata is not an additional 8087 register. Existing
tests that opt out of address collection explicitly disable request metadata.

Validation combines an independent byte-oriented context fixture set with actual
numeric decoding/sequencing, pointer state and compact RAM. It exercises all TOP
values and physical tag patterns, full save/restore round trips, environment-only
loads, all six mask combinations and IEM states, snapshots before post-effects,
response/stream pauses, changing front-end inputs, CU pointer preservation,
unmasked exception history, numerical/CU overlap, INIT cancellation at every
context phase and quarantined backend error recovery. Mathematical numerical
regressions still use the existing exact project oracles, not a later x87 chip.

P87ALL adds paired environment observations around CU/register/memory operations.
Recognizable restored pointers distinguish retention from update. Each new
pointer pair records an executed integer `op_buffer` offset; the existing module
header records CS. Together with the compiled body, these allow exact physical
ESC/operand-address reconstruction modulo 20 bits without assuming relocation.
The full-save case captures 94 bytes plus its offset marker. Collector tests
verify the integer markers using synthetic DOS execution; all FPU answers remain
intercepted and deliberately synthetic. Original-chip pointer classification,
pending-state restoration, original latency and full-machine behavior remain
unqualified until documentation/physical evidence resolves them.

Pending-state tests cross six individual flags, all 64 masks, both IEM modes,
both input forms and both restore lengths (canonical input only with a live
unmasked flag). They check atomic publication, WAIT override, numerical blocking,
quiet replacement, full-save/restore round trips, unsupported saves without
writes, FNCLEX recovery and actual unmasked FDIV followed by FNSAVE. Execution
activity remains zero after restoring pending state. Original-chip observation
and exact latency remain unqualified.

P87ALL also includes 19 no-WAIT pending observations: twelve full-restore/save
pairs, six FNSTENV before/after SW/CW captures and actual unmasked FDIV then
FNSAVE. IEM is kept set, with bounded integer delays and the existing collector
clear/recovery; these collect raw data without presupposing the disputed answer.

Follow-up2026-11-04: [remasked pending FNSAVE](remasked-pending-save.md)
now admits a full save even after FLDCW masks all recorded flags, preserving
the old complete image and applying INIT only after its final acknowledgement.
The older exclusion above is historical for full saves. Pending FNSTENV and
restore admission of remasked B/IR images retain their bounded limitations.
