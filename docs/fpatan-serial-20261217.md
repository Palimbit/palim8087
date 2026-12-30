# FPATAN with one adder (2026-12-17)

`rtl/palim8087_fpatan_serial.sv` replaces `palim8087_fpatan_pc64_general`
in the sequencer whenever the old first-rotation and d14 options are off,
which is the profile that matches the chip. The arithmetic is the same, bit
for bit. Only the schedule changes.

The old module used about fifteen wide adders and a 102-bit product
register. The new one has one 84-bit adder, one source on each side with its
own inversion, and four registers:

| Register | Holds |
| --- | --- |
| A (84) | Product high part, division remainder, the loss and the angle sum |
| Q (38) | Multiplier, dividend tail, quotient, and the loss divided by 3 |
| D (67) | Denominator 3*2^65+n, or X while vectoring |
| M (67) | The quotient Y/X (Q67), or the shifted Y while vectoring |

## Schedule

- The coarse product, then a shift by the square scale, one place per step.
- The residue multiplies Q67 by 3n directly. That gives the old triple
  product, already split for the division.
- The two ceilings, the lower-grid test and the loss each take one or two
  adder steps. The division by 24 is a shift by 3 plus the old 2-bit
  division by 3.
- Vectoring keeps its order: a compare with 2Y+bit-X, the copy of Y shifted
  two places per step, the X update, the 66-step division, and the sum of
  the angles from the highest index down.
- The response is read from A and the exponent register, so the 80-bit
  output register is gone. One-place shifts and loads also go through the
  adder, so A has few sources.

## Checks

| Check | Result |
| --- | --- |
| Random equivalence with the old module (`tools/check_fpatan_serial.py`, `sim/fpatan_serial_tb.sv`) | 80,000 cases, 8 seeds: residue d15-32, vectoring d0-15 and Y=X, with pauses on both sides of the handshake. |
| Chip rows (`tools/check_fpatan_pcs86.py`) | Same as before in every group: 1,909 of 1,909 in the documented domain, signed, tiny and equal. The groups outside the domain (special, reversed, forced tag) are unchanged. |
| Historical PC64 vectors (50,519) | 0 failures. |
| Lint | PASS. |

Isolated MiSTer fit (5CSEBA6U23I7, 48 MHz, same options as the FPREM fit):

| Version | Design ALM | FPATAN unit ALM | Registers | Slow setup slack |
| --- | ---: | ---: | ---: | ---: |
| Old module | 13,075 | 1,627 | 6,684 | +2.562 ns |
| Serial unit | 12,416 | 984 | 6,342 | +2.677 ns |

The longest FPATAN now takes about 400 steps of the 48 MHz service clock.
The FPATAN logic left in the sequencer (tiny quotient, sign, specials, d32-33)
is about 450 ALM and is next. [Receipt](../evidence/fpatan-serial-20261217.json).
