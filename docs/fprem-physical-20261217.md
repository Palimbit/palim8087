# FPREM against the physical 8087 (2026-12-17)

The first PCS 86 capture (`evidence/pcs86-capture-20261216`) holds 9,577
FRSTOR recipes followed by one FPREM, run on an Intel D8087-2. The core
followed E8087 1.3 in several places where the chip does something else.
`tools/check_fprem_pcs86.py` now replays every recipe in the sequencer
(`sim/round_c1_tb.sv`) and compares word, tag, flags, TOP, C1 and the final
C0, C2 and C3 with the chip.

## What the chip does, and what changed

| Case | D8087-2 | Core before | Rows |
| --- | --- | --- | ---: |
| Quotient 64^N+1 or 64^N+2 | Correct remainder and quotient bits. Intel lists an erratum here for some steppings; this chip does not have it. | Refused the case (unsupported). | 320 |
| Divisor denormal | I and D, indefinite. | I only. | 256 |
| Dividend denormal or tiny unnormal, divisor exponent larger or infinite (issue #2) | Rounded on the denormal grid at the PC width, with U, P and D as the rounding gives. | Returned the operand with exponent 1 and only D. | 344 + 671 |
| Unnormal dividend below the divisor | Normalized, quotient 0. | Returned unchanged. | 114 + 8 |
| Unnormal or pseudo-zero dividend, divisor infinite | Normalized, or a signed zero. | Refused, or returned unchanged. | 44 |
| Denormal ST(0) with D unmasked, ST(1) empty | D trap; ST(1) is not looked at. | I from the empty register. | 16 |
| Masked I | C0, C1, C2 and C3 all 0. | C2 cleared, the others left unqualified. | 2,176 |
| Unmasked I or D | C1 and C2 0; C0 and C3 kept. | Left unqualified or untouched. | 2,176 + 1,582 |
| Complete reduction, quotient below 4, or dividend below the divisor | C3=Q1, C1=Q0, C0=Q2 written as they are, zeros included. Intel's table 4b says the old C3/C1 move down into C0/C3; this chip does not do that. | Carried the old bits down. | 15 |

Removing the 64^N comparators and the carried C0/C3 history makes
`rtl/palim8087_remainder.sv` smaller. The sequencer only gains the C0-C3
masks for traps and the early read of ST(0) when D is unmasked.

## Serial shifts

The unit then dropped its barrel shifters. PREPARE normalizes the dividend one
place per step (a zero fraction drops 64 at once), ALIGN moves a tiny dividend
back to the denormal grid when U is masked, and DENORMAL does the same for a
tiny remainder. All three shifts are exact. The leading-zero counter, the
divisor copy and the separate result register go; `a_less` compares only the
exponents, because equal exponents with a smaller fraction come out of one
REDUCE step with quotient 0. The longest FPREM grows by up to about 128 steps
of the 48 MHz service clock. `verification/remainder_reference.py` models the
new step count (`preparation_steps`, `settle`).

Isolated MiSTer fit (5CSEBA6U23I7, 48 MHz, same options as before):

| Version | Design ALM | FPREM ALM | Registers | Slow setup slack |
| --- | ---: | ---: | ---: | ---: |
| Before (FPTAN in the serial unit) | 13,599 | 1,165 | 6,880 | +1.941 ns |
| Chip-faithful FPREM | 13,353 | 1,110 | 6,800 | +1.977 ns |
| Serial shifts | 13,075 | 805 | 6,684 | +2.562 ns |

## Checks

| Check | Result |
| --- | --- |
| Chip rows, sequencer (`tools/check_fprem_pcs86.py`) | 9,577 / 9,577 with C0-C3 and C1; also 9,577 / 9,577 with `--no-cc`. |
| Rational model and unit (`tools/check_remainder.py`) | PASS, 1,999,730 checks with the serial unit (1,145,978 before; more pause points). `verification/remainder_reference.py` now follows the chip: no history, no 64^N exclusion, rounding of tiny dividends, D with a denormal divisor. |
| Preparation literals (`tools/check_remainder_preparation.py`) | PASS, 3,872 checks; every mutant rejected. The `lose-CC-history` mutant became `swap-quotient-CC`. |
| Lint | PASS. |

Superseded checks. `check_remainder_denormal.py` and
`check_remainder_denormal_loop.py` assert the E8087 1.3 shortcut for denormal
dividends and the table 4b history; they passed at the previous commit and
fail now by design, because the chip contradicts them.
`check_remainder_denormal_pins.py` and the `check_e8087_remainder*` tools
rest on the same E8087 policy and were not rerun. `check_remainder_loop.py` and `check_remainder_partial.py`
already failed at the previous commit (a missing module in their frozen copy
and a missing base commit) and were not run.

All of this is simulation against captured answers. FPREM timing on the chip
and board tests are not covered.
