# FBSTP as the physical 8087 does it, with serial alignment (2026-12-17)

The PCS 86 capture holds 126 FBSTP recipes on half-integers with exponents
52–59. They show what the Intel D8087-2 does:

- **RC is ignored.** The chip adds 1/2 and truncates in every rounding mode.
- **The quotient stays truncated.** It divides `n = |x| + 1/2` by 10^18
  to 79 fractional bits and reads the digits back. When the division is not
  exact the stored integer is `n - 1`; when `n` is a multiple of 5^18 it is
  `n`.

That is the arithmetic `palim8087_fbstp_fractional` already had. It also
quarantined, as unsupported, the half-integers whose residue fell in the
first 1/32 of a quotient cell, because E8087 1.3 decides those by phase.
The chip does not. With the quarantine removed the converter matches 119
of the 126 rows. Before, the sequencer reported 78 of them as unsupported
or different; E8087 differs from the chip in 40.

## The seven rows left

| Recipe | Input | `n - 1` (model) | Chip | Residue / 10^18 |
| --- | --- | ---: | ---: | ---: |
| FBM-094 | `40368000D467ACEC0080` | 36029709291416576 | ...577 | 0.1874999964 |
| FBM-095 | `403680029BE5907FFB80` | 36031665613602811 | ...812 | 0.3124999944 |
| FBM-096 | `403780006D43244815C0` | 72058532593700907 | ...908 | 0.0624999897 |
| FBM-097 | `403780016FBEEF20BDC0` | 72060752950608251 | ...252 | 0.1874999963 |
| FBM-098 | `40378001868D095EDAC0` | 72060948844821941 | ...942 | 0.6874999884 |
| FBM-119 | `40368001B22EA86E6F80` | 36030661817560687 | ...688 | 0.0624999947 |
| FBM-120 | `4036FFFF272D8B37B380` | 72056662794123187 | ...188 | 0.0624999947 |

All have exponent 55 or 56 and a residue just below an odd multiple of
1/16. Rows with the same residue at other exponents, and FBM-093 at
exponent 55, keep `n - 1`. No quotient width, reciprocal or rounding model
tried explains the split. They stay open in the GitHub issue.

## Area

The converter now also takes integers, so the double-dabble path is not
built in this profile. Alignment moves one integer bit into the remainder
per step, which removes the two 64-bit shifters (one in the converter, one
in `store_convert`). The longest conversion takes 159 enabled edges; the
cycle count stops at 127.

| | Before | After |
| --- | ---: | ---: |
| `palim8087_store_convert` (with converter) | 1,371 ALM | 793 ALM |
| `palim8087_fbstp_fractional` | 477 ALM | 219 ALM |
| Design (`pin_slice`, 48 MHz) | 12,416 ALM | **11,832 ALM** |
| Registers | 6,342 | 6,201 |
| Slow setup slack | +2.677 ns | +1.776 ns |

The default profile, without `EXPERIMENTAL_FBSTP_FRACTIONAL`, keeps its
integer path unchanged.

## Checks

| Check | Result |
| --- | --- |
| Chip rows (`tools/check_fbstp_pcs86.py`) | 119 of 126; the seven above fail. Before: 48. |
| Unit (`tools/check_fbstp_serial.py`) | 36,320 vectors: the BCD oracle's integers, invalids and specials, 18,000 random values with exponents -2 to 60, half-integers and their neighbours, both signs, all four RC. |
| E8087 software rows (`tools/check_fbstp_fractional.py`) | 14,829 vectors in the converter and the sequencer. The former quarantine cells now expect the chip rule. Five deliberate faults detected, plus pop before destination. Lint passes. |
| Default profile | 39,676 store vectors from the original regression pass. |
| Lint (`tools/check_lint.py`) | Pass. |

Simulation and fit only; no pin scenarios and no board test in this step.
