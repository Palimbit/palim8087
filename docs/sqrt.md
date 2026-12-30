# FSQRT stage, 2026-10-28

The original project implementation adds D9 FA to the normalized command slice.
It is not an original instruction schedule or a complete release candidate.

`palim8087_sqrt` handles positive finite normals with a restoring integer square
root. A 134-bit radicand supplies two bits per step. After 67 digit steps, an
exact integer remainder becomes sticky, and the common PC/RC rounder produces
one 24/53/64-bit-rounded result. There is no real-number simulation operator,
host floating-point call, vendor floating-point IP or imported microcode.
The enabled work latency is 68 service edges for ordinary normals. These are
not the original FSQRT's documented 180-186 clocks.

The Python oracle uses exact rational scaling, `math.isqrt` on an integer and
squared midpoint comparisons for nearest/even. It does not call a host square
root or compare to a later x87 device. Both exponent parities, full normal
exponent endpoints, PC/RC modes, exact squares and recurring results are tested.

Source-derived original behavior: signed true zero is preserved, a negative
nonzero or an unnormal produces I/indefinite when masked, and a NAN propagates
with I. Projective infinity produces I; affine positive infinity is preserved.
An unmasked D on a denormal is selected before arithmetic I under the S-19
priority interpretation; this corner still needs chip confirmation. Reserved
PC remains outside coverage. These policy tests are not independent physical
observations. Original rounding accuracy/CC corners remain to be measured.

The sequencer reads one complete RAM operand, computes, acknowledges all five
result writes and then publishes the tag, preserving TOP. Masked invalid and
empty-source responses publish indefinite; unmasked I/D suppresses publication.
Unmasked P publishes the rounded result and reports a pending interrupt. CU
queries can overtake digit work; pause/resume and FNINIT cancellation preserve
the existing memory and response protocols.

Reproduce with `tools/check_extended.py --iverilog-bin <directory>`. The runner
snapshots RTL, reference sources and logs with SHA-256 and runs both primitive
and command-slice tests. No new area/timing fit was performed in this stage,
which leaves the other omissions in `arithmetic-and-stores.md` open.
