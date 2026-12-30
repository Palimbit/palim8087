# Compare, test and examine, 2026-10-28

The normalized executor now accepts register FCOM/FCOMP, FCOMPP, FTST and FXAM,
including the original DC/DE compare aliases: 43 byte pairs. Memory comparison
is connected through the normalized operand interface; physical bus collection
remains pending.

The Intel 1981 manual S-36 and S-98 updates C3/C0 for compare/test and marks
C2/C1 X: the legend says unaffected. This implementation writes 1001 and
preserves both the values and prior qualification of C2/C1. It does not
assert a later x87 unordered C2 value. Previously clearing their qualification
was incorrect and could suppress a later FPREM history-bit write.
Greater, less, equal and unordered produce defined C3/C0 values 00, 01, 10 and
11. Preserving an unknown input does not make it known; preserving a known input
does not make it unknown. The internal validity mask is evidence bookkeeping,
not an additional silicon status register and not a raw CC write enable.
The later 205835-007 compare-C2 table differs; original-chip/revision
qualification still requires the prepared measurements.

FXAM reports all four fields for a nonempty canonical operand: bit C1 is the
sign; the other bits classify unnormal, NAN, normal, infinity, true zero and
denormal according to S-37/S-83. For empty registers only C3/C0=11 is defined;
C2/C1 are ignored. Empty payload RAM is not read. FXAM raises no I or D merely
because it examines a NAN/empty/unnormal value.

The compare work area normalizes valid unnormals as far as possible without
writing the original registers. Per S-80 it reports D for a nonzero denormal
or unnormal; pseudo-zero compares as true zero without D. Finite comparison is
exact and independent of PC/RC. Signed true zeros compare equal. Projective
infinities compare equal to each other regardless of sign, but comparison to
a finite operand is unordered/I. Affine infinities use signed ordering. NAN
comparison is unordered/I without a later quiet/signaling split.

Selected before-exception policy: unmasked I/D preserves existing CC and
suppresses pop; masked I publishes unordered and performs the requested pop.
Unmasked D precedes numerical I under S-19, except the existing selected
stack-empty priority. These unmasked CC and cross-operand stack/D corners need
original-chip confirmation. No independent silicon observations are claimed.

FCOMP empties the old top and advances TOP once. FCOMPP compares to old ST(1),
then empties two physical tags and advances TOP twice, including wraparound.
BUSY remains active through both metadata commits. Neither instruction erases
payload, and masked invalid comparison does not manufacture NAN payloads in the
source registers. FTST uses a true-zero work operand. CU queries, step pauses
and FNINIT use the existing sequencing/recovery contract.

`check_compare.py` tests 4144 primitive cases against an exact Fraction/state
oracle and 3968 command sequences across all TOP positions, occupancy, masks,
aliases and infinity modes. It checks the entire decode space, all retained
physical payloads, zero/one/two pops, sticky flags, CC validity/preservation,
special values, source unnormal preservation and cancellation. Empty inputs
are deliberately driven unknown in the primitive bench to verify tag gating.
The oracle is project mathematical/specification code, not a physical 8087
test suite. Scanned-table visual reconciliation remains pending.

Original instruction clocks, full CPU protocol, remaining ISA and complete
unnormal arithmetic remain open. No new cost/area fit or board qualification
was performed in this stage.

## F2XM1 minimum promotion, 2026-11-18

The experimental F2XM1 profile can produce exponent zero and an
explicit integer bit with the special tag. With D masked, the
comparison unit treats this exact positive or negative magnitude
as the smallest normal in its work registers. It raises D, publishes
C3/C0 and preserves the source payload and tag. This follows the
shared comparison routine's exponent-zero special handling. The
general pseudo-denormal encodings and the unmasked promotion case
still require qualification. [Shared special-value analysis](https://www.righto.com/2026/09/8087-microcode-reverse-engineering-fscale.html).

E8087 was exercised on 592 cases covering FCOM, FCOMP, FCOMPP and FTST
with both D masks, both IEM states, two seeded condition patterns, both
signs and operand positions. Its observed C3/C0 and D agree with
the exact comparison. E8087 clears C1/C2 in these captures and
performs the encoded pops with D unmasked. The published chip control
flow puts the unmasked-interrupt check before the pop. The project
keeps the S-98 condition history convention and the unmasked case
remains in the DOS campaign. [Condition decoding](https://www.righto.com/2025/12/8087-microcode-conditions.html) ·
[Comparison flow in the pinned disassembly](https://github.com/a-mcego/granite/blob/58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt) ·
[Native observation recipes](pcs86-transcendental-campaign.md).

The comparison regression covers the product sequencer and 200 pin
scenarios with both CPU profiles and READY stalls. The tests verify
unchanged payloads, retained qualification from FRSTOR and return of
RQ/GT one external clock after T4 of the restore. [Verification receipt](../evidence/f2xm1-divisor-guard-20261118.json).
