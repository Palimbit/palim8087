# SPDX-License-Identifier: GPL-3.0-or-later
"""Round a certified side of an exact PC53 boundary near a power of two."""
from fractions import Fraction

from f2xm1_reconstruction_reference import exponent_of
from fyl2x_near_power_reference import J, near_power
from load_reference import decode_extended
from tangent_seed_reference import encode


def boundary(raw_x, raw_y, rc):
    power = near_power(raw_x)
    y_bias = (raw_y >> 64) & 0x7fff
    if power is None or not 1 <= y_bias <= 32766 or not raw_y & J:
        return None
    product = power * decode_extended(raw_y)
    magnitude = abs(product)
    exponent = exponent_of(magnitude)
    if exponent >= 16384:
        return None
    unit = Fraction(2) ** (exponent - 63)
    scaled = magnitude / unit
    if scaled % 2048 != (1024 if rc == 0 else 0):
        return None
    x_below_power = (raw_x >> 64) - 16383 < power
    decreases = x_below_power != (power < 0)
    # The correction has this sign and is strictly smaller than one
    # full-precision unit. Any point on the same side rounds identically.
    sample = magnitude + (-unit if decreases else unit) / 2
    negative = product < 0
    direction = 3 - rc if negative and rc in (1, 2) else rc
    result = encode(sample, 2, direction)
    if (result >> 64) == 0x7fff:
        return None
    return dict(word=result | (int(negative) << 79), decreases=decreases,
                binade=scaled == J)
