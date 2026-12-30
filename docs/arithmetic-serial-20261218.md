# Arithmetic unit with shared registers and serial shifts (2026-12-18)

`palim8087_arithmetic` keeps its ports, its `EXPERIMENTAL_DIVIDE_U_C1`
parameter and every response bit, and trades cycles for area. The core runs
at 10, 8 or 5 MHz on the target machines, so a longer reply is free.

## What changed

- Three working registers serve every operation. X holds the magnitude, the
  high half of the partial product or the remainder. Y holds the second
  operand, the multiplicand or the divisor. Q holds the multiplier and the
  low half of the product, or the quotient. Before, separate product,
  remainder, quotient and normalized-operand registers coexisted.
- Operand normalization shifts X and Y left one place per enabled edge until
  the integer bit is set, decrementing the exponent of a non-zero operand.
  This replaces the two 64-bit leading-zero counters and barrel shifters.
- The raw-scale restore of unnormal results shifts right one place per edge
  and tracks the lost bits for the sticky. This replaces a third barrel shifter.
- The rounder is unchanged.

The longest reply seen is 183 enabled edges, against about 140 before.

## Results

Equivalence (`tools/check_arithmetic_equivalence.py`): the new module and the
module of commit `d56e53e` run side by side with the same requests. The
check compares result, tag, flags, every status output except the cycle
count, and the internal outputs that FPATAN uses: GRS after a rounded result
and the divide tail after a division. Inputs are scrambled after both units take the
request, so neither may read them later.

| Check | Result |
| --- | --- |
| Equivalence, seed 0: every `arithmetic_reference` vector × 3 keep/mask/raw settings | 52,740 / 52,740 |
| Equivalence, seeds 1–8: random over every class, small and large exponents | 200,000 / 200,000 |
| Vectors reaching the serial restore | 8,819 |
| Injected faults (lost-bit ignored, multiply sticky, b exponent stall, divide `<=`) | 4 / 4 detected |
| `check_arithmetic.py` | PASS, 3,546,195 checks |
| `check_extended.py` | PASS, 2,526,988 checks |
| `check_lint.py` (Verilator) | PASS |

Chip rows of the PCS 86 captures, through the sequencer. Each was also run on
the RTL of `d56e53e`: the passing rows and the failing row ids are the same.

| Check | Before and after |
| --- | --- |
| `check_fprem_pcs86.py` | 9,577 / 9,577 |
| `check_scale_pcs86.py` | 8,255 / 8,255 |
| `check_f2xm1_pcs86.py` | 9,913 / 9,913 |
| `check_fpatan_pcs86.py` | 2,025 / 2,645 (same failing ids) |
| `check_log_pcs86.py` | 1,718 / 2,064 (same failing ids) |
| `check_fptan_pcs86.py`, both captures | 1,534 / 1,552 (same failing ids) |
| `check_fbstp_pcs86.py` | 119 / 126 |

The open FPATAN, logarithm and FPTAN rows are not caused by this unit; they
are the subject of their own issues.

## Area

Quartus 21.1, 5CSEBA6U23I7, `pin_slice` with the experimental profile used
since 2026-12-16, 48 MHz service clock.

| | Before (`d56e53e`) | After |
| --- | ---: | ---: |
| `palim8087_arithmetic` (with rounder) | 2,015.3 ALM | 1,493.0 ALM |
| Design | 10,875 ALM | 10,388 ALM |
| Registers | 5,966 | 5,559 |
| Slow setup / hold slack | +1.784 / +0.250 ns | +1.288 / +0.284 ns |

## Tools that no longer apply

These tools inject faults by replacing exact lines of the previous source and
will refuse to run on the new one: `check_leading_zero_balance.py` (it tests
the removed leading-zero counter), `check_unnormal_add_mutations.py`,
`check_unnormal_dominant.py`, `check_unnormal_dominant_pins.py`,
`check_unnormal_dominant_stress.py`, `check_unnormal_exact_pc.py`,
`check_unnormal_zero.py`, `check_pin_numeric_special.py` (exact-zero
profile), `check_mister_p87next.py` (unit mutants),
`check_fpatan_pc64_gap31.py` and `check_fpatan_pc64_table.py`. They were not
run. The behaviour they guarded is unchanged, as the equivalence shows, and
fault detection in this unit is now covered by the equivalence check and its
mutants.

Simulation only. No pin scenarios, no board test.
