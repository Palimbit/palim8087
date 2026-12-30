# SPDX-License-Identifier: GPL-3.0-or-later
"""Masked overflow with a lower bound on the magnitude of Y·log2(X)."""
from fyl2x_power_two_reference import J, MASK, evaluate


def evaluate_with_general_overflow(x,y,precision,rounding,overflow_mask=True):
    x_bias=(x >> 64) & 0x7fff
    y_bias=(y >> 64) & 0x7fff
    if (overflow_mask and 0 < x_bias < 32767 and 0 < y_bias < 32767
            and not x >> 79 and x & J and x & MASK != J and y & J):
        power=x_bias-16383
        # 2^power < X < 2^(power+1). Multiplying the respective
        # lower magnitude bound by 2^ey must exceed the exponent limit.
        lower=power if power >= 0 else -power-1
        if lower >= 1 << (32767-y_bias):
            return evaluate((x & ~MASK) | J,y,precision,rounding,overflow_mask)
    return evaluate(x,y,precision,rounding,overflow_mask)
