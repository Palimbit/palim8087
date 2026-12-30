# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact signed zero for FYL2XP1 with a zero logarithm argument."""
SIGN = 1 << 79
MAGNITUDE = SIGN - 1


def evaluate(x, y, precision):
    y_exponent = y >> 64 & 0x7fff
    y_finite = y & MAGNITUDE == 0 or 0 < y_exponent < 0x7fff and y & (1 << 63)
    if precision not in (0, 2, 3) or x & MAGNITUDE or not y_finite:
        return None
    return (x ^ y) & SIGN
