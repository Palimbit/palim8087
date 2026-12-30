# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact signed product and E8087 output-tail hypothesis for FYL2X powers of two."""
from fractions import Fraction as F

from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from rounding_reference import round_value

J = 1 << 63
MASK = (1 << 64) - 1


def evaluate(x, y, precision, rounding, overflow_mask=True):
    x_bias = (x >> 64) & 0x7fff
    y_bias = (y >> 64) & 0x7fff
    if (x >> 79 or x & MASK != J or not 1 <= x_bias <= 32766
            or not y & J or not 1 <= y_bias <= 32766 or precision == 1):
        return 0, 3, 0, 1
    value = (x_bias - 16383)*decode_extended(y)
    if not value:
        return (y >> 79) << 79, 1, 32, 0
    exponent = exponent_of(abs(value))
    # The exact normalized product has at most 78 binary digits. This
    # positive rational perturbation leaves all non-boundaries unchanged.
    significand, carry, _, _ = round_value(
        abs(value)/F(2)**exponent + F(1,1<<90), int(value < 0), precision, rounding)
    biased = exponent + carry + 16383
    sign_word = int(value < 0) << 79
    if biased < 32767:
        return sign_word | (biased << 64) | significand, 0, 32, 0
    if not overflow_mask:
        return sign_word | ((biased - 24576) << 64) | significand, 0, 40, 0
    if rounding in (0, 3):
        return sign_word | (32767 << 64) | J, 2, 40, 0
    if rounding == (1 if value < 0 else 2):
        return sign_word | (32767 << 64) | J, 2, 32, 0
    return sign_word | (32766 << 64) | MASK, 0, 32, 0
