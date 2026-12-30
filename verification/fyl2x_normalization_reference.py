# SPDX-License-Identifier: GPL-3.0-or-later
"""FYL2X exponent reconstruction inferred from E8087 1.3 observations."""
from fractions import Fraction
from math import isqrt

from f2xm1_reconstruction_reference import exponent_of
from log_factor_fixed import coefficient
from log_precision_reference import DIVISION_BITS, fields

J = 1 << 63
SQRT2_SPLIT = isqrt(2 * J * J)


def components(x):
    sig = x & (2 * J - 1)
    exponent = (x >> 64) - 16383
    assert x >> 79 == 0 and -16382 <= exponent <= 16383 and sig >= J
    # The last word below mathematical sqrt(2) enters the upper branch.
    halved = sig >= SQRT2_SPLIT
    return exponent + halved, Fraction(sig, J << halved) - 1


def reconstruct(integer, fraction, *, sticky=True):
    if not integer:
        return fraction
    scale = Fraction(2) ** (abs(integer).bit_length() - 67)
    whole, tail = divmod(abs(fraction), scale)
    aligned = (whole | int(sticky and bool(tail))) * scale
    return integer + (aligned if fraction > 0 else -aligned)


def factor(x, pc, *, sticky=True):
    integer, offset = components(x)
    if not offset:
        return Fraction(integer)
    if exponent_of(abs(offset)) < -15:
        exponent, _, _, seed = fields(offset, *DIVISION_BITS[pc])
        magnitude = seed * Fraction(2) ** exponent
    else:
        magnitude = coefficient(offset, pc)
    return reconstruct(integer, magnitude if offset > 0 else -magnitude, sticky=sticky)

