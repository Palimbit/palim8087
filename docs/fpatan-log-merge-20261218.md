# FPATAN inside the logarithm unit (2026-12-18)

`palim8087_fpatan_serial` is gone. `palim8087_logarithm` now also serves the
FPATAN residue, rotation and vectoring (`ENABLE_ARCTANGENT`, with
`ENABLE_VECTORING` and `ENABLE_EQUAL` as before) on its own 70-bit adder and
its registers A, B and Q. Every result bit of both former modules is kept;
FYL2X, FYL2XP1, F2XM1 and FPTAN keep their cycle counts.

FPATAN needed neither its 84-bit adder nor its own registers:

- B is the denominator, or X while vectoring. Q is the multiplier, the low
  half of a product and every quotient. One register is new: M, 67 bits, the
  quotient Y/X or the shifted Y. The adder's right input is B or M under the
  former mask, ORed with the small signed loss constant.
- A changes only through the operations the unit already had: sum, halve,
  double and take Q. Doubling may take its low bit from the top of Q, which is
  how the divisions and the final normalisation read the dividend.
- The divisions follow the unit's convention (A holds twice the remainder), so
  D-2r needs no shift. r-n-1 uses the two constant bits that already built
  3*2^65: ORed into the inverted B they leave the inverse of n.
- Fields come from shifts instead of selectors: the multiplier Q67>>33 by
  halving, A[63:29] by four places left and 33 right, the 65 bits of X+Y by
  three left and three right, and the operands of the vectoring by loading
  them as FYL2X does and halving three times.
- The angles are those of FPTAN: the FPATAN table was the same words, each
  shifted 15-i places. The sum is taken from the smallest shift to the
  largest, halving after each add, so it stays within 70 bits; the low bits
  go to Q and come back if the normalisation needs them.
- atan(1) of the equal shortcut is entry 0 of that table, rounded by the
  common ending.
- The state is only compared for equality. A range comparison stopped Quartus
  from treating it as a state machine and cost about 470 ALM in the first
  isolated fit.

The longest FPATAN reply seen grows from 529 to 874 service cycles, about 18
microseconds at 48 MHz; the longest of the other four stays at 781.

The sequencer gives the unit X and Y on the ports the logarithms use, and
they must stay stable until the reply, as those instructions already required.

## Results

| Check | Result |
| --- | --- |
| `check_fpatan_serial_revision.py`: `palim8087_fpatan_serial` of `0894125` beside the unit, vectoring and equal shortcut on and off, half sequencer ranges and half raw random words | 240,000 / 240,000 equal, 3,588 of them on the lower grid |
| `check_logarithm_revision.py`: `palim8087_logarithm` of `0894125` beside the unit; FYL2X, FYL2XP1, F2XM1, FPTAN and a mix; zeros, normals, denormals, unnormals, infinities and NaNs, every PC, RC and mask, words next to the admission limits, with and without pauses; every output compared | 400,000 / 400,000 equal |
| `check_fpatan_serial.py`: against `palim8087_fpatan_pc64_general` | 80,000 / 80,000 equal |
| `check_lint.py` (Verilator), with the FPATAN configuration added | PASS |
| `check_extended.py` | PASS, 2,526,988 checks |
| `check_arithmetic.py` | PASS, 3,546,195 checks |
| `check_fpatan_pcs86.py` | 2,025 / 2,645, same rows as before |
| `check_log_pcs86.py` | 1,718 / 2,064, same rows as before |
| `check_fptan_pcs86.py` | 1,534 / 1,552, same rows as before |
| `check_f2xm1_pcs86.py` | 9,913 / 9,913 |
| `check_fprem_pcs86.py` | 9,577 / 9,577 |
| `check_scale_pcs86.py` | 8,255 / 8,255 |

Deliberate faults, one at a time, to see the two revision checks fail:

- FPATAN side, caught: the sign of the final subtraction, the carry of the
  vectoring update, the last angle left out, the rounding carry, the bit
  dropped on the lower grid, the sign of the 12 in `c2`.
- FPATAN side, not caught: `c2` wrong by one, in 80,000 cases (about 1,200 on
  the lower grid). The loss is divided by 24 after it, and the cases that
  reach the lower grid did not sit on a boundary. A mask one bit wider on the
  window of M changes nothing by construction: the lower grid already
  requires that bit to be zero.
- Logarithm side, all six caught: the low bit of the doubling leaking into
  DIVIDE, the constant bits missing in T_X, the angle table not selected for
  FPTAN, the last bit of log2(e), M selected in MULTIPLY, the nearest
  rounding.

The first FPATAN harness never reached the lower grid of the residue
(`need_lower`), before or after this change; the short quotients added to
`sim/fpatan_serial_revision_tb.sv` reach it in 1.5 % of the cases.

## Area

| | Before (`0894125`) | After |
| --- | ---: | ---: |
| Logarithm unit alone (isolated fit) | 1,450 ALM | 1,722 ALM with FPATAN |
| FPATAN alone (isolated fit) | 1,023 ALM | - |
| Both in the design | 1,158 + 749 ALM | 1,448 ALM |
| Design | 9,496 ALM | 9,059 ALM |
| Registers | 5,567 | 5,349 |
| Slow setup / hold slack | +0.991 / +0.253 ns | +0.973 / +0.253 ns |

With `ENABLE_ARCTANGENT` off the FPATAN states and M are removed, but the
isolated fit gives 1,596 ALM (2,142 LUTs against 2,076), not the former 1,450.

Simulation only. No pin scenarios, no board test.
