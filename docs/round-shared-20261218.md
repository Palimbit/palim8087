# One rounder for the whole numeric slice (2026-12-18)

Five units held their own copy of `palim8087_round`: the arithmetic unit,
the remainder (FPREM tiny dividend), FSCALE/FRNDINT, the square root and the
store conversion. The rounder is combinational and no two of these units
compute at the same time, so the numeric slice now keeps a single one.

## How

- `rtl/palim8087_round_port.sv` is each unit's view of the rounder. With
  `SHARED` off it holds a local `palim8087_round`, so the units still run
  alone in their own testbenches. With `SHARED` on it exports
  `{sign, significand_grs, precision, rounding}` and takes
  `{significand, carry, inexact, magnitude_increased, unsupported}` back.
- Each of the five units has a `SHARED_ROUND` parameter (default off) and the
  ports `round_request` and `round_response`. The numeric slice turns it on.
- The slice gates each request with the unit's `working` signal and ORs them
  into the shared rounder. `palim8087_scale_round` gained a `working` output
  that is low in IDLE and DONE.
- In simulation the slice stops with `FAIL shared rounder` if two units
  compute on the same edge. No check run below triggered it.

Cycles and results are unchanged.

## Results

| Check | Result |
| --- | --- |
| `check_extended.py` | PASS, 2,526,988 checks |
| `check_arithmetic.py` | PASS, 3,546,195 checks |
| `check_scale_round.py` | PASS, 8 × 20,000 vectors |
| `check_arithmetic_equivalence.py` | PASS, 252,740 vectors |
| `check_lint.py` (Verilator) | PASS |

Chip rows of the PCS 86 captures through the sequencer, the same rows and
the same failing ids as before:

| Check | Rows |
| --- | --- |
| `check_fprem_pcs86.py` | 9,577 / 9,577 |
| `check_scale_pcs86.py` | 8,255 / 8,255 |
| `check_f2xm1_pcs86.py` | 9,913 / 9,913 |
| `check_fpatan_pcs86.py` | 2,025 / 2,645 |
| `check_log_pcs86.py` | 1,718 / 2,064 |
| `check_fptan_pcs86.py`, both captures | 1,534 / 1,552 |
| `check_fbstp_pcs86.py` | 119 / 126 |

## Area

Quartus 21.1, 5CSEBA6U23I7, `pin_slice`, same experimental profile, 48 MHz.

| | Before (`4aaf98b`) | After |
| --- | ---: | ---: |
| Rounders | 5 copies, 597 ALM | 1 copy, 189 ALM |
| Design | 10,388 ALM | 9,752 ALM |
| Registers | 5,559 | 5,559 |
| Slow setup / hold slack | +1.288 / +0.284 ns | +1.978 / +0.253 ns |

The saving is larger than the rounders alone because Quartus no longer
duplicates the logic around each copy.

## Tools

Tool file lists now name `palim8087_round_port.sv` beside
`palim8087_round.sv`. The five testbenches that connect a unit with `.*`
declare the two idle ports.

Simulation only. No pin scenarios, no board test.
