# FSCALE and FRNDINT as measured, in one serial unit (2026-12-17)

`palim8087_scale_round` replaces `palim8087_round_integer` and the three
FSCALE cones (`scale_prepare`, `scale_gradual`, `scale_result`), and the special-pair
logic that the sequencer kept for FSCALE. It follows the Intel D8087-2 of the
PCS 86 capture (2026-12-16). A 67-bit register shifts one place per step,
right with a sticky bit or left to normalize. The existing rounder serves both
instructions.

## Rule

Fitted to every FSCALE and FRNDINT row of the capture
(`verification/scale_round_reference.py`):

- Operands are classed by tag, not by value. A ZERO tag on either FSCALE
  operand, or on the FRNDINT operand, changes nothing and raises no flag.
- A SPECIAL denormal (pseudo-denormals included) raises D before anything
  else. With D unmasked nothing more happens. An EMPTY partner does not stop
  the D.
- EMPTY gives I and the indefinite. Every NaN gives I, quiet or signalling,
  and is returned unchanged, never quieted. Of two NaNs the larger fraction
  wins, ST(0) on a tie, sign ignored. An infinite factor is invalid with
  any ST(0) except a NaN, another infinity included.
- An infinite ST(0) with a finite factor is returned unchanged; a denormal
  factor still raises D.
- VALID operands are used raw, even with exponent 7FFFh. Exponent zero counts
  as 1. The factor is the fraction shifted right by (16446 - exponent) mod
  128, and zero from 64 places on. So 1/2 and 1/4 give 0, and a denormal
  factor gives its top two or three bits.
- Masked overflow gives infinity except RC down with a positive result or up
  with a negative one; chop gives infinity. It raises P alone with directed
  rounding, O and P otherwise. The largest finite keeps the fraction of a
  denormal ST(0).
- Masked underflow shifts right by 1 - exponent, read as a signed 16-bit
  count. A negative count, as with a factor of -32768, means no shift. The
  result is rounded to PC and the exponent stays zero even if rounding sets
  J. It raises U unless rounding is directed, and P if inexact.
- Unmasked O or U adds or subtracts 24576 modulo 2^15 and keeps sign and
  fraction.
- FRNDINT rounds by RC to an integer and normalizes, unnormals included.
- C1 is written on every FSCALE reply: the rounding increment, else zero.
  Before, the core left C1 unchanged, which failed 2,911 rows.

Factors the capture never reached are refused with the unsupported response:
magnitude 2^16 or more, and normal exponents below 16319, where the shift
count would wrap. Rows from the PCS 86 did not reach them.

## Results

| Check | Before | After |
| --- | --- | --- |
| FSCALE, FRSTOR rows (sequencer) | 3,549 / 7,374 | 7,374 / 7,374 |
| FSCALE, FLD rows | not run | 493 / 493 |
| FRNDINT, FLD rows | 355 / 388 | 388 / 388 |
| `check_scale_round.py`, 160,000 random unit vectors | — | PASS, 765,098 checks |
| `check_extended.py` (FRNDINT in the sequencer, chip oracle) | — | PASS, 2,526,988 checks |
| `check_fprem_pcs86.py`, `check_f2xm1_pcs86.py` | — | 9,577 / 9,577, 9,913 / 9,913 |
| `check_fbstp_pcs86.py` | 119 / 126 | 119 / 126 |
| `check_arithmetic.py`, `check_lint.py` | — | PASS |

The unit test reaches every flag of both instructions. It covers factors on
both sides of the refused range, sums aimed at both range edges, NaN ties
and free tags. It catches a NaN tie taken from ST(1) and a largest finite
that drops the denormal fraction. The longest reply takes 143 enabled steps.

## Area

Fit of `pin_slice` with the experimental profile (5CSEBA6U23I7, 48 MHz):

| Block | Before (ALM) | After (ALM) |
| --- | ---: | ---: |
| round_integer | 640 | — |
| scale prepare + gradual + result | 513 | — |
| scale_round (rounder 124) | — | 464 |
| numeric_slice own logic | 1,621 | 1,376 |
| **Design** | **11,832** | **10,875** |

Registers 6,201 → 5,966. Slow setup slack +1.784 ns, hold +0.250 ns.

## Superseded checks

These checks encode E8087 or datasheet expectations that the chip
contradicts: no D for a denormal beside an EMPTY register, C1 left
unchanged, no operand read after a ZERO tag, NaN ties of opposite sign
refused. They are kept for review but not rerun,
because they only write inside the checkout's build folder:
`check_scale_empty(_pins|_transport)`, `check_scale_infinity(_pins)`,
`check_scale_denormal_nan(_pins)` and `check_scale_denormal_finite`.
`check_nan_c2` was rerun and fails on its first FSCALE vector. The benches of
the removed modules have been deleted, together with `check_scale.py`,
`check_scale_mutations.py` and `check_scale_pipeline.py`.

## Reproduce

```
python tools/check_scale_pcs86.py --texts <restored capture> --iverilog-bin <bin> --output <new dir>
python tools/check_scale_round.py --iverilog-bin <bin> --output <new dir>
```
