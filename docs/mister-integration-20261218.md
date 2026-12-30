# Integrating palim8087 in a MiSTer PC core (2026-12-18)

This note is for the PC1512, PC1640 and PC2086 cores. None of their release
branches carries palim8087 yet, so this is a new integration (CPU in maximum
mode: QS, RQ/GT, TEST/BUSY, INT). The only board run so far was a separate
PC1512 test candidate, `10dcb265`, with pin revision `d57eebe` (2026-12-03,
see `mister-p87next-fixes.md`); the comparisons with `d57eebe` below are for
that candidate. It says what to take, how to set it and what is and is not
known. The core is not a complete 8087:
the open points are listed below.

## Revision

- Repository `Palimbit/palim8087-dev`, branch `main` (the research branch
  `research/fpatan-pc64-general-20261206` was merged for the 0.1.0 release
  of the Amstrad cores). It includes the bus-tracking fixes for wait states
  (#10) and for a prefetch that ends after a queue flush (#11), confirmed on
  the MiSTer PC1512 and PC1640 builds.
- Top for a machine core: `palim8087_pin_slice` (`rtl/palim8087_pin_slice.sv`).
  Its ports are unchanged since `d57eebe`; only parameters changed.

## Files

Take every `rtl/*.sv` of the revision. Against `d57eebe`:

| Added | Removed |
| --- | --- |
| `palim8087_fpatan_pc64_general.sv`, `palim8087_logarithm.sv`, `palim8087_scale_round.sv`, `palim8087_round_port.sv` | `palim8087_round_integer.sv`, `palim8087_scale.sv` |

FPATAN now runs inside `palim8087_logarithm.sv`; the separate `palim8087_fpatan_serial.sv` used by earlier research builds no longer exists.

`palim8087_fpatan_pc64_general.sv` is only elaborated with
`EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION` or `_D14`, which this profile
leaves off; listing it does no harm. From `rtl/experimental/` only
`palim8087_fbstp_fractional.sv` is needed: `palim8087_store_convert`
instantiates it when `EXPERIMENTAL_FBSTP_FRACTIONAL=1`. No other experimental
file is used by this profile.

## Parameters

Set these on `palim8087_pin_slice`. This is the profile every PCS 86 chip
check and the area figures below use.

| Parameter | Value | Notes |
| --- | --- | --- |
| `CPU_8088` | per machine | 1 for an 8088 bus |
| `PACK_ODD_BURSTS` | 1 (default) | |
| `EXPERIMENTAL_F2XM1` | 1 | follows the D8087-2 |
| `EXPERIMENTAL_FPTAN` | 1 | follows the D8087-2 |
| `EXPERIMENTAL_LOGARITHM` | 1 | FYL2X, FYL2XP1; replaces the old `EXPERIMENTAL_FYL2X_POWER_TWO`, `_LOG_ZERO_MULTIPLIER`, `_LOG_PC53`, `_LOG_PRECISIONS` |
| `EXPERIMENTAL_FPATAN_TINY` | 1 | |
| `EXPERIMENTAL_FPATAN_PC64_GENERAL` | 1 | |
| `EXPERIMENTAL_FPATAN_PC64_VECTORING` | 1 | |
| `EXPERIMENTAL_FPATAN_NO_ROTATION` | 1 | |
| `EXPERIMENTAL_FPATAN_ZERO_Y` | 1 | |
| `EXPERIMENTAL_FPATAN_SIGNED` | 1 | |
| `EXPERIMENTAL_FPATAN_RAW_SPECIAL` | 1 | |
| `EXPERIMENTAL_FPATAN_SUB33` | 1 | |
| `EXPERIMENTAL_FPATAN_PC64_GAP33` | 1 | |
| `EXPERIMENTAL_FPATAN_PC64_TABLE`, `_PC64_GAP31`, `_PC64_FIRST_ROTATION`, `_PC64_D14` | 0 | superseded by the serial unit |
| `EXPERIMENTAL_FBSTP_FRACTIONAL` | 1 | |
| `EXPERIMENTAL_ROUND_C1` | 1 | |

Parameters of `d57eebe` that no longer exist and must be removed from the
instance: `EXPERIMENTAL_F2XM1_GENERAL`, `_F2XM1_GENERAL_PC0`,
`_F2XM1_GENERAL_PC53`, `_FYL2X_POWER_TWO`, `_LOG_ZERO_MULTIPLIER`,
`_LOG_PC53`, `_LOG_PRECISIONS`, `_FPATAN_PC53_FIXED`.

## Clocks

As before: one service clock, `step_enable`, and the CPU clock edges as
`cpu_rise` and `cpu_fall`. The isolated fit closes at 48 MHz. The service
needs more cycles per instruction than before (longest FPATAN reply 529
service cycles, about 11 µs at 48 MHz). Software that waits with FWAIT sees
only the duration; code that counts on fixed instruction times is not
modelled.

## Size and timing (isolated, not inside a machine core)

Quartus 21.1, 5CSEBA6U23I7, `palim8087_pin_slice` with the profile above,
virtual pins:

| | `0894125` |
| --- | ---: |
| ALMs | 9,496 |
| Registers | 5,567 |
| M10K | 2 |
| Slow-model setup / hold slack at 48 MHz | +0.991 / +0.253 ns |

Timing inside a machine core must be checked again there.

## What follows the physical chip

Against the Intel D8087-2 captured on an Olivetti PCS 86 (2026-12-16/17),
through the sequencer in simulation:

| Instruction | Rows matching |
| --- | ---: |
| FPREM | 9,577 / 9,577 |
| FSCALE, FRNDINT | 8,255 / 8,255 |
| F2XM1 | 9,913 / 9,913 |
| FPTAN (both captures) | 1,534 / 1,552 |
| FPATAN | 2,025 / 2,645 |
| FYL2X, FYL2XP1 | 1,718 / 2,064 |
| FBSTP | 119 / 126 |

Behaviour that changed on purpose since `d57eebe`, because the chip does it
that way: FSCALE and FRNDINT (tag classing, D before I, NaN handling, C1 is
written), FPREM, the logarithms, F2XM1, FPTAN, FPATAN and FBSTP. Results that
used to agree with E8087 1.3 may now differ from it and agree with the chip.

## Open points

- The open FPATAN, logarithm, FPTAN and FBSTP rows need a new PCS 86 capture.
  Open issues in `Palimbit/palim8087-dev`: #4 (logarithms), #7 (FBSTP), #8
  (FSCALE/FRNDINT ranges not measured).
- Instructions outside the admitted domains reply as unsupported, as before.
- No per-instruction original timing.
- Not yet run on a board in this revision. Please report what P87NEXT or the
  PCS 86 suite gives on the machine.

A merge of FPATAN into the logarithm unit is under study on a separate branch
(`research/fpatan-log-merge-20261218`). If it lands it changes only internal
modules, not the ports or parameters of `palim8087_pin_slice`.
