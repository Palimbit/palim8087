# FRNDINT, 2026-10-28

`palim8087_round_integer` implements D9 FC through the normalized executor.
FRNDINT rounds a temporary-real value to an integral temporary-real value. It
does not store a signed 64-bit integer and must not reject large finite
integers merely because FISTP int64 would reject them. Destination precision
is integral temporary real; this implementation does not apply CW.PC to it.

Finite inputs, including valid unnormals, are normalized as far as the minimum
temporary exponent permits. Values already integral retain their full range.
Other values use a bounded sticky shift, the common RC rounder and exact output
normalization. P is reported only when the mathematical value changes. True
zero and pseudo-zero produce true zero with the original sign. Infinity is
preserved in either infinity mode. NAN propagates with I under the selected
original NAN policy. A denormal with D unmasked suppresses the result; when
masked it is processed with D and, if inexact, P. Malformed pseudo-denormal
encodings with exponent zero and integer bit one remain outside coverage.

The original Intel transcription consulted is S-35 (operation), S-70/S-71
(unnormals/pseudo-zero), S-73 (NAN) and S-19/S-20 (exception priority and
publication). Expectations are specification-derived project tests pending
original-hardware confirmation; no modern x87 behavior is used as an oracle.

The oracle rounds an exact Python Fraction to an arbitrary-width integer then
encodes its exact temporary-real value. It compares 3952 primitive cases and
3952 slice sequences, including valid unnormals, signed zero, all RC choices,
large integral exponents and special classes. Slice tests vary PC including
the reserved encoding to verify that this operation does not use PC, check
unmasked P publication, CU overtaking and FNINIT cancellation. Timing counters
measure enabled service edges only. The [MiSTer response-register adjustment](frndint-response-timing.md)
preserves these edges. Original instruction timing remains pending.

Run `tools/check_extended.py` for these tests alongside FSQRT and register
transfers. Remaining instruction coverage and original-hardware qualification
still prevent declaring a complete 8087 candidate.
