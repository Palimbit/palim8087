# FPATAN serial unit with gated adder inputs (2026-12-18)

`palim8087_fpatan_serial` keeps its ports, its parameters and every result
bit. Its adder used to pick the left input from eight 84-bit sources and the
right from ten. An isolated fit showed that these two selectors held 561 of
its 1,230 ALM. They are now narrow, in the style of `palim8087_logarithm`:

- Left: A, A shifted left one place with a bit, or X while vectoring, gated
  and inverted.
- Right: M, D or Q under a fixed mask (M bits 37..3, M without bit 0 or
  bit 2, D bits 34..0), gated and inverted, ORed with the small loss
  constant or the angle table.
- Sums whose operands were elsewhere first copy one into A: 2Q+Q, Q+c,
  2Q+c, M-Q and the base word M[66:3]-Q, which is now M shifted right in A.
  A-2W-1 becomes (A-W)-W-1, and the final A[66:3]+A[2] becomes two halvings
  and (A+A[0])/2.

These add 13 to 15 cycles; the longest reply is 529 service cycles.

## Results

| Check | Result |
| --- | --- |
| `check_fpatan_serial_revision.py`: the module of `e96f2ae` beside the new one, vectoring and equal shortcut on and off, half sequencer ranges and half raw random words | 240,000 / 240,000 equal |
| `check_fpatan_serial.py`: against `palim8087_fpatan_pc64_general` | 80,000 / 80,000 equal |
| `check_fpatan_pcs86.py` | 2,025 / 2,645, same rows as before |
| `check_log_pcs86.py` | 1,718 / 2,064, same rows as before |
| `check_lint.py` (Verilator) | PASS |

The revision check caught one slip during the work: PACK adds Q when the loss
is negative and subtracts it otherwise.

## Area

| | Before (`e96f2ae`) | After |
| --- | ---: | ---: |
| FPATAN alone (isolated fit) | 1,230 ALM | 1,023 ALM |
| FPATAN in the design | 975 ALM | 749 ALM |
| Design | 9,752 ALM | 9,496 ALM |
| Slow setup / hold slack | +1.978 / +0.253 ns | +0.991 / +0.253 ns |

The isolated fit also showed what is left: the halving path into A costs
about 73 ALM and the other forms of A's input about 13; the rest is the adder,
352 registers, the angle table and control.

Simulation only. No pin scenarios, no board test.
