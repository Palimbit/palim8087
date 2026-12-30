# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded original-8087 FSCALE with a canonical denormal and a finite partner."""
from load_reference import decode_extended, power_two

SIGN = 1 << 79
J = 1 << 63


def denormal(word):
    return 0 < (word & (SIGN - 1)) < J


def normal(word):
    return 0 < ((word >> 64) & 0x7fff) < 0x7fff and bool(word & J)


def evaluate(a, b, ta, tb, cw):
    """Return payload, result tag, flags and disposition independently of RTL."""
    if (ta, tb) == (2, 0) and denormal(a) and normal(b):
        factor = decode_extended(b)
        if -32768 <= factor < 32768 and abs(factor) >= 1:
            if not cw & 2:
                return a, ta, 2, 2
            shift = int(factor)
            if 1 <= shift <= 32765:
                # The working exponent starts at 1. Keeping J clear
                # preserves the unnormal provided by the working conversion.
                result = a | ((shift + 1) << 64)
                assert decode_extended(result) == decode_extended(a) * power_two(shift)
                return result, 0, 2, 0
    if (ta, tb) == (0, 2) and normal(a) and denormal(b) and not cw & 2:
        return a, ta, 2, 2
    return a, ta, 0, 1
