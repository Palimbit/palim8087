# Arithmetic and destination conversion, 2026-10-28

This is an implementation stage, not a complete 8087 release candidate. Source
code and project-generated RTL tests are original GPL-3.0-or-later work. Intel architectural
rules are consulted through the link-only inventory in `sources.json`; no host
x87 arithmetic, external core, microcode, floating-point IP or hardware vectors
are used as an oracle.

## Finite arithmetic

`palim8087_arithmetic` accepts signed zeros and finite normalized temporary-real
inputs. Operations are add, subtract, multiply and divide. It snapshots inputs,
PC, RC and O/U masks at request acceptance. PC supports 24, 53 and 64 significant
bits; reserved PC=01 is explicitly outside coverage. Ordinary finite division
by true zero is handled separately by `palim8087_arithmetic_special`.

Addition uses iterative sticky alignment, magnitude add/subtract, normalization
and one rounding step. Multiplication forms the full 128-bit product with 64
shift/add steps. Restoring division emits 67 quotient bits and jams a nonzero
remainder into sticky. The shared rounding primitive implements nearest/even,
down, up and chop. Exact cancellation produces negative zero for down; equal
zero signs are preserved. PC truncation zeros unused low significand bits.

Range behavior follows Intel 1981 S-20 and S-75/S-80/S-81: unmasked register
O/U adjusts the exponent by -/+24576 and publishes the result before raising
the pending interrupt. Masked U gradually denormalizes and rounds to 64 bits.
Masked O returns infinity for nearest **and chop**. Directed rounding selects
infinity or the largest finite value and reports P without O. These are
specification-derived expectations, not new chip observations. PC interaction
with the finite saturation encoding, boundary flags and CC needs hardware
confirmation.

The special-value pre-handler supports original projective/affine infinity,
true zero-divide, 0/0, infinity/infinity, infinity times true zero and original
NAN propagation with I. It does not impose a later quiet/signaling-NAN split.
Different NAN magnitudes select the larger ignoring sign. Equal magnitudes
with opposite signs remain explicitly outside coverage. Unmasked D precedence
is selected from S-19; the division-denormal priority corner needs hardware
confirmation. An unnormal divisor signals I. Other reduced-significance
arithmetic remains outside coverage instead of being silently normalized.

## Loads and stores

The [nonzero unnormal infinity/zero special path](unnormal-special.md) now
admits the documented special results and I/Z before exceptions. Successful
memory special rows retain masked source D. Raw temporary denormals and pseudo-zero boundaries initially remained
unchanged. The [P87NEXT regression](mister-p87next-fixes.md) now admits
canonical raw temporary denormals in addition/subtraction with a separated
normal operand (biased exponent 70..32765), with D and P accumulated.
Other raw denormal and pseudo-zero combinations remain bounded exclusions.

The [exact PC64 unnormal/true-zero path](unnormal-zero.md) retains raw
normalization when the value is within normal mathematical range. It also
enables masked short/long memory-denormal arithmetic against zero, retaining
the source D flag; unmasked D remains before execution. Other unnormal
dominance and reduced-PC cases remain bounded exclusions.

The finite kernel also supports [S-70 normal-dominant unnormal addition and
subtraction](unnormal-add.md), including signed working exponents below the
input format's normal boundary. Equal mixed-encoding magnitudes and an unnormal
dominant operand remain outside coverage. Successful memory arithmetic retains
the masked source-denormal D flag; unmasked D precedes execution.

Memory loads now include temporary real (DB /5), plus short/long-real infinity
and NAN. Temporary-real payloads are copied with tags zero/valid/special based
on the original encoding; unnormals remain valid. Every NAN load reports I and
preserves its payload when masked. Short/long denormal loads retain the previous
equivalent-unnormal behavior. Temporary-real denormal copy without D follows the
scope of S-69's transfer table and remains a physical-validation question.

`palim8087_store_convert` supports signed integers 16/32/64, real32/64 and raw
temporary80 destinations, plus [bounded exact-integer FBSTP](bcd-stores.md).
Binary integer results use RC, accept the most negative
integer and report I for invalid/range cases. Integer negative zero becomes
positive zero. Destination real precision is independent of CW.PC. Gradual
underflow, nearest/even ties and overflow follow the original rules above.
Unmasked memory O/U reports the range flag without an invented subsequent P;
the controller suppresses memory and pop. P alone is an after exception.

Special-tag real32/64 stores chop exponent and significand fields as described
in S-30/S-31 rather than numerically re-normalizing a denormal or altering a NAN
payload. Temporary80 store copies the full source. For these non-BCD formats an empty source produces
the destination's indefinite and I; an unmasked I suppresses memory and pop.
An in-range valid unnormal stored to real32/64 produces I, and a sufficiently
small one takes the U path. Unnormal integer conversion produces I. Deliberately
inconsistent tags/raw encodings stay outside coverage where undocumented.

## Sequencing contract

The normalized `numeric_slice` request operand is now 80 bits. The initial
register arithmetic subset covers D8/DC/DE, mod=11, groups 0,1,4,5,6,7: 144 byte
pairs. It reads both complete operands through the serial RAM, computes, writes
five acknowledged limbs, then publishes the tag. Indexed destination and
optional pop use physical indices captured before execution. Even ST(0) as an
indexed pop destination is written then emptied. Before exceptions do not
publish; unmasked P/O/U publishes the result and optional pop before reporting.

Eleven memory-store groups cover 264 byte pairs, including FBSTP. A store result is an atomic
proposal on `response_memory_write/data/bytes` together with the usual response
code, numeric discriminator and exception flags. The sink must accept or
guarantee the entire write at the response handshake. Only after this acceptance
does the sequencer publish flags/pop and clear execution BUSY. A physical CPU
adapter must honor this guarantee; this interface does not implement memory
address tracking or bus cycles. It cannot model a failed physical write after
acceptance. BUSY may therefore remain active briefly after the store packet
handshake. There is exactly one response packet per store.

Responses can drain with `step_enable=0`; numerical work and metadata commits
remain paused. A pending RAM acknowledgement cannot drain during a CU command
or a pause unless its numeric consumer also advances. Control commands can
overtake numeric work. Arithmetic/store modes are captured at instruction
acceptance; changes via concurrent FLDCW affect subsequent commands. This is
an internal serialization choice awaiting original concurrency validation.
An unmasked pending interrupt blocks subsequent NEU requests until cleared;
CU recovery commands and the read-only inspection channel remain usable.
FNINIT cancels reads, arithmetic and partial writes. External initialization
also withdraws a store proposal that has not been accepted.

## Timing, evidence and remaining work

Per-unit and slice cycle counters count enabled service edges, not 8087 clocks.
Slice counters saturate explicitly at 255. Store proposal queue wait is excluded
from the reported conversion count. No original instruction schedule is added.
Resource and cost figures were left for when the coprocessor is functionally
complete; no new Quartus measurement was performed in this stage. Earlier 895-LE
measurements apply only to the earlier control/load snapshot.

`check_arithmetic.py` snapshots sources, tools and exact rational/reference
fixtures; it exercises ordinary arithmetic, special policy, all register
arithmetic/store decode byte pairs and execution sequences. Python Fraction and
integer arithmetic verify mathematical values/rounding. Special exception
expectations are specification-derived project tests, not an independent chip
oracle. `check_numeric.py` retains the load/control sequencing regression.
`check_lint.py` checks the composed RTL with strict Verilator.

The current cross-module omissions are maintained in
[candidate-readiness.md](candidate-readiness.md). FBSTP fractions
remain unresolved alongside transcendentals, special/unnormal
domains, CPU adapters and historical schedules. No complete candidate or
board/original-chip qualification is claimed.
