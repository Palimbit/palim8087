# SPDX-License-Identifier: GPL-3.0-or-later
"""PC53 FPATAN residual readout with the measured 32-bit square cutoff."""
from fractions import Fraction

J = 1 << 63
MASK = 2*J - 1
SQUARE_CUTOFF = Fraction(0xb504f334, 1 << 31)


def correction(a,b,gap):
    ratio = Fraction(b,a)
    active = gap <= 28 or ratio * (1 << (30-gap)) >= SQUARE_CUTOFF
    coarse, remainder = divmod(b << 52, a)
    borrow = active and 8*remainder < a
    return (((16381-gap) << 64) | ((coarse-int(borrow)) << 7), active, borrow)


def qualified(raw_x,raw_y):
    x_bias,y_bias = ((word >> 64)&0x7fff for word in (raw_x,raw_y))
    gap = x_bias-y_bias
    if not 26<=gap<=30 or (raw_x | raw_y) >> 79:
        return None
    if x_bias==0x7fff or y_bias==0 or not raw_x & raw_y & J:
        return None
    return correction(raw_x&MASK,raw_y&MASK,gap)[0]
