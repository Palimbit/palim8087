# FPTAN in the shared serial unit (2026-12-17)

The second PCS 86 capture showed that the Intel D8087-2 computes FPTAN as E8087
does, whatever PC and RC say (`docs/pcs86-capture2-20261217.md`). FPTAN
therefore keeps the E8087 algorithm of `verification/fptan_extended_reference.py`
and moves into `rtl/palim8087_logarithm.sv`, next to FYL2X, FYL2XP1 and F2XM1.
The separate `palim8087_fptan_software_profile` is no longer instantiated.

## Algorithm, one bit per step

For a positive angle with exponent -k (k = 1..63), or a zero, or k >= 64:

- zero: (1, the zero); k >= 64: (1, X);
- 17 <= k <= 63: X' = 1.5 - floor(m^2 / 2^(64+2k)) - 1 ulp, Y' = 12m truncated;
- k <= 16: 16 - k + 1 comparisons with the angle table leave f; the same seed
  is built from f, and each accepted table entry is undone by a rotation
  X' = X - Y*2^(E-i), Y' = Y*2^(E-N) + X*2^(-N-i), N = max(E, -i), each
  shift a floor, with Y renormalized when it reaches bit 67.

The square uses the existing shift-and-add multiplier; every shift is one
place per step through the 70-bit adder, and X stays in B while Y stays in Q.
`verification` has no new model: the serial order of operations was first
checked in Python against the reference on 18,839 angles, then in RTL.
The longest FPTAN takes 469 steps of the 48 MHz service clock.

## Checks

| Check | Result |
| --- | --- |
| Chip rows, sequencer (`tools/check_fptan_pcs86.py`, both captures) | 1,534 / 1,534 in the domain: both words, both tags, flags, TOP, C1. The 18 rows outside it (one ulp above pi/4, unnormals) are still refused. |
| Unit, FPTAN only (`check_logarithm.py --tangent 1`) | 20,000 / 20,000 |
| Unit, mixed with logarithms and F2XM1 | 40,000 / 40,000; 10,000 with random stalls |
| A deliberate carry error in the X update | caught |
| F2XM1 chip rows, sequencer | 9,913 / 9,913, unchanged |
| Logarithm chip rows, sequencer | same result as before the change |
| Logarithm sequencer, cancellation | LOG_GENERAL and LOG_ZERO PASS |
| Strict Verilator lint, including `pin_slice_fptan` | PASS |

Not run: the older FPTAN sequencer and pin checkers, which need E8087
observation files from earlier work, and any pin or board test.

## Area

Quartus Prime Lite 21.1, 5CSEBA6U23I7, the same pin core options as
`docs/current-resources.md`: 13,599 ALM (15,088 before), 6,880 registers,
2 M10K, internal 48 MHz timing met. The shared unit grows from 1,010 to 1,213
ALM and replaces about 1,675 ALM of the old FPTAN profile.
